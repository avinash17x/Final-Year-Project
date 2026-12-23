import hashlib
import secrets

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import PendingRegistration


REGISTRATION_EXPIRY_SECONDS = 86400


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def generate_registration_token() -> str:
    return secrets.token_urlsafe(32)


def hash_registration_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def create_pending_registration(
    db: Session,
    full_name: str,
    email: str,
) -> tuple[str, PendingRegistration]:

    now = utc_now()

    token = generate_registration_token()

    registration = PendingRegistration(
        registration_hash=hash_registration_token(
            token
        ),
        full_name=" ".join(full_name.strip().split()),
        email=email.strip().lower(),
        created_at=now,
        expires_at=now + timedelta(
            seconds=REGISTRATION_EXPIRY_SECONDS
        ),
        consumed_at=None,
    )

    db.add(registration)
    db.flush()

    return token, registration


def get_pending_registration(
    db: Session,
    registration_token: str,
    email: str,
) -> PendingRegistration:

    token_hash = hash_registration_token(
        registration_token
    )

    stmt = (
        select(PendingRegistration)
        .where(
            PendingRegistration.registration_hash
            == token_hash
        )
        .with_for_update()
    )

    registration = db.scalar(stmt)

    if registration is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid registration token.",
        )

    if registration.email != email.strip().lower():
        raise HTTPException(
            status_code=401,
            detail="Invalid registration token.",
        )

    if registration.consumed_at is not None:
        raise HTTPException(
            status_code=401,
            detail="Registration already completed.",
        )

    if registration.expires_at <= utc_now():
        raise HTTPException(
            status_code=401,
            detail="Registration expired. Please register again.",
        )

    return registration


def consume_pending_registration(
    db: Session,
    registration: PendingRegistration,
) -> None:

    if registration.consumed_at is not None:
        raise HTTPException(
            status_code=409,
            detail="Registration already completed.",
        )

    if registration.expires_at <= utc_now():
        raise HTTPException(
            status_code=401,
            detail="Registration expired.",
        )

    registration.consumed_at = utc_now()

    db.flush()