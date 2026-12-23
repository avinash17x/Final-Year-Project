from datetime import datetime, timedelta, timezone
from app.config import Settings, get_settings
from app.models.user import EmailOTP
from app.services import otp_service


def test_otp_request_and_verify_login_flow(app_client, monkeypatch):
    app, client = app_client
    captured = {}

    def fake_send(recipient_email, code, purpose, settings):
        captured["email"] = recipient_email
        captured["code"] = code
        captured["purpose"] = purpose
        return "smtp"

    monkeypatch.setattr(otp_service, "send_otp_email", fake_send)
    app.dependency_overrides[get_settings] = lambda: Settings(
        otp_resend_cooldown_seconds=30,
        otp_expire_minutes=10,
        otp_max_attempts=5,
    )

    req_res = client.post(
        "/api/auth/otp/request",
        json={"email": "Asha.OTP@Example.com", "purpose": "login"},
    )
    assert req_res.status_code == 200
    body = req_res.json()
    assert body["sent"] is True
    assert body["email"] == "asha.otp@example.com"
    assert body["delivery_mode"] == "smtp"
    assert len(captured["code"]) == 6
    assert captured["code"].isdigit()

    # Cooldown prevents immediate resend
    rate_res = client.post(
        "/api/auth/otp/request",
        json={"email": "asha.otp@example.com", "purpose": "login"},
    )
    assert rate_res.status_code == 429

    # Wrong code decrements remaining attempts
    bad_res = client.post(
        "/api/auth/otp/verify",
        json={
            "email": "asha.otp@example.com",
            "code": "000000" if captured["code"] != "000000" else "999999",
            "purpose": "login",
        },
    )
    assert bad_res.status_code == 400
    assert "attempt" in bad_res.json()["detail"].lower()

    # Correct code verifies, creates user with email_verified=True, and issues JWT
    ok_res = client.post(
        "/api/auth/otp/verify",
        json={
            "email": "asha.otp@example.com",
            "code": captured["code"],
            "purpose": "login",
            "full_name": "Asha Naik",
            "oauth_provider": "google",
        },
    )
    assert ok_res.status_code == 200
    auth_body = ok_res.json()
    assert auth_body["access_token"]
    assert auth_body["user"]["email_verified"] is True
    assert auth_body["user"]["email_verified_at"] is not None
    assert auth_body["user"]["oauth_provider"] == "google"
    assert auth_body["user"]["full_name"] == "Asha Naik"

    # Re-using the consumed OTP fails
    reuse_res = client.post(
        "/api/auth/otp/verify",
        json={
            "email": "asha.otp@example.com",
            "code": captured["code"],
            "purpose": "login",
        },
    )
    assert reuse_res.status_code == 400

    # Issued token works on /api/auth/me
    me_res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {auth_body['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email_verified"] is True


def test_otp_oauth_verify_and_expiry_and_lockout(app_client, db_session, monkeypatch):
    app, client = app_client
    captured = {}

    def fake_send(recipient_email, code, purpose, settings):
        captured["code"] = code
        return "console"

    monkeypatch.setattr(otp_service, "send_otp_email", fake_send)
    app.dependency_overrides[get_settings] = lambda: Settings(
        otp_resend_cooldown_seconds=0,
        otp_max_attempts=2,
    )

    res = client.post(
        "/api/auth/otp/request",
        json={"email": "github.user@example.com", "purpose": "oauth_verify"},
    )
    assert res.status_code == 200
    assert res.json()["delivery_mode"] == "console"

    # Lockout after max attempts
    wrong = "111111" if captured["code"] != "111111" else "222222"
    assert client.post(
        "/api/auth/otp/verify",
        json={"email": "github.user@example.com", "code": wrong, "purpose": "oauth_verify"},
    ).status_code == 400
    lock_res = client.post(
        "/api/auth/otp/verify",
        json={"email": "github.user@example.com", "code": wrong, "purpose": "oauth_verify"},
    )
    assert lock_res.status_code == 400
    assert "too many" in lock_res.json()["detail"].lower()

    # Request a fresh OTP and force expiration
    client.post(
        "/api/auth/otp/request",
        json={"email": "github.user@example.com", "purpose": "oauth_verify"},
    )
    row = db_session.query(EmailOTP).filter_by(email="github.user@example.com", consumed_at=None).first()
    row.expires_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
    db_session.commit()

    exp_res = client.post(
        "/api/auth/otp/verify",
        json={
            "email": "github.user@example.com",
            "code": captured["code"],
            "purpose": "oauth_verify",
        },
    )
    assert exp_res.status_code == 400
    assert "expired" in exp_res.json()["detail"].lower()
