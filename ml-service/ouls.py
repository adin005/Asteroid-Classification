"""Orbit-Uncertainty Label Stability (OULS) - inference-side helpers.

Same MOID solver as research/uncertainty_conformal.py (kept in sync), used by
the /stability endpoint to Monte-Carlo a single asteroid's PHA label.
"""
from __future__ import annotations

import numpy as np

MOID_LIMIT = 0.05
H_LIMIT = 22.0
EARTH = dict(a=1.00000261, e=0.01671123, i=0.0, om=0.0, w=102.93768193)


def _pq_vectors(i_deg, om_deg, w_deg):
    i, om, w = np.radians(i_deg), np.radians(om_deg), np.radians(w_deg)
    ci, si, co, so, cw, sw = np.cos(i), np.sin(i), np.cos(om), np.sin(om), np.cos(w), np.sin(w)
    P = np.stack([cw * co - sw * so * ci, cw * so + sw * co * ci, sw * si], axis=-1)
    Q = np.stack([-sw * co - cw * so * ci, -sw * so + cw * co * ci, cw * si], axis=-1)
    return P, Q


def _positions(a, e, P, Q, E):
    b = a * np.sqrt(1.0 - e * e)
    x = a[:, None] * (np.cos(E) - e[:, None])
    y = b[:, None] * np.sin(E)
    return x[..., None] * P[:, None, :] + y[..., None] * Q[:, None, :]


_EP, _EQ = _pq_vectors(np.array([EARTH["i"]]), np.array([EARTH["om"]]), np.array([EARTH["w"]]))


def moid(a, e, i, om, w, n_coarse=72, n_cand=3, levels=9, n_fine=9):
    """Earth MOID (AU) for B orbits given a (AU), e, i/om/w (degrees)."""
    a, e, i, om, w = (np.atleast_1d(np.asarray(v, dtype=float)) for v in (a, e, i, om, w))
    B = a.size
    P, Q = _pq_vectors(i, om, w)
    ea, ee = np.full(B, EARTH["a"]), np.full(B, EARTH["e"])
    EP, EQ = np.repeat(_EP, B, axis=0), np.repeat(_EQ, B, axis=0)
    g = np.linspace(0.0, 2 * np.pi, n_coarse, endpoint=False)
    G = np.broadcast_to(g, (B, n_coarse))
    r1, r2 = _positions(a, e, P, Q, G), _positions(ea, ee, EP, EQ, G)
    d2 = (np.einsum("bkc,bkc->bk", r1, r1)[:, :, None] + np.einsum("bkc,bkc->bk", r2, r2)[:, None, :]
          - 2.0 * np.einsum("bkc,blc->bkl", r1, r2))
    j_best, prof = d2.argmin(axis=2), d2.min(axis=2)
    is_min = (prof <= np.roll(prof, 1, axis=1)) & (prof <= np.roll(prof, -1, axis=1))
    masked = np.where(is_min, prof, np.inf)
    cand = np.argsort(masked, axis=1)[:, :n_cand]
    valid = np.take_along_axis(masked, cand, axis=1) < np.inf
    cand = np.where(valid, cand, cand[:, :1])
    E1, E2 = g[cand].reshape(-1), g[np.take_along_axis(j_best, cand, axis=1)].reshape(-1)
    rep = lambda v: np.repeat(v, n_cand, axis=0)  # noqa: E731
    a_, e_, P_, Q_, ea_, ee_, EP_, EQ_ = map(rep, (a, e, P, Q, ea, ee, EP, EQ))
    off = np.linspace(-1.0, 1.0, n_fine)
    half = 1.5 * 2 * np.pi / n_coarse
    for _ in range(levels):
        c1, c2 = E1[:, None] + half * off, E2[:, None] + half * off
        p1, p2 = _positions(a_, e_, P_, Q_, c1), _positions(ea_, ee_, EP_, EQ_, c2)
        dd = ((p1[:, :, None, :] - p2[:, None, :, :]) ** 2).sum(-1)
        k = dd.reshape(dd.shape[0], -1).argmin(axis=1)
        rows = np.arange(c1.shape[0])
        E1, E2 = c1[rows, k // n_fine], c2[rows, k % n_fine]
        half = half * 2.0 / (n_fine - 1) * 1.5
    p1 = _positions(a_, e_, P_, Q_, E1[:, None])[:, 0]
    p2 = _positions(ea_, ee_, EP_, EQ_, E2[:, None])[:, 0]
    return np.sqrt(((p1 - p2) ** 2).sum(-1)).reshape(B, n_cand).min(axis=1)


def label_stability(e, q, i, om, w, H, sig, sigma_h=0.3, n=512, seed=0, moid_catalog=None):
    """Monte-Carlo P(PHA) for one asteroid. sig: dict of sigma_e/q/i/om/w (0 if unknown)."""
    rng = np.random.default_rng(seed)
    nominal = float(moid(q / (1 - e), e, i, om, w)[0])
    es = np.clip(e + rng.standard_normal(n) * sig.get("sigma_e", 0.0), 0.0, 0.9999)
    qs = np.clip(q + rng.standard_normal(n) * sig.get("sigma_q", 0.0), 1e-4, None)
    is_ = np.clip(i + rng.standard_normal(n) * sig.get("sigma_i", 0.0), 0.0, 180.0)
    oms = om + rng.standard_normal(n) * sig.get("sigma_om", 0.0)
    ws = w + rng.standard_normal(n) * sig.get("sigma_w", 0.0)
    cloud = moid(qs / (1 - es), es, is_, oms, ws)
    if moid_catalog is not None:          # centre on the official value
        cloud = cloud + (moid_catalog - nominal)
    Hs = H + rng.standard_normal(n) * sigma_h
    hits = (cloud <= MOID_LIMIT) & (Hs <= H_LIMIT)
    p = float(hits.mean())
    return {
        "moid_computed_au": nominal,
        "moid_used_au": float(moid_catalog) if moid_catalog is not None else nominal,
        "moid_p05_au": float(np.quantile(cloud, 0.05)),
        "moid_p95_au": float(np.quantile(cloud, 0.95)),
        "p_moid_le_limit": float((cloud <= MOID_LIMIT).mean()),
        "p_h_le_limit": float((Hs <= H_LIMIT).mean()),
        "p_pha": p,
        "label_status": "FRAGILE" if 0.05 < p < 0.95 else ("STABLE-PHA" if p >= 0.95 else "STABLE-NON-PHA"),
        "samples": n,
        "sigma_H_assumed": sigma_h,
    }
