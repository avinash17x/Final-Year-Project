from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User


def _utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def resolve_profile_name(
    supabase_user,
    full_name: str | None = None,
) -> str:

    # First priority: validated registration name.
    if isinstance(full_name, str):
        name = full_name.strip()

        if 2 <= len(name) <= 100:
            return name

    # Second priority: server-controlled enrollment metadata.
    metadata = getattr(supabase_user, "app_metadata", None)

    if isinstance(metadata, dict):

        enrollment_pending = metadata.get(
            "nutrigoa_enrollment"
        )

        registration_id = metadata.get(
            "nutrigoa_registration_id"
        )

        stored_name = metadata.get(
            "nutrigoa_full_name"
        )

        if (
            enrollment_pending is False
            and isinstance(registration_id, str)
            and isinstance(stored_name, str)
        ):

            try:
                UUID(registration_id)

            except ValueError:
                pass

            else:
                stored_name = stored_name.strip()

                if 2 <= len(stored_name) <= 100:
                    return stored_name

    # Final fallback: email username.
    email = (supabase_user.email or "").strip().lower()

    return email.split("@")[0][:100] or "User"


def get_user_by_supabase_id(
    db: Session,
    supabase_user_id: str,
):
    return db.scalar(select(User).where(User.supabase_user_id == supabase_user_id))


def sync_supabase_user(
    db: Session,
    supabase_user,
    full_name: str | None = None,
    commit: bool = True,
) -> User:

    supabase_id = str(supabase_user.id)

    email = (supabase_user.email or "").strip().lower()

    if not email or not supabase_user.email_confirmed_at:
        raise HTTPException(
            status_code=401,
            detail="Verified email is required.",
        )

    now = _utc_now()

    # Check whether the Supabase user already exists
    user = get_user_by_supabase_id(db, supabase_id)

    if user:
        if not user.is_active:
            raise HTTPException(
                status_code=403,
                detail="User account is inactive.",
            )

        user.last_login_at = now

        db.flush()

        if commit:
            db.commit()

        db.refresh(user)

        return user

    # Prevent duplicate or unsafe legacy account linking
    existing_user = db.scalar(select(User).where(User.email == email))

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="An existing account requires migration.",
        )

    # Generate a default name when none is provided
    # Resolve the profile name using trusted enrollment data.
    name = resolve_profile_name(
        supabase_user=supabase_user,
        full_name=full_name,
    )

    # Create a new NutriGoa user profile
    user = User(
        user_id=str(uuid4()),
        supabase_user_id=supabase_id,
        auth_provider="supabase",
        full_name=name[:100],
        email=email,
        password_hash=None,
        email_verified=True,
        email_verified_at=now,
        is_active=True,
        last_login_at=now,
        created_at=now,
    )

    try:
        db.add(user)
        db.flush()

        if commit:
            db.commit()

        db.refresh(user)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="User account already exists.",
        )

    return user
