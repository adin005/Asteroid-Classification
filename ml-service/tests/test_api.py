import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from app import app, BUNDLES  # noqa: E402
from ouls import moid  # noqa: E402

PAYLOAD = json.loads((HERE / "test_payload.json").read_text(encoding="utf-8"))
client = app.test_client()


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert set(r.get_json()["modes"]) == {"full", "leakage_free"}


def test_model_info():
    r = client.get("/model-info")
    assert r.status_code == 200
    assert len(r.get_json()["models"]) == 2


def test_predict_full_hazardous_sample():
    r = client.post("/predict", json=dict(PAYLOAD, mode="full"))
    assert r.status_code == 200, r.get_json()
    body = r.get_json()
    assert body["decision"] in {"HAZARDOUS", "SAFE", "FOLLOW-UP"}
    # the sample is a catalogued PHA, the conformal layer must not call it SAFE
    assert body["decision"] != "SAFE"
    assert 0.0 <= body["hazardous_score"] <= 1.0


def test_predict_leakage_free_ignores_extra_fields():
    r = client.post("/predict", json=dict(PAYLOAD, mode="leakage_free"))
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["mode"] == "leakage_free"


def test_predict_optional_fields_may_be_null():
    r = client.post("/predict", json=dict(PAYLOAD, diameter=None, albedo=None))
    assert r.status_code == 200


def test_predict_missing_feature():
    bad = dict(PAYLOAD)
    bad.pop("moid")
    assert client.post("/predict", json=bad).status_code == 400


def test_predict_bad_mode_and_bad_json():
    assert client.post("/predict", json=dict(PAYLOAD, mode="nope")).status_code == 400
    assert client.post("/predict", data="x", content_type="application/json").status_code == 400
    assert client.post("/predict", json=dict(PAYLOAD, e="abc")).status_code == 400


def test_moid_solver_matches_simple_geometry():
    # circular orbit at 1.5 AU in the ecliptic: MOID to Earth ~ 1.5 - Q_earth
    m = moid(1.5, 0.0, 0.0, 0.0, 0.0)[0]
    assert abs(m - (1.5 - 1.00000261 * (1 + 0.01671123))) < 1e-3


def test_stability_endpoint():
    body = {"e": 0.827, "q": 0.1865, "i": 22.82, "om": 88.0, "w": 31.4, "H": 16.9,
            "sigma_e": 1e-7, "sigma_q": 1e-7, "sigma_i": 1e-5, "sigma_om": 1e-4, "sigma_w": 1e-4,
            "samples": 128}
    r = client.post("/stability", json=body)
    assert r.status_code == 200, r.get_json()
    out = r.get_json()
    assert 0.0 <= out["p_pha"] <= 1.0
    assert out["label_status"] in {"FRAGILE", "STABLE-PHA", "STABLE-NON-PHA"}


def test_stability_rejects_open_orbit():
    r = client.post("/stability", json={"e": 1.2, "q": 1, "i": 1, "om": 1, "w": 1, "H": 20})
    assert r.status_code == 400


def test_bundles_loaded():
    for b in BUNDLES.values():
        assert 0 < b["alpha_hazard"] < 1
