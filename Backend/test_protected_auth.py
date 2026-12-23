from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.services.auth_service import get_current_user

TARGET = "app.services.auth_service"


def expect_error(function, status_code):
    try:
        function()
    except HTTPException as exc:
        assert exc.status_code == status_code
        return

    raise AssertionError("Expected authentication error.")


def main():

    db = Mock()

    user_id = str(uuid4())
    supabase_user_id = uuid4()
    session_id = uuid4()

    email = "test@example.com"

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="test-access-token",
    )

    verified = SimpleNamespace(
        session_id=session_id,
        supabase_user_id=supabase_user_id,
        email=email,
    )

    user = SimpleNamespace(
        user_id=user_id,
        email=email,
        is_active=True,
        email_verified=True,
    )

    # TEST 1: Missing access token

    expect_error(
        lambda: get_current_user(None, db),
        401,
    )

    print("[PASS] Missing access token rejected")

    with patch(f"{TARGET}.verify_supabase_access_token") as verify_token, patch(
        f"{TARGET}.get_user_by_supabase_id"
    ) as get_user, patch(f"{TARGET}.get_authorized_session") as authorize_session:

        # TEST 2: Invalid access token

        verify_token.side_effect = HTTPException(
            status_code=401,
            detail="Invalid token",
        )

        expect_error(
            lambda: get_current_user(credentials, db),
            401,
        )

        print("[PASS] Invalid access token rejected")

        verify_token.side_effect = None
        verify_token.return_value = verified

        # TEST 3: Missing user profile

        get_user.return_value = None

        expect_error(
            lambda: get_current_user(credentials, db),
            401,
        )

        print("[PASS] Missing user profile rejected")

        get_user.return_value = user

        # TEST 4: Inactive account

        user.is_active = False

        expect_error(
            lambda: get_current_user(credentials, db),
            403,
        )

        user.is_active = True

        print("[PASS] Inactive account rejected")

        # TEST 5: Unverified email

        user.email_verified = False

        expect_error(
            lambda: get_current_user(credentials, db),
            403,
        )

        user.email_verified = True

        print("[PASS] Unverified email rejected")

        # TEST 6: Email mismatch

        user.email = "different@example.com"

        expect_error(
            lambda: get_current_user(credentials, db),
            403,
        )

        user.email = email

        print("[PASS] Account email mismatch rejected")

        # TEST 7: Password-only session

        authorize_session.side_effect = HTTPException(
            status_code=401,
            detail="Session not authorized",
        )

        expect_error(
            lambda: get_current_user(credentials, db),
            401,
        )

        print("[PASS] Valid token without authorized session rejected")

        # TEST 8: Revoked session

        authorize_session.side_effect = HTTPException(
            status_code=401,
            detail="Session revoked",
        )

        expect_error(
            lambda: get_current_user(credentials, db),
            401,
        )

        print("[PASS] Revoked session rejected")

        # TEST 9: Expired session

        authorize_session.side_effect = HTTPException(
            status_code=401,
            detail="Session expired",
        )

        expect_error(
            lambda: get_current_user(credentials, db),
            401,
        )

        print("[PASS] Expired session rejected")

        # TEST 10: Authorized session

        authorize_session.side_effect = None
        authorize_session.return_value = SimpleNamespace(
            session_id=session_id,
            user_id=user_id,
            auth_method="password_otp",
        )

        result = get_current_user(credentials, db)

        assert result is user

        authorize_session.assert_called_with(
            db=db,
            session_id=session_id,
            user_id=user_id,
        )

        print("[PASS] Authorized session granted access")

    print("\nAll 10 protected authentication tests passed!")


if __name__ == "__main__":
    main()
