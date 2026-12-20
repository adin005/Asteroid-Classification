"""
uncertainty_conformal.py
==============================================================================
NOVELTY of this project (on top of the base-paper reproduction in
research/asteroid_code.py, which re-implements Boukar, arXiv:2504.18605):

  N1  Orbit-Uncertainty Label Stability (OULS)
      The PHA label is a hard rule on two MEASURED quantities:
          PHA  <=>  MOID <= 0.05 AU  and  H <= 22.0
      Every asteroid in the JPL Small-Body Database export carries its own
      1-sigma orbit uncertainties (sigma_e, sigma_q, sigma_i, sigma_om,
      sigma_w).  We re-derive the Earth MOID from the orbital elements with
      our own vectorised solver, Monte-Carlo re-sample each orbit from its
      catalogued sigmas (and H from an assumed photometric sigma_H), and obtain
          p_PHA = P(label would be "hazardous" | catalogued uncertainty).
      Objects with 0.05 < p_PHA < 0.95 have a *fragile* label.

  N2  Uncertainty-aware (soft-label) training
      A gradient-boosting classifier is trained once on the hard catalogue
      labels and once on the soft labels p_PHA, and both are evaluated on
      stable vs fragile objects.

  N3  Mondrian (class-conditional) conformal triage
      A split-conformal layer turns the model's score into one of
          HAZARDOUS / SAFE / FOLLOW-UP
      with a finite-sample guarantee P(true PHA is not called SAFE) >= 1-alpha.
      We measure how much of the FOLLOW-UP set is made of fragile labels.

  N4  Leakage-aware evaluation: everything is repeated WITHOUT moid and H,
      the two features that define the label.

Run (from the repo root, with the research venv):
    python research/uncertainty_conformal.py --data path/to/dataset.csv
    python research/uncertainty_conformal.py --data ... --quick   # smoke test

Outputs: results/novelty/*.csv, results/novelty/figures/*.png,
         ml-service/models/*.joblib (bundles served by the web app),
         dataset/asteroids_sample.csv, dataset/catalog_seed.csv
==============================================================================
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import norm  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.metrics import (average_precision_score, brier_score_loss,  # noqa: E402
                             precision_recall_curve, roc_auc_score)
from sklearn.model_selection import train_test_split  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "novelty"
FIG = OUT / "figures"
MODELS = ROOT / "ml-service" / "models"
DATASET_DIR = ROOT / "dataset"

MOID_LIMIT = 0.05      # AU   (IAU/MPC definition of a PHA)
H_LIMIT = 22.0         # mag
SIGMA_H_DEFAULT = 0.3  # mag; catalogue H has no sigma -> assumption (see paper)
SIGMA_H_GRID = (0.0, 0.1, 0.3, 0.5)
FRAGILE_LO, FRAGILE_HI = 0.05, 0.95

# Earth, J2000 ecliptic mean elements (Standish, JPL approximate positions)
EARTH = dict(a=1.00000261, e=0.01671123, i=0.0, om=0.0, w=102.93768193)

FEATURES_FULL = ["e", "a", "q", "i", "tp", "H", "diameter", "albedo", "moid"]
FEATURES_LEAKFREE = ["e", "a", "q", "i", "tp", "diameter", "albedo"]
USECOLS = ["id", "full_name", "neo", "pha", "class", "H", "diameter", "albedo",
           "e", "a", "q", "i", "om", "w", "tp", "moid",
           "sigma_e", "sigma_q", "sigma_i", "sigma_om", "sigma_w"]


# ----------------------------------------------------------------------------
# MOID solver (vectorised over many orbits)
# ----------------------------------------------------------------------------
def _pq_vectors(i_deg, om_deg, w_deg):
    i, om, w = np.radians(i_deg), np.radians(om_deg), np.radians(w_deg)
    ci, si, co, so, cw, sw = np.cos(i), np.sin(i), np.cos(om), np.sin(om), np.cos(w), np.sin(w)
    P = np.stack([cw * co - sw * so * ci, cw * so + sw * co * ci, sw * si], axis=-1)
    Q = np.stack([-sw * co - cw * so * ci, -sw * so + cw * co * ci, cw * si], axis=-1)
    return P, Q


def _positions(a, e, P, Q, E):
    """a,e: (B,); P,Q: (B,3); E: (B,K) eccentric anomalies -> (B,K,3)."""
    b = a * np.sqrt(1.0 - e * e)
    x = a[:, None] * (np.cos(E) - e[:, None])
    y = b[:, None] * np.sin(E)
    return x[..., None] * P[:, None, :] + y[..., None] * Q[:, None, :]


_EP, _EQ = _pq_vectors(np.array([EARTH["i"]]), np.array([EARTH["om"]]), np.array([EARTH["w"]]))


def moid(a, e, i, om, w, n_coarse=72, n_cand=3, levels=9, n_fine=9):
    """Minimum orbit intersection distance to Earth, in AU, for B orbits.

    Coarse grid on (E_ast, E_earth), then iterative zoom-in refinement around
    the n_cand best local minima of the coarse profile.  Pure numpy.
    """
    a, e, i, om, w = (np.asarray(v, dtype=float) for v in (a, e, i, om, w))
    B = a.size
    P, Q = _pq_vectors(i, om, w)
    ea = np.full(B, EARTH["a"])
    ee = np.full(B, EARTH["e"])
    EP = np.repeat(_EP, B, axis=0)
    EQ = np.repeat(_EQ, B, axis=0)

    g = np.linspace(0.0, 2 * np.pi, n_coarse, endpoint=False)
    G = np.broadcast_to(g, (B, n_coarse))
    r1 = _positions(a, e, P, Q, G)                         # (B,n,3)
    r2 = _positions(ea, ee, EP, EQ, G)                     # (B,n,3)
    d2 = (np.einsum("bkc,bkc->bk", r1, r1)[:, :, None]
          + np.einsum("bkc,bkc->bk", r2, r2)[:, None, :]
          - 2.0 * np.einsum("bkc,blc->bkl", r1, r2))       # (B,n,n)
    j_best = d2.argmin(axis=2)                             # best earth idx per ast idx
    prof = d2.min(axis=2)                                  # (B,n)
    is_min = (prof <= np.roll(prof, 1, axis=1)) & (prof <= np.roll(prof, -1, axis=1))
    masked = np.where(is_min, prof, np.inf)
    cand = np.argsort(masked, axis=1)[:, :n_cand]          # (B,c)
    valid = np.take_along_axis(masked, cand, axis=1) < np.inf
    cand = np.where(valid, cand, cand[:, :1])

    E1 = g[cand]                                           # (B,c)
    E2 = g[np.take_along_axis(j_best, cand, axis=1)]
    step = 2 * np.pi / n_coarse
    # flatten candidates into the batch dimension
    rep = lambda v: np.repeat(v, n_cand, axis=0)  # noqa: E731
    a_, e_, P_, Q_ = rep(a), rep(e), rep(P), rep(Q)
    ea_, ee_, EP_, EQ_ = rep(ea), rep(ee), rep(EP), rep(EQ)
    E1, E2 = E1.reshape(-1), E2.reshape(-1)
    off = np.linspace(-1.0, 1.0, n_fine)
    half = 1.5 * step
    for _ in range(levels):
        c1 = E1[:, None] + half * off[None, :]
        c2 = E2[:, None] + half * off[None, :]
        p1 = _positions(a_, e_, P_, Q_, c1)
        p2 = _positions(ea_, ee_, EP_, EQ_, c2)
        dd = ((p1[:, :, None, :] - p2[:, None, :, :]) ** 2).sum(-1)   # (Bc,f,f)
        k = dd.reshape(dd.shape[0], -1).argmin(axis=1)
        E1 = c1[np.arange(c1.shape[0]), k // n_fine]
        E2 = c2[np.arange(c2.shape[0]), k % n_fine]
        half = half * 2.0 / (n_fine - 1) * 1.5
    p1 = _positions(a_, e_, P_, Q_, E1[:, None])[:, 0]
    p2 = _positions(ea_, ee_, EP_, EQ_, E2[:, None])[:, 0]
    dist = np.sqrt(((p1 - p2) ** 2).sum(-1)).reshape(B, n_cand)
    return dist.min(axis=1)


def moid_batched(a, e, i, om, w, batch=4000):
    out = np.empty(len(a))
    for s in range(0, len(a), batch):
        sl = slice(s, s + batch)
        out[sl] = moid(a[sl], e[sl], i[sl], om[sl], w[sl])
    return out


# ----------------------------------------------------------------------------
# N1: Monte-Carlo label stability
# ----------------------------------------------------------------------------
def label_stability(df, n_samples, rng, sigma_h_grid=SIGMA_H_GRID):
    """Return DataFrame with p_PHA for each sigma_H in the grid (index = df.index).

    Objects that cannot reach MOID <= 0.05 AU even at q - 5 sigma_q are
    stable non-hazardous by construction (MOID >= q - Q_earth).
    """
    q_earth_ap = EARTH["a"] * (1 + EARTH["e"])
    reach = (df["q"] - 5 * df["sigma_q"].fillna(0)) < (q_earth_ap + MOID_LIMIT + 0.25)
    sub = df.loc[reach & (df["e"] < 1)]
    n = len(sub)
    print(f"[N1] Monte-Carlo on {n:,} reachable orbits x {n_samples} samples")

    t0 = time.time()
    e0, q0 = sub["e"].to_numpy(), sub["q"].to_numpy()
    i0, om0, w0 = sub["i"].to_numpy(), sub["om"].to_numpy(), sub["w"].to_numpy()
    se, sq = sub["sigma_e"].fillna(0).to_numpy(), sub["sigma_q"].fillna(0).to_numpy()
    si, so, sw = (sub[c].fillna(0).to_numpy() for c in ("sigma_i", "sigma_om", "sigma_w"))

    moid_nom = moid_batched(q0 / (1 - e0), e0, i0, om0, w0)
    samples = np.empty((n, n_samples), dtype=np.float32)
    for s in range(n_samples):
        e = np.clip(e0 + rng.standard_normal(n) * se, 0.0, 0.9999)
        q = np.clip(q0 + rng.standard_normal(n) * sq, 1e-4, None)
        i = np.clip(i0 + rng.standard_normal(n) * si, 0.0, 180.0)
        om = om0 + rng.standard_normal(n) * so
        w = w0 + rng.standard_normal(n) * sw
        samples[:, s] = moid_batched(q / (1 - e), e, i, om, w)
        if s % 32 == 0:
            print(f"    sample {s}/{n_samples}  ({time.time() - t0:.0f}s)")

    res = pd.DataFrame(index=df.index)
    res["moid_ours"] = np.nan
    res.loc[sub.index, "moid_ours"] = moid_nom
    # MOID shift between our solver and JPL (Earth model / epoch differences):
    # we centre the MC cloud on the *catalogue* MOID so p_PHA refers to the
    # official value, and use our solver only for the spread.
    shift = sub["moid"].to_numpy() - moid_nom
    shift = np.where(np.isfinite(shift), shift, 0.0)
    cloud = samples + shift[:, None].astype(np.float32)
    in_moid = (cloud <= MOID_LIMIT)
    res["p_moid"] = 0.0
    res.loc[sub.index, "p_moid"] = in_moid.mean(axis=1)
    H = df.loc[sub.index, "H"].to_numpy()
    for sh in sigma_h_grid:
        col = f"p_pha_sH{sh}"
        res[col] = ((df["moid"] <= MOID_LIMIT) & (df["H"] <= H_LIMIT)).astype(float) * 0.0
        if sh == 0:
            p_h = (H <= H_LIMIT).astype(float)[:, None]
            p = (in_moid * p_h).mean(axis=1)
        else:
            Hs = H[:, None] + rng.standard_normal((n, n_samples)) * sh
            p = (in_moid & (Hs <= H_LIMIT)).mean(axis=1)
        res.loc[sub.index, col] = np.nan_to_num(p)
    print(f"[N1] done in {time.time() - t0:.0f}s")
    return res


# ----------------------------------------------------------------------------
# Models + conformal
# ----------------------------------------------------------------------------
def make_model(seed):
    return HistGradientBoostingClassifier(
        max_iter=400, learning_rate=0.06, max_leaf_nodes=31, l2_regularization=1.0,
        early_stopping=True, validation_fraction=0.1, n_iter_no_change=30,
        class_weight="balanced", random_state=seed)


def fit(X, y_hard, p_soft, seed, soft):
    model = make_model(seed)
    if not soft:
        model.fit(X, y_hard)
        return model
    # soft labels via the duplication trick: each row appears as a positive
    # with weight p and a negative with weight (1-p); only fragile rows differ.
    frag = (p_soft > 0) & (p_soft < 1)
    Xd = np.vstack([X, X[frag]])
    yd = np.concatenate([(p_soft >= 0.5).astype(int), (p_soft[frag] < 0.5).astype(int)])
    wd = np.concatenate([np.where(p_soft >= 0.5, p_soft, 1 - p_soft),
                         np.where(p_soft[frag] < 0.5, p_soft[frag], 1 - p_soft[frag])])
    wd = np.where(wd <= 0, 1e-6, wd)
    model.fit(Xd, yd, sample_weight=wd)
    return model


def conformal_thresholds(score_cal, y_cal, alpha_h, alpha_s):
    """Mondrian split conformal. Nonconformity for class c: 1 - p(c)."""
    def q(scores, alpha):
        n = len(scores)
        level = min(1.0, np.ceil((n + 1) * (1 - alpha)) / n)
        return float(np.quantile(scores, level, method="higher"))
    q_h = q(1 - score_cal[y_cal == 1], alpha_h)
    q_s = q(score_cal[y_cal == 0], alpha_s)
    return q_h, q_s


def triage(score, q_h, q_s):
    has_h = (1 - score) <= q_h
    has_s = score <= q_s
    out = np.where(has_h & ~has_s, "HAZARDOUS",
                   np.where(has_s & ~has_h, "SAFE", "FOLLOW-UP"))
    return out


def evaluate(y, p_soft, score, tri, fragile):
    pos = y == 1
    called_h = tri == "HAZARDOUS"
    called_s = tri == "SAFE"
    follow = tri == "FOLLOW-UP"
    return {
        "pr_auc": average_precision_score(y, score),
        "roc_auc": roc_auc_score(y, score),
        "brier_vs_soft": float(np.mean((score - p_soft) ** 2)),
        "brier_vs_hard": brier_score_loss(y, score),
        "pr_auc_stable": average_precision_score(y[~fragile], score[~fragile]),
        "pha_not_called_safe": float((~called_s[pos]).mean()),        # conformal coverage
        "pha_called_hazardous": float(called_h[pos].mean()),
        "precision_hazardous": float(y[called_h].mean()) if called_h.any() else np.nan,
        "followup_rate": float(follow.mean()),
        "followup_count": int(follow.sum()),
        "missed_pha": int((called_s & pos).sum()),
        "n_pha_test": int(pos.sum()),
        "fragile_in_followup": float(follow[fragile].mean()) if fragile.any() else np.nan,
        "fragile_in_safe_or_haz": float((~follow[fragile]).mean()) if fragile.any() else np.nan,
        "n_fragile_test": int(fragile.sum()),
        "followup_enrichment": (float(fragile[follow].mean()) / max(fragile.mean(), 1e-12))
        if follow.any() else np.nan,
    }


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT.parent / "Asteroid_Dataset" / "dataset.csv"))
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--deploy-labels", choices=["soft", "hard"], default="soft",
                    help="which label variant is exported to ml-service (default: soft = the novelty)")
    ap.add_argument("--reuse-mc", action="store_true",
                    help="reuse results/novelty/cache/stability.pkl instead of re-running the Monte-Carlo")
    args = ap.parse_args()
    for d in (OUT, FIG, MODELS, DATASET_DIR):
        d.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)

    print("[load]", args.data)
    df = pd.read_csv(args.data, usecols=USECOLS, low_memory=False)
    df = df[df["pha"].isin(["Y", "N"]) & (df["e"] < 1) & df["H"].notna() & df["moid"].notna()]
    df = df.reset_index(drop=True)
    if args.quick:
        keep = (df["pha"] == "Y") | (df["neo"] == "Y") | (rng.random(len(df)) < 0.05)
        df = df[keep].reset_index(drop=True)
        args.samples, args.seeds = 32, 2
    df["y"] = (df["pha"] == "Y").astype(int)
    df["rule"] = ((df["moid"] <= MOID_LIMIT) & (df["H"] <= H_LIMIT)).astype(int)
    print(f"[load] {len(df):,} rows, PHA = {df.y.sum():,} ({df.y.mean():.4%})")

    # --- catalogue consistency (label noise already present in the data) -----
    incons = df[df["y"] != df["rule"]]
    incons[["full_name", "pha", "H", "moid", "neo", "class"]].to_csv(OUT / "catalog_rule_disagreements.csv", index=False)
    print(f"[data] {len(incons)} rows where catalogue pha flag != (moid<=0.05 & H<=22)")

    # --- N1 -------------------------------------------------------------------
    cache = OUT / "cache" / ("stability_quick.pkl" if args.quick else "stability.pkl")
    if args.reuse_mc and cache.exists():
        stab = pd.read_pickle(cache)
        print("[N1] reused", cache)
    else:
        stab = label_stability(df, args.samples, rng)
        cache.parent.mkdir(parents=True, exist_ok=True)
        stab.to_pickle(cache)
    df = pd.concat([df, stab], axis=1)
    p_col = f"p_pha_sH{SIGMA_H_DEFAULT}"
    df["p_pha"] = df[p_col]
    df["fragile"] = (df["p_pha"] > FRAGILE_LO) & (df["p_pha"] < FRAGILE_HI)

    neo = df["moid_ours"].notna()
    err = (df.loc[neo, "moid_ours"] - df.loc[neo, "moid"]).abs()
    near = neo & (df["moid"] < 0.2)
    moid_val = {
        "n_validated": int(neo.sum()),
        "median_abs_err_AU": float(err.median()),
        "p95_abs_err_AU": float(err.quantile(0.95)),
        "median_abs_err_AU_moid_lt_0.2": float((df.loc[near, "moid_ours"] - df.loc[near, "moid"]).abs().median()),
        "label_agreement_ours_vs_catalog_moid": float(
            ((df.loc[near, "moid_ours"] <= MOID_LIMIT) == (df.loc[near, "moid"] <= MOID_LIMIT)).mean()),
    }
    sens = []
    for sh in SIGMA_H_GRID:
        p = df[f"p_pha_sH{sh}"]
        fr = (p > FRAGILE_LO) & (p < FRAGILE_HI)
        sens.append({"sigma_H": sh, "fragile_total": int(fr.sum()),
                     "fragile_among_catalog_PHA": int((fr & (df.y == 1)).sum()),
                     "fragile_among_catalog_nonPHA": int((fr & (df.y == 0)).sum()),
                     "PHA_with_p_lt_0.5": int(((p < 0.5) & (df.y == 1)).sum()),
                     "nonPHA_with_p_ge_0.5": int(((p >= 0.5) & (df.y == 0)).sum()),
                     "expected_PHA_count": float(p.sum())})
    sens = pd.DataFrame(sens)
    sens.to_csv(OUT / "label_stability_sensitivity.csv", index=False)
    orbit_only = (df["p_moid"] > FRAGILE_LO) & (df["p_moid"] < FRAGILE_HI)
    print(sens.to_string(index=False))

    # --- N2 + N3 + N4 ---------------------------------------------------------
    rows, curves = [], {}
    bundles = {}
    for seed in range(args.seeds):
        idx = np.arange(len(df))
        tr, tmp = train_test_split(idx, test_size=0.4, stratify=df["y"], random_state=seed)
        ca, te = train_test_split(tmp, test_size=0.5, stratify=df["y"].iloc[tmp], random_state=seed)
        for setting, feats in (("full", FEATURES_FULL), ("leakage_free", FEATURES_LEAKFREE)):
            X = df[feats].to_numpy(float)
            for soft in (False, True):
                t0 = time.time()
                m = fit(X[tr], df["y"].to_numpy()[tr], df["p_pha"].to_numpy()[tr], seed, soft)
                s_ca = m.predict_proba(X[ca])[:, 1]
                s_te = m.predict_proba(X[te])[:, 1]
                for alpha in (0.01, 0.05):
                    q_h, q_s = conformal_thresholds(s_ca, df["y"].to_numpy()[ca], alpha, 0.01)
                    tri = triage(s_te, q_h, q_s)
                    r = evaluate(df["y"].to_numpy()[te], df["p_pha"].to_numpy()[te], s_te, tri,
                                 df["fragile"].to_numpy()[te])
                    r.update(seed=seed, setting=setting, labels="soft" if soft else "hard",
                             alpha_hazard=alpha, q_h=q_h, q_s=q_s, fit_s=time.time() - t0)
                    rows.append(r)
                    if seed == 0 and alpha == 0.01:
                        key = f"{setting}/{'soft' if soft else 'hard'}"
                        curves[key] = precision_recall_curve(df["y"].to_numpy()[te], s_te)
                        bundles[key] = dict(model=m, features=feats, q_h=q_h, q_s=q_s, alpha_hazard=alpha,
                                            alpha_safe=0.01, setting=setting, labels="soft" if soft else "hard",
                                            n_cal_pha=int(df["y"].to_numpy()[ca].sum()), sigma_H=SIGMA_H_DEFAULT,
                                            test_metrics={k: (float(v) if isinstance(v, (int, float, np.floating)) else v)
                                                          for k, v in r.items()})
                print(f"  seed {seed} {setting:12s} {'soft' if soft else 'hard'}  "
                      f"PR-AUC {rows[-2]['pr_auc']:.4f}  cover {rows[-2]['pha_not_called_safe']:.3f}  "
                      f"follow-up {rows[-2]['followup_count']}")
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "conformal_runs.csv", index=False)
    metric_cols = ["pr_auc", "roc_auc", "pr_auc_stable", "brier_vs_soft", "pha_not_called_safe",
                   "pha_called_hazardous", "precision_hazardous", "followup_rate", "followup_count",
                   "missed_pha", "fragile_in_followup", "followup_enrichment"]
    summary = res.groupby(["setting", "labels", "alpha_hazard"])[metric_cols].agg(["mean", "std"])
    summary.columns = [f"{a}_{b}" for a, b in summary.columns]
    summary.reset_index().to_csv(OUT / "conformal_summary.csv", index=False)
    print(summary.round(4).to_string())

    # --- export model bundles for ml-service -----------------------------------
    for setting in ("full", "leakage_free"):
        pick = bundles[f"{setting}/{args.deploy_labels}"]
        joblib.dump(pick, MODELS / f"ouls_{setting}.joblib", compress=3)
        print(f"[export] ml-service/models/ouls_{setting}.joblib  ({pick['labels']} labels)")

    # --- datasets for the repo / PHP catalogue --------------------------------
    keep_cols = ["id", "full_name", "neo", "pha", "class", "H", "diameter", "albedo", "e", "a", "q", "i",
                 "om", "w", "tp", "moid", "sigma_e", "sigma_q", "sigma_i", "sigma_om", "sigma_w",
                 "moid_ours", "p_moid", "p_pha", "fragile"]
    rs = np.random.default_rng(7)
    take = (df["y"] == 1) | df["fragile"] | (rs.random(len(df)) < 20000 / len(df))
    df.loc[take, keep_cols].to_csv(DATASET_DIR / "asteroids_sample.csv", index=False, float_format="%.10g")
    cat = pd.concat([df[df.fragile].sample(min(120, int(df.fragile.sum())), random_state=1),
                     df[(df.y == 1) & ~df.fragile].sample(120, random_state=1),
                     df[(df.neo == "Y") & (df.y == 0) & ~df.fragile].sample(120, random_state=1),
                     df[(df.neo == "N")].sample(140, random_state=1)])
    cat[keep_cols].drop_duplicates("id").to_csv(DATASET_DIR / "catalog_seed.csv", index=False, float_format="%.10g")

    summary_json = {"moid_validation": moid_val,
                    "n_rows": int(len(df)), "n_pha": int(df.y.sum()),
                    "catalog_rule_disagreements": int(len(incons)),
                    "fragile_total_sigmaH0.3": int(df.fragile.sum()),
                    "fragile_orbit_only": int(orbit_only.sum()),
                    "samples_per_orbit": args.samples, "seeds": args.seeds}
    (OUT / "novelty_summary.json").write_text(json.dumps(summary_json, indent=2))
    print(json.dumps(summary_json, indent=2))

    # --- figures ---------------------------------------------------------------
    blue, orange, red, grey = "#2b5c8a", "#e07a1f", "#c8443a", "#8d99a6"
    v = df[neo & (df["moid"] < 0.5)]
    fig, ax = plt.subplots(figsize=(5.2, 4.6))
    ax.scatter(v["moid"], v["moid_ours"], s=2, alpha=.35, color=blue)
    ax.plot([0, .5], [0, .5], color=red, lw=1)
    ax.axvline(MOID_LIMIT, color=grey, ls="--", lw=.8)
    ax.set(xlabel="JPL catalogue MOID (AU)", ylabel="Our solver MOID (AU)", title="MOID solver validation")
    fig.tight_layout(); fig.savefig(FIG / "n1_moid_validation.png", dpi=200); plt.close(fig)

    z = df[(df["moid"] < 0.12) & (df["H"].between(19, 25))]
    fig, ax = plt.subplots(figsize=(6.4, 4.6))
    sc = ax.scatter(z["moid"], z["H"], c=z["p_pha"], cmap="coolwarm", s=4, vmin=0, vmax=1)
    ax.axvline(MOID_LIMIT, color="k", lw=.8); ax.axhline(H_LIMIT, color="k", lw=.8)
    ax.set(xlabel="Earth MOID (AU)", ylabel="Absolute magnitude H",
           title=f"Label stability p_PHA (sigma_H = {SIGMA_H_DEFAULT})")
    ax.invert_yaxis(); fig.colorbar(sc, label="P(PHA | catalogue uncertainty)")
    fig.tight_layout(); fig.savefig(FIG / "n1_label_stability_map.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.4, 3.8))
    ax.plot(sens["sigma_H"], sens["fragile_total"], "o-", color=blue, label="fragile labels (all)")
    ax.plot(sens["sigma_H"], sens["fragile_among_catalog_PHA"], "s-", color=red, label="fragile among catalogue PHAs")
    ax.set(xlabel="assumed sigma_H (mag)", ylabel="objects", title="Sensitivity to H uncertainty")
    ax.legend(); fig.tight_layout(); fig.savefig(FIG / "n1_sigmaH_sensitivity.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.4, 4.2))
    styles = {"full/hard": (blue, "-"), "full/soft": (blue, "--"),
              "leakage_free/hard": (orange, "-"), "leakage_free/soft": (orange, "--")}
    for k, (p, r, _) in curves.items():
        ax.plot(r, p, color=styles[k][0], ls=styles[k][1], label=k)
    ax.set(xlabel="Recall (PHA)", ylabel="Precision (PHA)", title="PR curves, seed 0 test set")
    ax.legend(); fig.tight_layout(); fig.savefig(FIG / "n2_pr_curves.png", dpi=200); plt.close(fig)

    s01 = res[(res.alpha_hazard == 0.01)].groupby(["setting", "labels"])
    fig, ax = plt.subplots(figsize=(6.2, 3.8))
    lab = [f"{a}\n{b}" for a, b in s01.groups.keys()]
    x = np.arange(len(lab))
    ax.bar(x - .2, s01["pha_not_called_safe"].mean(), .4, color=blue, label="PHA coverage (not SAFE)")
    ax.bar(x + .2, s01["followup_rate"].mean() * 100, .4, color=orange, label="FOLLOW-UP rate (%)")
    ax.axhline(0.99, color=red, ls="--", lw=.8)
    ax.set_xticks(x, lab); ax.set_title("Conformal triage, alpha = 0.01 (mean of seeds)")
    ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(FIG / "n3_conformal_triage.png", dpi=200); plt.close(fig)
    print("[done] figures in", FIG)


if __name__ == "__main__":
    main()
