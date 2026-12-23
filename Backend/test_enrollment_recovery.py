
from dataclasses import replace
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi import HTTPException

from app.services.supabase_identity_service import (
    SupabaseIdentity,
)

from app.services.supabase_enrollment_service import (
    activate_enrollment_password,
)

MODULE = "app.services.supabase_enrollment_service"

USER_ID = uuid4()
REGISTRATION_ID = uuid4()

EMAIL = "recovery-test@example.com"
PASSWORD = "Recovery123"
FULL_NAME = "Recovery Test User"


def create_identity(**overrides):
    values = {
        "user_id": USER_ID,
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
    initial_identity,
    post_otp_identity=None,
    otp_valid=True,
    existing_profile=None,
    expected_status=None,
    expected_otp_calls=0,
):

    db = Mock()
    db.scalar.return_value = existing_profile

    admin = Mock()
    admin.auth.admin.update_user_by_id.return_value.user.id = USER_ID

    otp_response = Mock()
    supabase = Mock()

    with (
        patch(f"{MODULE}.acquire_email_lock"),
        patch(
            f"{MODULE}.get_identity_by_email",
            return_value=initial_identity,
        ),
        patch(
            f"{MODULE}.get_identity_by_id",
            return_value=post_otp_identity,
        ),
        patch(
            f"{MODULE}.verify_enrollment_otp",
        ) as verify_otp,
        patch(
            f"{MODULE}.get_supabase_admin",
            return_value=admin,
        ),
    ):

        if otp_valid:
            verify_otp.return_value = (
                supabase,
                otp_response,
            )
        else:
            verify_otp.side_effect = HTTPException(
                status_code=401,
                detail="Invalid OTP.",
            )

        try:
            activate_enrollment_password(
                db=db,
                email=EMAIL,
                code="123456",
                password=PASSWORD,
                expected_user_id=USER_ID,
                registration_id=REGISTRATION_ID,
                full_name=FULL_NAME,
            )

        except HTTPException as exc:
            assert exc.status_code == expected_status, (
                f"{name}: unexpected status {exc.status_code}"
            )

            assert verify_otp.call_count == expected_otp_calls

            admin.auth.admin.update_user_by_id.assert_not_called()

            print(f"[PASS] {name}")
            return

        raise AssertionError(
            f"[FAIL] {name}: request should have been rejected"
        )


def test_successful_recovery():

    db = Mock()
    db.scalar.return_value = None

    pending = create_identity(
        email_verified=True,
        is_nutrigoa_enrollment=True,
    )

    completed = replace(
        pending,
        has_password=True,
        is_nutrigoa_enrollment=False,
    )

    admin = Mock()
    admin.auth.admin.update_user_by_id.return_value.user.id = USER_ID

    supabase = Mock()
    otp_response = Mock()

    with (
        patch(f"{MODULE}.acquire_email_lock"),
        patch(
            f"{MODULE}.get_identity_by_email",
            return_value=pending,
        ),
        patch(
            f"{MODULE}.get_identity_by_id",
            side_effect=[pending, completed],
        ),
        patch(
            f"{MODULE}.verify_enrollment_otp",
            return_value=(supabase, otp_response),
        ) as verify_otp,
        patch(
            f"{MODULE}.get_supabase_admin",
            return_value=admin,
        ),
    ):

        result_supabase, result_response = (
            activate_enrollment_password(
                db=db,
                email=EMAIL,
                code="123456",
                password=PASSWORD,
                expected_user_id=USER_ID,
                registration_id=REGISTRATION_ID,
                full_name=FULL_NAME,
            )
        )

        verify_otp.assert_called_once_with(
            email=EMAIL,
            code="123456",
            expected_user_id=USER_ID,
        )

        admin.auth.admin.update_user_by_id.assert_called_once_with(
            str(USER_ID),
            {
                "password": PASSWORD,
                "app_metadata": {
                    "nutrigoa_enrollment": False,
                    "nutrigoa_registration_id": str(REGISTRATION_ID),
                    "nutrigoa_full_name": FULL_NAME,
                },
            },
        )

        assert result_supabase is supabase
        assert result_response is otp_response

    print("[PASS] Interrupted enrollment successfully recovered")


def main():

    pending = create_identity()

    run_case(
        name="Verified pending enrollment requires fresh OTP",
        initial_identity=pending,
        otp_valid=False,
        expected_status=401,
        expected_otp_calls=1,
    )

    run_case(
        name="Completed enrollment cannot be recovered",
        initial_identity=replace(
            pending,
            is_nutrigoa_enrollment=False,
        ),
        expected_status=409,
    )

    run_case(
        name="Existing profile prevents password activation",
        initial_identity=pending,
        existing_profile=str(uuid4()),
        expected_status=409,
    )

    run_case(
        name="Mismatched Supabase identity rejected",
        initial_identity=replace(
            pending,
            user_id=uuid4(),
        ),
        expected_status=409,
    )

    run_case(
        name="Social identity rejected after OTP verification",
        initial_identity=pending,
        post_otp_identity=replace(
            pending,
            has_social_identity=True,
        ),
        expected_status=409,
        expected_otp_calls=1,
    )

    run_case(
        name="Completed enrollment detected after OTP",
        initial_identity=pending,
        post_otp_identity=replace(
            pending,
            is_nutrigoa_enrollment=False,
        ),
        expected_status=409,
        expected_otp_calls=1,
    )

    run_case(
        name="Changed email detected after OTP",
        initial_identity=pending,
        post_otp_identity=replace(
            pending,
            email="different@example.com",
        ),
        expected_status=409,
        expected_otp_calls=1,
    )

    test_successful_recovery()

    print("\nAll 8 enrollment recovery tests passed!")


if __name__ == "__main__":
    main()
