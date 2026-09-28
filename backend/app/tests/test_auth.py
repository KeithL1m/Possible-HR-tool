from app.tests.conftest import BOOTSTRAP_PAYLOAD, bootstrap_org


async def test_bootstrap_creates_org_and_admin(client):
    tokens = await bootstrap_org(client)
    assert "access_token" in tokens
    assert "refresh_token" in tokens


async def test_bootstrap_rejects_wrong_setup_token(client):
    bad_payload = {**BOOTSTRAP_PAYLOAD, "setup_token": "wrong"}
    resp = await client.post("/api/v1/auth/bootstrap", json=bad_payload)
    assert resp.status_code == 403


async def test_bootstrap_rejects_duplicate_slug(client):
    await bootstrap_org(client)
    resp = await client.post("/api/v1/auth/bootstrap", json=BOOTSTRAP_PAYLOAD)
    assert resp.status_code == 409


async def test_login_succeeds_with_correct_credentials(client):
    await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "org_slug": "acme",
            "email": "admin@acme-corp.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert resp.status_code == 200
    assert "access_token" in resp.json()


async def test_login_rejects_wrong_password(client):
    await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/login",
        json={"org_slug": "acme", "email": "admin@acme-corp.com", "password": "wrong"},
    )
    assert resp.status_code == 401


async def test_refresh_issues_new_access_token(client):
    tokens = await bootstrap_org(client)
    resp = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert resp.status_code == 200
    assert "access_token" in resp.json()


async def test_refresh_rejects_access_token_used_as_refresh_token(client):
    tokens = await bootstrap_org(client)
    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert resp.status_code == 401
