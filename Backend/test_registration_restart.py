
from datetime import datetime, timezone
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi import HTTPException

from app.schemas.auth import SignUpRequest

from app.services.auth_flow_service import register_user

from app.services.supabase_identity_service import (
    SupabaseIdentity,
)


MODULE = "app.services.auth_flow_service"

EMAIL = "restart-test@example.com"


def create_identity(**overrides):

    values = {
        "user_id": uuid4(),
        "email": EMAIL,
        "email_verified": True,
        "has_password": True,
        "has_social_identity": False,
        "is_nutrigoa_enrollment": True,
    }

    values.update(overrides)

    return SupabaseIdentity(**values)


def run_case(
    name,
    identity,
    should_succeed,
    existing_profile=None,
):

    db = Mock()
    db.scalar.return_value = existing_profile

    payload = SignUpRequest(
        full_name="Recovery Test",
        email=EMAIL,
        password="Recovery123",
    )

    registration = Mock()
    registration.registration_id = uuid4()
    registration.created_at = datetime.now(timezone.utc)

    new_token = "r" * 43

    with (
        patch(f"{MODULE}.acquire_email_lock"),
        patch(
            f"{MODULE}.get_identity_by_email",
            return_value=identity,
        ),
        patch(
            f"{MODULE}.create_pending_registration",
            return_value=(new_token, registration),
        ) as create_registration,
    ):

        try:
            result = register_user(
                db=db,
                payload=payload,
            )

        except HTTPException as exc:

            assert not should_succeed, (
                f"{name}: unexpectedly rejected"
            )

            assert exc.status_code == 409

            create_registration.assert_not_called()
            db.commit.assert_not_called()

            print(f"[PASS] {name}")
            return

        assert should_succeed, (
            f"{name}: unexpectedly accepted"
        )

        assert result.success is True
        assert result.verification_required is True
        assert result.registration_token == new_token
        assert result.email == EMAIL

        assert not hasattr(result, "access_token")

        create_registration.assert_called_once()
        db.commit.assert_called_once()

        print(f"[PASS] {name}")


def main():

    run_case(
        "New account registration accepted",
        identity=None,
        should_succeed=True,
    )

    run_case(
        "Unverified pending registration restart accepted",
        identity=create_identity(email_verified=False),
        should_succeed=True,
    )

    run_case(
        "Verified pending registration restart accepted",
        identity=create_identity(),
        should_succeed=True,
    )

    run_case(
        "Completed account registration restart rejected",
        identity=create_identity(
            is_nutrigoa_enrollment=False,
        ),
        should_succeed=False,
    )

    run_case(
        "Social account registration restart rejected",
        identity=create_identity(
            has_social_identity=True,
        ),
        should_succeed=False,
    )

    run_case(
        "Existing local profile registration restart rejected",
        identity=create_identity(),
        should_succeed=False,
        existing_profile=str(uuid4()),
    )

    run_case(
        "Legacy unverified account restart rejected",
        identity=create_identity(
            email_verified=False,
            is_nutrigoa_enrollment=False,
        ),
        should_succeed=False,
    )

    print("\nAll 7 registration restart tests passed!")


if __name__ == "__main__":
    main()
