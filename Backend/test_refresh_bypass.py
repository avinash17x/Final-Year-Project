
from getpass import getpass

import httpx

from app.services.supabase_service import (
    sign_in_with_password,
    send_email_otp,
    verify_email_otp,
)


BASE_URL = "http://127.0.0.1:8000"


def test_refresh_rejection(refresh_token, test_name):

    response = httpx.post(
        f"{BASE_URL}/api/auth/refresh",
        json={
            "refresh_token": refresh_token,
        },
        timeout=90.0,
    )

    assert response.status_code == 401, (
        f"{test_name}: Expected 401, "
        f"received {response.status_code}"
    )

    data = response.json()

    assert "access_token" not in data
    assert "refresh_token" not in data

    print(f"[PASS] {test_name} rejected")


def main():

    email = input("Registered email: ").strip().lower()
    password = getpass("Password: ")

    # Test 1: Password-only Supabase session.

    print("\nTesting password-only refresh...")

    password_response = sign_in_with_password(
        email=email,
        password=password,
    )

    assert password_response.session is not None

    test_refresh_rejection(
        password_response.session.refresh_token,
        "Password-only session refresh",
    )

    # Test 2: OTP-only Supabase session.

    print("\nTesting OTP-only refresh...")

    send_email_otp(email)

    code = getpass("Enter received OTP: ").strip()

    otp_response = verify_email_otp(
        email=email,
        code=code,
    )

    assert otp_response.session is not None

    test_refresh_rejection(
        otp_response.session.refresh_token,
        "OTP-only session refresh",
    )

    print("\nAll 2 refresh bypass tests passed!")


if __name__ == "__main__":
    main()
