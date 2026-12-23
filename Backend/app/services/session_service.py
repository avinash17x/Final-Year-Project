
from app.services.supabase_user_service import (
    get_user_by_supabase_id,
)
from app.services.supabase_token_service import (
    verify_supabase_access_token,
)
from app.schemas.auth import (
    AuthResponse,
    RefreshTokenRequest,
    UserOut,
    LogoutResponse,
)
from supabase_auth.errors import (
    AuthApiError,
    AuthRetryableError,
)
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.services.authorized_session_service import (
    get_authorized_session,
    revoke_authorized_session,
)
from app.services.supabase_service import (
    refresh_supabase_session,
    sign_out_supabase_session,
)
from app.schemas.auth import LogoutResponse
import httpx

import logging

logger = logging.getLogger(__name__)


def refresh_user_session(
    db: Session,
    payload: RefreshTokenRequest,
) -> AuthResponse:

    # Refresh the session through Supabase.
    try:

        response = refresh_supabase_session(
            payload.refresh_token
        )

    except (
        AuthRetryableError,
        httpx.RequestError,
    ) as exc:

        raise HTTPException(
            status_code=503,
            detail=(
                "Authentication service is temporarily "
                "unavailable."
            ),
        ) from exc

    except AuthApiError as exc:

        if getattr(exc, "status", None) == 429:
            raise HTTPException(
                status_code=429,
                detail="Too many refresh requests.",
            ) from exc

        if (getattr(exc, "status", None) or 0) >= 500:
            raise HTTPException(
                status_code=503,
                detail="Authentication service unavailable.",
            ) from exc

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired refresh token.",
        ) from exc

    # Confirm that Supabase returned a valid session.
    if (
        response is None
        or response.session is None
        or response.user is None
    ):
        raise HTTPException(
            status_code=401,
            detail="Unable to refresh session.",
        )

    session = response.session

    if not session.access_token or not session.refresh_token:
        raise HTTPException(
            status_code=401,
            detail="Invalid refreshed session.",
        )

    # Validate the refreshed access token.
    verified = verify_supabase_access_token(
        session.access_token
    )

    if (
        str(response.user.id)
        != str(verified.supabase_user_id)
    ):
        raise HTTPException(
            status_code=401,
            detail="Session identity mismatch.",
        )

    # Retrieve the existing NutriGoa user.
    user = get_user_by_supabase_id(
        db=db,
        supabase_user_id=str(
            verified.supabase_user_id
        ),
    )

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User profile not found.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="User account is inactive.",
        )

    if not user.email_verified:
        raise HTTPException(
            status_code=403,
            detail="Email verification required.",
        )

    if user.email.strip().lower() != verified.email:
        raise HTTPException(
            status_code=403,
            detail="Account email mismatch.",
        )

    # Ensure the session was previously authorized
    # through NutriGoa's authentication flow.
    get_authorized_session(
        db=db,
        session_id=verified.session_id,
        user_id=user.user_id,
    )

    # Return tokens only after all checks pass.
    return AuthResponse(
        access_token=session.access_token,
        refresh_token=session.refresh_token,
        expires_in=session.expires_in,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )


def logout_user_session(
    db: Session,
    access_token: str,
) -> LogoutResponse:

    # Validate the access token.
    verified = verify_supabase_access_token(
        access_token
    )

    # Retrieve the existing user.
    user = get_user_by_supabase_id(
        db=db,
        supabase_user_id=str(
            verified.supabase_user_id
        ),
    )

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User profile not found.",
        )

    # Confirm that the session is authorized.
    get_authorized_session(
        db=db,
        session_id=verified.session_id,
        user_id=user.user_id,
    )

    # Revoke the NutriGoa session.
    revoke_authorized_session(
        db=db,
        session_id=verified.session_id,
        user_id=user.user_id,
    )

    # Persist revocation before contacting Supabase.
    db.commit()

    # Revoke the corresponding Supabase session.
    try:

        sign_out_supabase_session(
            access_token
        )

    except Exception as exc:

        logger.warning(
            "Supabase sign-out failed: type=%s, code=%s",
            type(exc).__name__,
            getattr(exc, "code", None),
        )

    return LogoutResponse(
        success=True,
        message="Logged out successfully.",
    )
