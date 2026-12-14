def test_signup_and_me_flow(app_client):
    _, client = app_client
    res = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Asha Naik",
            "email": "Asha@Example.com",
            "password": "StrongPassword123",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "asha@example.com"
    assert body["user"]["full_name"] == "Asha Naik"
    assert "password_hash" not in body["user"]

    me_res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "asha@example.com"


def test_signup_duplicate_and_validation(app_client):
    _, client = app_client
    payload = {
        "full_name": "Prajay Sawant",
        "email": "prajay@example.com",
        "password": "ValidPassword1",
    }
    first = client.post("/api/auth/signup", json=payload)
    assert first.status_code == 201

    duplicate = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Prajay Two",
            "email": "PRAJAY@example.com",
            "password": "ValidPassword2",
        },
    )
    assert duplicate.status_code == 409

    short_pw = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Short Pw",
            "email": "short@example.com",
            "password": "123",
        },
    )
    assert short_pw.status_code == 422

    bad_email = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Bad Email",
            "email": "not-an-email",
            "password": "ValidPassword1",
        },
    )
    assert bad_email.status_code == 422


def test_signin_success_and_failures(app_client):
    _, client = app_client
    client.post(
        "/api/auth/signup",
        json={
            "full_name": "Asha Naik",
            "email": "asha@example.com",
            "password": "MySecretPassword",
        },
    )

    ok_res = client.post(
        "/api/auth/signin",
        json={"email": "asha@example.com", "password": "MySecretPassword"},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["user"]["full_name"] == "Asha Naik"

    wrong_pw = client.post(
        "/api/auth/signin",
        json={"email": "asha@example.com", "password": "WrongPassword"},
    )
    assert wrong_pw.status_code == 401

    unknown_user = client.post(
        "/api/auth/signin",
        json={"email": "nobody@example.com", "password": "MySecretPassword"},
    )
    assert unknown_user.status_code == 401


def test_me_requires_valid_bearer_token(app_client):
    _, client = app_client

    missing = client.get("/api/auth/me")
    assert missing.status_code == 401

    invalid = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer not.a.valid.jwt"},
    )
    assert invalid.status_code == 401
