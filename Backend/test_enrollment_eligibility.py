
from unittest.mock import Mock
from uuid import uuid4

from fastapi import HTTPException

from app.services.supabase_identity_service import (
    SupabaseIdentity,
)

from app.services.supabase_enrollment_service import (
    validate_pending_enrollment_identity,
)


def create_identity(**overrides):
    values = {
        "user_id": uuid4(),
        "email": "enrollment-test@example.com",
        "email_verified": False,
        "has_password": False,
        "has_social_identity": False,
        "is_nutrigoa_enrollment": True,
    }

    values.update(overrides)

    return SupabaseIdentity(**values)


def expect_allowed(name, identity):
    db = Mock()
    db.scalar.return_value = None

    validate_pending_enrollment_identity(db, identity)

    print(f"[PASS] {name}")


def expect_rejected(name, identity, existing_user=None):
    db = Mock()
    db.scalar.return_value = existing_user

    try:
        validate_pending_enrollment_identity(db, identity)

    except HTTPException as exc:
        assert exc.status_code == 409
        print(f"[PASS] {name}")
        return

    raise AssertionError(f"[FAIL] {name}")


def main():

    expect_allowed(
        "Unverified pending enrollment accepted",
        create_identity(),
    )

    expect_allowed(
        "Verified pending enrollment accepted",
        create_identity(email_verified=True),
    )

    expect_allowed(
        "Pending enrollment with generated password hash accepted",
        create_identity(has_password=True),
    )

    expect_rejected(
        "Completed enrollment rejected",
        create_identity(
            email_verified=True,
            has_password=True,
            is_nutrigoa_enrollment=False,
        ),
    )

    expect_rejected(
        "Social identity rejected",
        create_identity(has_social_identity=True),
    )

    expect_rejected(
        "Existing local profile rejected",
        create_identity(),
        existing_user=str(uuid4()),
    )

    expect_rejected(
        "Verified pending identity with existing profile rejected",
        create_identity(email_verified=True),
        existing_user=str(uuid4()),
    )

    expect_rejected(
        "Legacy unverified identity rejected",
        create_identity(is_nutrigoa_enrollment=False),
    )

    print("\nAll 8 enrollment eligibility tests passed!")


if __name__ == "__main__":
    main()
