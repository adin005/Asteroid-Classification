"""ML inference microservice (internal, called by the PHP backend over the
Docker network).  Serves:
  GET  /health
  GET  /model-info
  POST /predict     uncertainty-aware model + Mondrian conformal triage
  POST /stability   Monte-Carlo label stability of one orbit (OULS)
"""
from __future__ import annotations

import math
import os
from pathlib import Path

import joblib
import numpy as np
from flask import Flask, jsonify, request

from ouls import label_stability

BASE = Path(__file__).resolve().parent
MODEL_DIR = Path(os.environ.get("MODEL_DIR", BASE / "models"))
MODES = {
    "full": MODEL_DIR / "ouls_full.joblib",
    "leakage_free": MODEL_DIR / "ouls_leakage_free.joblib",
}
BUNDLES = {mode: joblib.load(path) for mode, path in MODES.items()}
OPTIONAL = {"diameter", "albedo"}
SIGMA_KEYS = ("sigma_e", "sigma_q", "sigma_i", "sigma_om", "sigma_w")
MODEL_VERSION = os.environ.get("MODEL_VERSION", "ouls-1.0.0")

app = Flask(__name__)


def _num(value, name, optional=False):
    if value is None or value == "":
        if optional:
            return math.nan
        raise ValueError(f"Missing value for {name}")
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number") from None
    if not math.isfinite(v):
        raise ValueError(f"{name} must be finite")
    return v


def _bundle_info(mode):
    b = BUNDLES[mode]
    return {
        "mode": mode,
        "features": b["features"],
        "labels": b["labels"],
        "alpha_hazard": b["alpha_hazard"],
        "alpha_safe": b["alpha_safe"],
        "n_cal_pha": b["n_cal_pha"],
        "test_pr_auc": round(b["test_metrics"]["pr_auc"], 4),
        "test_pha_coverage": round(b["test_metrics"]["pha_not_called_safe"], 4),
    }


@app.get("/health")
def health():
    return jsonify(status="ok", service="ml-service", version=MODEL_VERSION, modes=list(BUNDLES))


@app.get("/model-info")
def model_info():
    return jsonify(version=MODEL_VERSION, models=[_bundle_info(m) for m in BUNDLES])


@app.post("/predict")
def predict():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Expected a JSON object"), 400
    mode = data.pop("mode", "full")
    if mode not in BUNDLES:
        return jsonify(error=f"mode must be one of {sorted(BUNDLES)}"), 400
    b = BUNDLES[mode]
    feats = b["features"]
    missing = [f for f in feats if f not in data]
    if missing:
        return jsonify(error="Input schema mismatch", missing=missing), 400
    try:
        row = [_num(data[f], f, optional=f in OPTIONAL) for f in feats]
    except ValueError as exc:
        return jsonify(error=str(exc)), 400

    score = float(b["model"].predict_proba(np.array([row]))[0, 1])
    in_h = (1 - score) <= b["q_h"]
    in_s = score <= b["q_s"]
    if in_h and not in_s:
        decision = "HAZARDOUS"
    elif in_s and not in_h:
        decision = "SAFE"
    else:
        decision = "FOLLOW-UP"
    pred_set = [c for c, inside in (("hazardous", in_h), ("safe", in_s)) if inside]
    return jsonify(
        mode=mode,
        model_version=MODEL_VERSION,
        hazardous_score=score,
        decision=decision,
        prediction_set=pred_set,
        prediction=int(decision == "HAZARDOUS"),
        guarantee=(f"A true PHA is called SAFE with probability <= {b['alpha_hazard']:.0%} "
                   f"(Mondrian split-conformal, {b['n_cal_pha']} calibration PHAs)."),
        disclaimer="Research/teaching prototype only. Not an official hazard assessment.",
    )


@app.post("/stability")
def stability():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Expected a JSON object"), 400
    try:
        e = _num(data.get("e"), "e")
        q = _num(data.get("q"), "q")
        i = _num(data.get("i"), "i")
        om = _num(data.get("om"), "om")
        w = _num(data.get("w"), "w")
        H = _num(data.get("H"), "H")
        sig = {k: abs(_num(data.get(k, 0), k)) for k in SIGMA_KEYS}
        sigma_h = abs(_num(data.get("sigma_H", 0.3), "sigma_H"))
        n = int(_num(data.get("samples", 512), "samples"))
        moid_cat = data.get("moid")
        moid_cat = None if moid_cat in (None, "") else _num(moid_cat, "moid")
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    if not (0 <= e < 1):
        return jsonify(error="e must be in [0, 1) (closed orbits only)"), 400
    if q <= 0 or not (0 <= i <= 180):
        return jsonify(error="q must be > 0 and i in [0, 180]"), 400
    n = max(64, min(n, 4096))
    return jsonify(label_stability(e, q, i, om, w, H, sig, sigma_h=sigma_h, n=n, moid_catalog=moid_cat))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
