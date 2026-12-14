import time
from cryptography.hazmat.primitives.asymmetric import rsa
import jwt

from app.config import Settings, get_settings
from app.services.clerk_service import derive_clerk_issuer_from_publishable_key


def _generate_rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def test_derive_clerk_issuer_from_publishable_key():
    # Base64 of "nutrigoa-dev.clerk.accounts.dev$"
    pk = "pk_test_bnV0cmlnb2EtZGV2LmNsZXJrLmFjY291bnRzLmRldiQ"
    assert (
        derive_clerk_issuer_from_publishable_key(pk)
        == "https://nutrigoa-dev.clerk.accounts.dev"
    )
    assert derive_clerk_issuer_from_publishable_key("invalid") is None


def test_clerk_sync_and_me_with_rs256_token(app_client, monkeypatch):
    app, client = app_client
    private_key, public_key = _generate_rsa_keypair()
    issuer = "https://nutrigoa-dev.clerk.accounts.dev"

    app.dependency_overrides[get_settings] = lambda: Settings(
        clerk_issuer=issuer,
        clerk_jwks_url=f"{issuer}/.well-known/jwks.json",
    )

    class FakeSigningKey:
        def __init__(self, key):
            self.key = key

    class FakeJWKClient:
        def get_signing_key_from_jwt(self, token):
            return FakeSigningKey(public_key)

    monkeypatch.setattr(
        "app.services.clerk_service._get_jwk_client",
        lambda jwks_url: FakeJWKClient(),
    )

    now = int(time.time())
    clerk_token = jwt.encode(
        {
            "sub": "user_clerk_google_001",
            "iss": issuer,
            "iat": now,
            "exp": now + 3600,
            "email": "asha.google@example.com",
            "name": "Asha Naik",
            "picture": "https://example.org/avatar.png",
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "test-kid-1"},
    )

    sync_res = client.post(
        "/api/auth/clerk/sync",
        headers={"Authorization": f"Bearer {clerk_token}"},
        json={
            "full_name": "Asha Naik",
            "email": "asha.google@example.com",
            "oauth_provider": "google",
            "username": "ashanaik",
        },
    )
    assert sync_res.status_code == 200
    synced = sync_res.json()
    assert synced["clerk_user_id"] == "user_clerk_google_001"
    assert synced["auth_provider"] == "clerk"
    assert synced["oauth_provider"] == "google"
    assert synced["username"] == "ashanaik"
    assert synced["email"] == "asha.google@example.com"
    assert synced["avatar_url"] == "https://example.org/avatar.png"
    assert synced["last_login_at"] is not None

    # /api/auth/me also resolves the RS256 Clerk token cleanly
    me_res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {clerk_token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["user_id"] == synced["user_id"]

    # OAuth-only Clerk user cannot be signed into via local password endpoint
    pw_res = client.post(
        "/api/auth/signin",
        json={"email": "asha.google@example.com", "password": "anything"},
    )
    assert pw_res.status_code == 401


def test_clerk_token_without_backend_config_returns_503(app_client):
    app, client = app_client
    private_key, _ = _generate_rsa_keypair()
    app.dependency_overrides[get_settings] = lambda: Settings(
        clerk_issuer="",
        clerk_publishable_key="",
        clerk_jwks_url="",
    )

    now = int(time.time())
    clerk_token = jwt.encode(
        {"sub": "user_123", "iat": now, "exp": now + 600},
        private_key,
        algorithm="RS256",
    )
    res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {clerk_token}"},
    )
    assert res.status_code == 503
