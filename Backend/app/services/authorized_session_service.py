from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import AuthorizedSession


SESSION_EXPIRY_DAYS = 30

ALLOWED_AUTH_METHODS = {
    "password_otp",
    "google",
    "github",
}


def utc_now():
    return datetime.now(timezone.utc)


def create_authorized_session(
    db: Session,
    session_id: str | UUID,
    user_id: str,
    auth_method: str,
) -> AuthorizedSession:

    if auth_method not in ALLOWED_AUTH_METHODS:
        raise ValueError("Invalid authentication method.")

    session_uuid = UUID(str(session_id))

    existing = db.get(
        AuthorizedSession,
        session_uuid,
    )

    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="Session already registered.",
        )

    now = utc_now()

    session = AuthorizedSession(
        session_id=session_uuid,
        user_id=user_id,
        auth_method=auth_method,
        verified_at=now,
        expires_at=now + timedelta(
            days=SESSION_EXPIRY_DAYS
        ),
        revoked_at=None,
    )

    db.add(session)
    db.flush()

    return session


def get_authorized_session(
    db: Session,
    session_id: str | UUID,
    user_id: str,
) -> AuthorizedSession:

    try:
        session_uuid = UUID(str(session_id))

    except (ValueError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Invalid session.",
        )

    session = db.scalar(
        select(AuthorizedSession).where(
            AuthorizedSession.session_id == session_uuid,
            AuthorizedSession.user_id == user_id,
        )
    )

    if session is None:
        raise HTTPException(
            status_code=401,
            detail="Session is not authorized.",
        )

    if session.revoked_at is not None:
        raise HTTPException(
            status_code=401,
            detail="Session has been revoked.",
        )

    if session.expires_at <= utc_now():
        raise HTTPException(
            status_code=401,
            detail="Session has expired.",
        )

    if session.auth_method not in ALLOWED_AUTH_METHODS:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication method.",
        )

    return session


def revoke_authorized_session(
    db: Session,
    session_id: str | UUID,
    user_id: str,
) -> None:

    session = db.scalar(
        select(AuthorizedSession).where(
            AuthorizedSession.session_id
            == UUID(str(session_id)),
            AuthorizedSession.user_id == user_id,
        ).with_for_update()
    )

    if session is not None and session.revoked_at is None:

        session.revoked_at = utc_now()

        db.flush()