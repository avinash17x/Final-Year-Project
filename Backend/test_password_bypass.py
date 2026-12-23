
from getpass import getpass

import httpx

from app.services.supabase_service import sign_in_with_password


def main():
    email = input("Enter test account email: ").strip()
    password = getpass("Enter account password: ")

    response = sign_in_with_password(
        email=email,
        password=password,
    )

    if response.session is None:
        raise RuntimeError("Supabase login failed.")

    print("[PASS] Direct Supabase password login successful")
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

    if result.status_code == 401:
        print("[PASS] Password-only session rejected")
    else:
        raise AssertionError(
            "Unexpected backend response. Investigate."
        )


if __name__ == "__main__":
    main()
