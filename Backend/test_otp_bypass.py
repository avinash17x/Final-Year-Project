
from getpass import getpass

import httpx

from app.services.supabase_service import (
    send_email_otp,
    verify_email_otp,
)


def main():
    email = input("Enter test account email: ").strip()

    send_email_otp(email)

    print("[PASS] Direct Supabase OTP requested")

    code = getpass("Enter the latest email OTP: ").strip()

    response = verify_email_otp(
        email=email,
        code=code,
    )

    if response.session is None:
        raise RuntimeError("Supabase OTP login failed.")

    print("[PASS] Direct Supabase OTP login successful")
    print("[PASS] Valid Supabase access token obtained")

    result = httpx.get(
        "http://127.0.0.1:8000/api/auth/me",
        headers={
            "Authorization": (
                f"Bearer {response.session.access_token}"
            )
        },
        timeout=75.0,
    )

    print("Backend status:", result.status_code)
    print("Backend response:", result.text)

    if (
        result.status_code == 401
        and result.json().get("detail")
        == "Session is not authorized."
    ):
        print("[PASS] OTP-only session rejected")
    else:
        raise AssertionError(
            "Unexpected backend response. Investigate."
        )


if __name__ == "__main__":
    main()
