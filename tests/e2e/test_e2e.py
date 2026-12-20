"""
End-to-end tests against the running Docker Compose stack.

    docker compose up -d --build
    python -m pytest -v tests/e2e          # FRONTEND_URL / BACKEND_URL override the defaults

Every request goes over real HTTP: browser-facing nginx -> PHP API ->
Python ml-service on the Docker bridge network.  Standard library only.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
import uuid

import pytest

FRONTEND = os.environ.get("FRONTEND_URL", "http://localhost:8088").rstrip("/")
BACKEND = os.environ.get("BACKEND_URL", "http://localhost:8080").rstrip("/")
ORIGIN = os.environ.get("CORS_ORIGIN", "http://localhost:4200")

HAZARDOUS = {"e": 0.8270213269059251, "a": 1.078168924000127, "q": 0.1865002298448085,
             "i": 22.82211332714178, "tp": 2459191.2305841125, "H": 16.9, "diameter": 1.0,
             "albedo": 0.51, "moid": 0.0342447}
# main-belt asteroid 1 Ceres: clearly not hazardous
SAFE = {"e": 0.0760090265983052, "a": 2.769165148633284, "q": 2.558683601195717,
        "i": 10.59406719506626, "tp": 2458238.754129318, "H": 3.4, "diameter": 939.4,
        "albedo": 0.09, "moid": 1.59478}


def http(method, url, body=None, token=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/json")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode()
            return r.status, dict(r.headers), (json.loads(raw) if raw and "json" in r.headers.get("Content-Type", "") else raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            parsed = json.loads(raw)
        except ValueError:
            parsed = raw
        return e.code, dict(e.headers), parsed


@pytest.fixture(scope="session", autouse=True)
def stack_ready():
    deadline = time.time() + 180
    last = None
    while time.time() < deadline:
        try:
            status, _, body = http("GET", f"{FRONTEND}/api/health")
            last = (status, body)
            if status == 200 and body.get("ml_service") == "ok":
                return
        except OSError as exc:
            last = exc
        time.sleep(3)
    pytest.fail(f"stack not healthy in time: {last}")


@pytest.fixture(scope="session")
def user():
    email = f"e2e-{uuid.uuid4().hex[:10]}@example.com"
    status, _, body = http("POST", f"{FRONTEND}/api/auth/register",
                           {"name": "E2E Bot", "email": email, "password": "e2e-password-123"})
    assert status == 201, body
    return {"email": email, "token": body["token"]}


# ----------------------------------------------------------------- frontend
def test_frontend_serves_angular_app():
    status, headers, html = http("GET", f"{FRONTEND}/")
    assert status == 200
    assert "<app-root>" in html
    assert "env.js" in html


def test_frontend_runtime_config_and_spa_fallback():
    status, _, js = http("GET", f"{FRONTEND}/env.js")
    assert status == 200 and "apiBaseUrl" in js
    status, _, html = http("GET", f"{FRONTEND}/catalog/1")      # deep link -> index.html
    assert status == 200 and "<app-root>" in html


# ----------------------------------------------------------------- health / CORS
def test_health_through_nginx_reports_all_tiers():
    status, _, body = http("GET", f"{FRONTEND}/api/health")
    assert status == 200
    assert body["database"] == "ok" and body["ml_service"] == "ok"
    assert body["catalog_size"] > 100


def test_cors_preflight_on_php_api():
    status, headers, _ = http("OPTIONS", f"{BACKEND}/api/predictions", headers={
        "Origin": ORIGIN, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type"})
    assert status == 204
    assert headers.get("Access-Control-Allow-Origin") == ORIGIN
    assert "Authorization" in headers.get("Access-Control-Allow-Headers", "")


def test_cors_rejects_unknown_origin():
    _, headers, _ = http("GET", f"{BACKEND}/api/health", headers={"Origin": "http://evil.example"})
    assert "Access-Control-Allow-Origin" not in headers


# ----------------------------------------------------------------- user flows
def test_register_login_me(user):
    status, _, body = http("POST", f"{FRONTEND}/api/auth/login",
                           {"email": user["email"], "password": "e2e-password-123"})
    assert status == 200 and body["token"]
    status, _, me = http("GET", f"{FRONTEND}/api/auth/me", token=body["token"])
    assert status == 200 and me["user"]["email"] == user["email"]


def test_wrong_password_rejected(user):
    status, _, _ = http("POST", f"{FRONTEND}/api/auth/login", {"email": user["email"], "password": "nope-nope"})
    assert status == 401


# ----------------------------------------------------------------- catalogue
def test_catalog_listing_and_detail():
    status, _, page = http("GET", f"{FRONTEND}/api/asteroids?limit=5")
    assert status == 200 and len(page["data"]) == 5 and page["total"] > 100
    first = page["data"][0]
    assert first["label_status"] == "FRAGILE"               # fragile labels listed first
    status, _, detail = http("GET", f"{FRONTEND}/api/asteroids/{first['id']}")
    assert status == 200 and detail["data"]["name"] == first["name"]


def test_catalog_filters():
    _, _, pha = http("GET", f"{FRONTEND}/api/asteroids?status=pha&limit=100")
    assert pha["total"] > 0 and all(a["pha"] for a in pha["data"])
    status, _, _ = http("GET", f"{FRONTEND}/api/asteroids/99999999")
    assert status == 404


# ----------------------------------------------------------------- research flows
def test_label_stability_monte_carlo_for_a_fragile_object():
    _, _, page = http("GET", f"{FRONTEND}/api/asteroids?status=fragile&limit=1")
    a = page["data"][0]
    status, _, body = http("POST", f"{FRONTEND}/api/asteroids/{a['id']}/stability", {"sigma_H": 0.3})
    assert status == 200, body
    s = body["stability"]
    assert 0.0 <= s["p_pha"] <= 1.0 and s["samples"] == 1024
    assert s["moid_p05_au"] <= s["moid_used_au"] + 1e-9 <= s["moid_p95_au"] + 1e-6


def test_prediction_requires_login():
    status, _, _ = http("POST", f"{FRONTEND}/api/predictions", HAZARDOUS)
    assert status == 401


def test_hazardous_asteroid_is_never_called_safe(user):
    status, _, body = http("POST", f"{FRONTEND}/api/predictions", dict(HAZARDOUS, mode="full"), token=user["token"])
    assert status == 201, body
    p = body["data"]
    assert p["decision"] in ("HAZARDOUS", "FOLLOW-UP")
    assert "hazardous" in p["prediction_set"]
    assert p["hazardous_score"] > 0.5


def test_safe_main_belt_asteroid(user):
    status, _, body = http("POST", f"{FRONTEND}/api/predictions", dict(SAFE, mode="full"), token=user["token"])
    assert status == 201, body
    assert body["data"]["decision"] == "SAFE"


def test_leakage_free_model_is_served(user):
    status, _, body = http("POST", f"{FRONTEND}/api/predictions", dict(SAFE, mode="leakage_free"), token=user["token"])
    assert status == 201, body
    assert body["data"]["mode"] == "leakage_free"


def test_invalid_input_is_rejected_by_php_before_the_model(user):
    status, _, body = http("POST", f"{FRONTEND}/api/predictions", dict(HAZARDOUS, albedo=4.0), token=user["token"])
    assert status == 422 and "albedo" in body["details"]


def test_results_are_persisted_and_private(user):
    status, _, hist = http("GET", f"{FRONTEND}/api/predictions", token=user["token"])
    assert status == 200 and len(hist["data"]) >= 3
    pid = hist["data"][0]["id"]
    status, _, one = http("GET", f"{FRONTEND}/api/predictions/{pid}", token=user["token"])
    assert status == 200 and one["data"]["id"] == pid
    _, _, other = http("POST", f"{FRONTEND}/api/auth/register",
                       {"name": "Other", "email": f"o-{uuid.uuid4().hex[:8]}@example.com", "password": "other-pass-123"})
    status, _, _ = http("GET", f"{FRONTEND}/api/predictions/{pid}", token=other["token"])
    assert status == 404
