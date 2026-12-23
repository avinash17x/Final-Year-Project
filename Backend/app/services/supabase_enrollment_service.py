from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.services.supabase_service import (
    get_supabase,
    get_supabase_admin,
    send_email_otp,
)

from app.services.supabase_identity_service import (
    SupabaseIdentity,
    get_identity_by_email,
    get_identity_by_id,
)

from app.services.auth_lock_service import (
    acquire_email_lock,
)

from sqlalchemy import func, or_, select

from app.models.user import User

def validate_enrollment_password(password: str) -> None:

    if not 8 <= len(password) <= 128:
        raise HTTPException(
            status_code=422,
            detail="Password must contain 8 to 128 characters.",
        )

    if not any(c.isalpha() for c in password):
        raise HTTPException(
            status_code=422,
            detail="Password must contain a letter.",
        )

    if not any(c.isdigit() for c in password):
        raise HTTPException(
            status_code=422,
            detail="Password must contain a number.",
        )


def validate_pending_enrollment_identity(
    db: Session,
    identity: SupabaseIdentity,
) -> None:

    # Only NutriGoa-managed pending enrollments
    # are eligible for password activation.
    if (
        not identity.is_nutrigoa_enrollment
        or identity.has_social_identity
    ):
        raise HTTPException(
            status_code=409,
            detail="Account is not eligible for enrollment.",
        )

    # Protect existing NutriGoa user profiles.
    existing_user_id = db.scalar(
        select(User.user_id)
        .where(
            or_(
                User.supabase_user_id == str(identity.user_id),
                func.lower(User.email) == identity.email.strip().lower(),
            )
        )
        .limit(1)
    )

    if existing_user_id is not None:
        raise HTTPException(
            status_code=409,
            detail="An existing account requires sign-in or recovery.",
        )


def ensure_enrollment_identity(
    db: Session,
    email: str,
) -> SupabaseIdentity:

    email = email.strip().lower()

    acquire_email_lock(db, email)

    identity = get_identity_by_email(db, email)

    if identity is None:

        admin = get_supabase_admin()

        response = admin.auth.admin.create_user(
            {
                "email": email,
                "email_confirm": False,
                "app_metadata": {"nutrigoa_enrollment": True},
            }
        )

        if response.user is None:
            raise HTTPException(
                status_code=503,
                detail="Unable to initialize registration.",
            )

        identity = get_identity_by_id(
            db,
            response.user.id,
        )

        if identity is None:
            raise HTTPException(
                status_code=503,
                detail="Unable to initialize registration.",
            )

    validate_pending_enrollment_identity(
        db=db,
        identity=identity,
    )

    return identity


def request_enrollment_otp(
    db: Session,
    email: str,
) -> SupabaseIdentity:

    identity = ensure_enrollment_identity(
        db,
        email,
    )

    send_email_otp(identity.email)

    return identity


def verify_enrollment_otp(
    email: str,
    code: str,
    expected_user_id: str | UUID,
):

    email = email.strip().lower()

    supabase = get_supabase()

    response = supabase.auth.verify_otp(
        {
            "email": email,
            "token": code,
            "type": "email",
        }
    )

    if response.user is None or response.session is None:
        raise HTTPException(
            status_code=401,
            detail="Email verification failed.",
        )

    user = response.user

    if str(user.id) != str(expected_user_id):
        raise HTTPException(
            status_code=401,
            detail="Identity verification failed.",
        )

    if (user.email or "").strip().lower() != email:
        raise HTTPException(
            status_code=401,
            detail="Email verification failed.",
        )

    if not user.email_confirmed_at:
        raise HTTPException(
            status_code=401,
            detail="Email ownership not verified.",
        )

    return supabase, response


def activate_enrollment_password(
    db: Session,
    email: str,
    code: str,
    password: str,
    expected_user_id: str | UUID,
    registration_id: UUID,
    full_name: str,
):

    email = email.strip().lower()

    validate_enrollment_password(password)
    
    full_name = full_name.strip()

    if not 2 <= len(full_name) <= 100:
        raise HTTPException(
            status_code=422,
            detail="Invalid registration name.",
        )

    if not isinstance(registration_id, UUID):
        raise HTTPException(
            status_code=422,
            detail="Invalid registration reference.",
        )

    acquire_email_lock(db, email)

    identity = get_identity_by_email(db, email)

    # Validate pending enrollment identity
    # Validate pending enrollment identity
    if (
        identity is None
        or str(identity.user_id) != str(expected_user_id)
    ):
        raise HTTPException(
            status_code=409,
            detail="Account is not eligible for enrollment.",
        )

    validate_pending_enrollment_identity(
        db=db,
        identity=identity,
    )

    # Verify email ownership using Supabase OTP
    supabase, response = verify_enrollment_otp(
        email=email,
        code=code,
        expected_user_id=expected_user_id,
    )

    # Recheck identity after OTP verification
    identity = get_identity_by_id(
        db,
        expected_user_id,
    )

    if (
        identity is None
        or str(identity.user_id) != str(expected_user_id)
        or identity.email.strip().lower() != email
        or not identity.email_verified
    ):
        raise HTTPException(
            status_code=409,
            detail="Account enrollment state has changed.",
        )

    validate_pending_enrollment_identity(
        db=db,
        identity=identity,
    )


    # Activate the password and complete enrollment
    admin = get_supabase_admin()

    updated = admin.auth.admin.update_user_by_id(
    str(expected_user_id),
    {
        "password": password,
        "app_metadata": {
            "nutrigoa_enrollment": False,
            "nutrigoa_registration_id": str(registration_id),
            "nutrigoa_full_name": full_name,
        },
    },
)


    if updated.user is None or str(updated.user.id) != str(expected_user_id):
        raise HTTPException(
            status_code=503,
            detail="Unable to confirm password activation.",
        )

    # Confirm the final account state
    identity = get_identity_by_id(
        db,
        expected_user_id,
    )

    if (
        identity is None
        or identity.email.strip().lower() != email
        or not identity.email_verified
        or not identity.has_password
        or identity.is_nutrigoa_enrollment
        or identity.has_social_identity
    ):
        raise HTTPException(
            status_code=503,
            detail="Password activation could not be confirmed.",
        )

    return supabase, response
