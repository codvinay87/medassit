"""R-127: API CORS allows only configured dev origin."""


def test_cors_preflight_allowed_origin(client):
    res = client.options(
        "/healthz",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_cors_preflight_rejects_other_origin(client):
    res = client.options(
        "/healthz",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    # Starlette omits Allow-Origin when origin is not listed.
    assert res.headers.get("access-control-allow-origin") != "http://evil.example"
    assert "http://evil.example" not in (res.headers.get("access-control-allow-origin") or "")