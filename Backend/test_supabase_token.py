from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import jwt

from fastapi import HTTPException

from app.config import get_settings

from app.services.supabase_token_service import (
    verify_supabase_access_token,
)


def expect_invalid(token):

    try:
        verify_supabase_access_token(token)

    except HTTPException as exc:
        assert exc.status_code == 401
        return

    raise AssertionError("Invalid token was accepted.")


def main():

    user_id = uuid4()
    session_id = uuid4()

    now = datetime.now(timezone.utc)

    settings = get_settings()

    claims = {
        "sub": str(user_id),
        "session_id": str(session_id),
        "iss": (
            settings.supabase_url.rstrip("/")
            + "/auth/v1"
        ),
        "aud": "authenticated",
        "role": "authenticated",
        "exp": int(
            (now + timedelta(hours=1)).timestamp()
        ),
    }

    def make_token(**changes):

        return jwt.encode(
            {**claims, **changes},
            "test-secret-not-for-production-123456",
            algorithm="HS256",
        )

    mock_user = SimpleNamespace(
        id=str(user_id),
        email="test@example.com",
        email_confirmed_at=now,
    )

    mock_response = SimpleNamespace(
        user=mock_user,
    )

    target = (
        "app.services.supabase_token_service"
        ".get_supabase_user"
    )

    with patch(target, return_value=mock_response):

        verified = verify_supabase_access_token(
            make_token()
        )

        assert verified.session_id == session_id
        print("[PASS] Session ID extracted")

        assert verified.supabase_user_id == user_id
        print("[PASS] User identity extracted")

        assert verified.email == "test@example.com"
        print("[PASS] Verified email extracted")

        expect_invalid(
            make_token(sub=str(uuid4()))
        )
        print("[PASS] Identity mismatch rejected")

        expect_invalid(
            make_token(iss="https://invalid.example.com")
        )
        print("[PASS] Invalid issuer rejected")

        expect_invalid(
            make_token(aud="anon")
        )
        print("[PASS] Invalid audience rejected")

        expect_invalid(
            make_token(role="anon")
        )
        print("[PASS] Invalid role rejected")

        expect_invalid(
            make_token(
                exp=int(
                    (now - timedelta(hours=1)).timestamp()
                )
            )
        )
        print("[PASS] Expired token rejected")

        expect_invalid(
            make_token(session_id="invalid")
        )
        print("[PASS] Invalid session ID rejected")

        mock_user.email_confirmed_at = None

        expect_invalid(make_token())
        print("[PASS] Unverified email rejected")

    with patch(
        target,
        side_effect=RuntimeError("Invalid token"),
    ):

        expect_invalid(make_token())
        print("[PASS] Supabase validation failure rejected")

    print("\nAll 11 token verification tests passed!")


if __name__ == "__main__":
    main()