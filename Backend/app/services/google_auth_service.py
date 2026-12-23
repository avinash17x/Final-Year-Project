
import logging

import httpx

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.schemas.auth import (
    AuthResponse,
    UserOut,
    GoogleOAuthStartResponse,
    GoogleOAuthExchangeRequest,
)

from app.services.oauth_transaction_service import (
    OAUTH_EXPIRY_SECONDS,
    create_oauth_transaction,
    get_oauth_transaction,
    consume_oauth_transaction,
    generate_code_challenge,
)

from app.services.supabase_service import (
    build_google_authorization_url,
    exchange_google_authorization_code,
)

from app.services.supabase_token_service import (
    verify_supabase_access_token,
)

from app.services.supabase_user_service import (
    sync_supabase_user,
    get_user_by_supabase_id,
)

from app.services.authorized_session_service import (
    create_authorized_session,
)

from app.services.auth_lock_service import (
    acquire_email_lock,
)


logger = logging.getLogger(__name__)

GOOGLE_REDIRECT_URL = "nutrigoa://auth/callback"

GOOGLE_USERINFO_URL = (
    "https://openidconnect.googleapis.com/v1/userinfo"
)


# --------------------------------------------------
# Start Google Authentication
# --------------------------------------------------


def start_google_auth(
    db: Session,
) -> GoogleOAuthStartResponse:

    transaction_token, transaction = (
        create_oauth_transaction(db)
    )

    code_challenge = generate_code_challenge(
        transaction.code_verifier
    )

    authorization_url = (
        build_google_authorization_url(
            code_challenge=code_challenge,
            redirect_to=GOOGLE_REDIRECT_URL,
        )
    )

    db.commit()

    return GoogleOAuthStartResponse(
        authorization_url=authorization_url,
        transaction_token=transaction_token,
        expires_in_seconds=OAUTH_EXPIRY_SECONDS,
    )


# --------------------------------------------------
# Verify Actual Google Identity
# --------------------------------------------------


def verify_google_identity(
    supabase_user,
    provider_token: str,
) -> dict:

    if not provider_token:
        raise HTTPException(
            status_code=401,
            detail="Google authentication proof missing.",
        )

    try:

        response = httpx.get(
            GOOGLE_USERINFO_URL,
            headers={
                "Authorization": (
                    f"Bearer {provider_token}"
                ),
            },
            timeout=15.0,
        )

    except httpx.RequestError as exc:

        raise HTTPException(
            status_code=503,
            detail="Google verification unavailable.",
        ) from exc

    if response.status_code != 200:

        raise HTTPException(
            status_code=401,
            detail="Google identity verification failed.",
        )

    try:
        google_user = response.json()

    except ValueError as exc:
        raise HTTPException(
            status_code=401,
            detail="Invalid Google identity response.",
        ) from exc

    if not isinstance(google_user, dict):
        raise HTTPException(
            status_code=401,
            detail="Invalid Google identity response.",
        )

    google_sub = google_user.get("sub")

    google_email = (
        google_user.get("email") or ""
    ).strip().lower()

    supabase_email = (
        supabase_user.email or ""
    ).strip().lower()

    if (
        not google_sub
        or not google_email
        or google_user.get("email_verified") is not True
        or google_email != supabase_email
        or not supabase_user.email_confirmed_at
    ):

        raise HTTPException(
            status_code=401,
            detail="Google identity mismatch.",
        )

    identities = (
        getattr(supabase_user, "identities", None)
        or []
    )

    matching_identity = False

    for identity in identities:

        if identity.provider != "google":
            continue

        identity_data = identity.identity_data or {}

        if identity_data.get("sub") == google_sub:

            matching_identity = True
            break

    if not matching_identity:

        raise HTTPException(
            status_code=401,
            detail="Google identity is not linked.",
        )

    return google_user


# --------------------------------------------------
# Complete Google Authentication
# --------------------------------------------------


def complete_google_auth(
    db: Session,
    payload: GoogleOAuthExchangeRequest,
) -> AuthResponse:

    transaction = get_oauth_transaction(
        db=db,
        transaction_token=payload.transaction_token,
    )

    code_verifier = transaction.code_verifier

    # Consume before external exchange.
    # A failed exchange requires a fresh login attempt.

    consume_oauth_transaction(
        db=db,
        transaction=transaction,
    )

    db.commit()

    try:

        response = exchange_google_authorization_code(
            code=payload.code,
            code_verifier=code_verifier,
        )

    except Exception as exc:

        logger.warning(
            "Google OAuth exchange failed: %s",
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=401,
            detail=(
                "Google login failed. "
                "Please start again."
            ),
        ) from exc

    if not response.user or not response.session:

        raise HTTPException(
            status_code=401,
            detail="Google session missing.",
        )

    supabase_user = response.user
    session = response.session

    if (
        not session.access_token
        or not session.refresh_token
    ):

        raise HTTPException(
            status_code=401,
            detail="Google session tokens missing.",
        )

    google_user = verify_google_identity(
        supabase_user=supabase_user,
        provider_token=getattr(
            session,
            "provider_token",
            None,
        ),
    )

    verified = verify_supabase_access_token(
        session.access_token
    )

    email = (
        supabase_user.email or ""
    ).strip().lower()

    if (
        str(verified.supabase_user_id)
        != str(supabase_user.id)
        or verified.email != email
    ):

        raise HTTPException(
            status_code=401,
            detail="Google session identity mismatch.",
        )

    acquire_email_lock(
        db=db,
        email=email,
    )

    existing_user = get_user_by_supabase_id(
        db,
        str(supabase_user.id),
    )

    if existing_user is not None:

        if (
            not existing_user.is_active
            or not existing_user.email_verified
            or existing_user.email.strip().lower()
            != email
        ):

            raise HTTPException(
                status_code=403,
                detail="Existing account is not eligible.",
            )

    full_name = google_user.get("name")

    if not isinstance(full_name, str):
        full_name = None

    elif full_name:
        full_name = full_name.strip()[:100]

    user = sync_supabase_user(
        db=db,
        supabase_user=supabase_user,
        full_name=full_name,
        commit=False,
    )

    # Populate Google profile details only for new users.

    if existing_user is None:

        user.oauth_provider = "google"

        picture = google_user.get("picture")

        if (
            isinstance(picture, str)
            and picture.startswith("https://")
        ):

            user.avatar_url = picture

    create_authorized_session(
        db=db,
        session_id=verified.session_id,
        user_id=user.user_id,
        auth_method="google",
    )

    db.flush()

    result = AuthResponse(
        access_token=session.access_token,
        refresh_token=session.refresh_token,
        expires_in=session.expires_in,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )

    db.commit()

    return result
