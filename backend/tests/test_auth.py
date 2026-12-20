import os

import pytest


def test_login_ok(client, caplog):
    with caplog.at_level("INFO"):
        res = client.post(
            "/api/v1/auth/login",
            json={
                "email": "support@demo",
                "password": os.environ.get("DEMO_SEED_PASSWORD", "demo-password"),
            },
        )
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert "refresh_token" in data
    login_records = [r for r in caplog.records if getattr(r, "event", None) == "LOGIN_OK"]
    assert login_records
    assert login_records[0].request_id not in ("-", "", None)


def test_login_failed(client, caplog):
    with caplog.at_level("WARNING"):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "support@demo", "password": "wrong-password"},
        )
    assert res.status_code == 401
    err = res.json()["error"]
    assert err["code"] == "LOGIN_FAILED"
    assert "request_id" in err
    assert any(getattr(r, "event", None) == "LOGIN_FAILED" for r in caplog.records)


def test_refresh_token(client):
    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "support@demo",
            "password": os.environ.get("DEMO_SEED_PASSWORD", "demo-password"),
        },
    ).json()
    res = client.post("/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]})
    assert res.status_code == 200
    assert res.json()["access_token"]


def test_refresh_rejected(client):
    res = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-token"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "TOKEN_REFRESH_REJECTED"


def test_me_requires_auth(client):
    assert client.get("/api/v1/me").status_code == 401


def test_me_ok(client, support_token):
    res = client.get("/api/v1/me", headers={"Authorization": f"Bearer {support_token}"})
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == "support@demo"
    assert "medical_support" in body["roles"]


def test_alerts_rbac(client, support_token, rider_token):
    ok = client.get(
        "/api/v1/alerts",
        headers={"Authorization": f"Bearer {support_token}"},
    )
    assert ok.status_code == 200

    forbidden = client.get(
        "/api/v1/alerts",
        headers={"Authorization": f"Bearer {rider_token}"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize("path", ["/api/v1/me", "/api/v1/alerts"])
def test_request_id_header(client, support_token, path):
    res = client.get(path, headers={"Authorization": f"Bearer {support_token}"})
    assert res.headers.get("X-Request-ID")