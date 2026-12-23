
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from fastapi import HTTPException

from app.services.supabase_user_service import (
    sync_supabase_user,
)


USER_ID = str(uuid4())
REGISTRATION_ID = str(uuid4())
EMAIL = "recovery-test@example.com"
FULL_NAME = "Recovery Test User"


def create_supabase_user(verified=True):
    return SimpleNamespace(
        id=USER_ID,
        email=EMAIL,
        email_confirmed_at=(
            datetime.now(timezone.utc)
            if verified else None
        ),
        app_metadata={
            "nutrigoa_enrollment": False,
            "nutrigoa_registration_id": REGISTRATION_ID,
            "nutrigoa_full_name": FULL_NAME,
        },
        user_metadata={},
    )


def test_profile_restoration():
    db = Mock()
    db.scalar.side_effect = [None, None]

    user = sync_supabase_user(
        db=db,
        supabase_user=create_supabase_user(),
        commit=False,
    )

    assert user.full_name == FULL_NAME
    assert user.email == EMAIL
    assert user.supabase_user_id == USER_ID
    assert user.email_verified is True
    assert user.password_hash is None

    db.add.assert_called_once_with(user)
    db.commit.assert_not_called()

    print("[PASS] Interrupted profile successfully restored")


def test_existing_profile():
    db = Mock()

    existing_user = SimpleNamespace(
        user_id=str(uuid4()),
        supabase_user_id=USER_ID,
        full_name="Existing User Name",
        email=EMAIL,
        is_active=True,
        last_login_at=None,
    )

    db.scalar.return_value = existing_user

    user = sync_supabase_user(
        db=db,
        supabase_user=create_supabase_user(),
        commit=False,
    )

    assert user is existing_user
    assert user.full_name == "Existing User Name"

    db.add.assert_not_called()
    db.commit.assert_not_called()

    print("[PASS] Existing profile preserved")


def expect_error(name, db, supabase_user, status):
    try:
        sync_supabase_user(
            db=db,
            supabase_user=supabase_user,
            commit=False,
        )

    except HTTPException as exc:
        assert exc.status_code == status
        db.add.assert_not_called()
        db.commit.assert_not_called()

        print(f"[PASS] {name}")

    else:
        raise AssertionError(
            f"{name}: Expected HTTP {status}"
        )


def test_duplicate_account():
    db = Mock()

    db.scalar.side_effect = [
        None,
        SimpleNamespace(
            user_id=str(uuid4()),
            email=EMAIL,
        ),
    ]

    expect_error(
        "Duplicate account rejected",
        db,
        create_supabase_user(),
        409,
    )


def test_inactive_account():
    db = Mock()

    db.scalar.return_value = SimpleNamespace(
        is_active=False,
    )

    expect_error(
        "Inactive account rejected",
        db,
        create_supabase_user(),
        403,
    )


def test_unverified_email():
    db = Mock()

    expect_error(
        "Unverified email rejected",
        db,
        create_supabase_user(verified=False),
        401,
    )


if __name__ == "__main__":
    test_profile_restoration()
    test_existing_profile()
    test_duplicate_account()
    test_inactive_account()
    test_unverified_email()

    print("\nAll 5 profile recovery tests passed!")
