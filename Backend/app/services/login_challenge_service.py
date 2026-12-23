import hashlib
import secrets

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import LoginChallenge


CHALLENGE_EXPIRY_SECONDS = 300
MAX_CHALLENGE_ATTEMPTS = 5
RESEND_COOLDOWN_SECONDS = 60


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def generate_challenge_token() -> str:
    return secrets.token_urlsafe(32)


def hash_challenge_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def create_login_challenge(
    db: Session,
    supabase_user_id: str,
    email: str,
    password_verified: bool = False,
    registration_id: UUID | None = None,
) -> tuple[str, LoginChallenge]:

    now = utc_now()
    token = generate_challenge_token()

    challenge = LoginChallenge(
        challenge_hash=hash_challenge_token(token),
        supabase_user_id=UUID(str(supabase_user_id)),
        email=email.strip().lower(),
        registration_id=registration_id,
        password_verified_at=(
            now if password_verified else None
        ),
        attempts=0,
        max_attempts=MAX_CHALLENGE_ATTEMPTS,
        created_at=now,
        expires_at=now + timedelta(
            seconds=CHALLENGE_EXPIRY_SECONDS
        ),
    )

    db.add(challenge)
    db.flush()

    return token, challenge


def get_login_challenge(
    db: Session,
    challenge_token: str,
) -> LoginChallenge:

    token_hash = hash_challenge_token(
        challenge_token
    )

    stmt = (
        select(LoginChallenge)
        .where(
            LoginChallenge.challenge_hash
            == token_hash
        )
        .with_for_update()
    )

    challenge = db.scalar(stmt)

    if challenge is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid login challenge.",
        )

    if challenge.consumed_at is not None:
        raise HTTPException(
            status_code=401,
            detail="Login challenge already used.",
        )

    if challenge.expires_at <= utc_now():
        raise HTTPException(
            status_code=401,
            detail="Login challenge expired.",
        )

    if challenge.attempts >= challenge.max_attempts:
        raise HTTPException(
            status_code=429,
            detail="Maximum verification attempts reached.",
        )

    return challenge


def increment_challenge_attempts(
    db: Session,
    challenge: LoginChallenge,
) -> None:

    if challenge.attempts >= challenge.max_attempts:
        raise HTTPException(
            status_code=429,
            detail="Maximum verification attempts reached.",
        )

    challenge.attempts += 1

    db.flush()


def mark_password_verified(
    db: Session,
    challenge: LoginChallenge,
) -> None:

    challenge.password_verified_at = utc_now()

    db.flush()


def consume_login_challenge(
    db: Session,
    challenge: LoginChallenge,
) -> None:

    challenge.consumed_at = utc_now()

    db.flush()


def validate_resend_cooldown(
    challenge: LoginChallenge,
) -> None:

    next_resend_at = challenge.created_at + timedelta(
        seconds=RESEND_COOLDOWN_SECONDS
    )

    remaining_seconds = (
        next_resend_at - utc_now()
    ).total_seconds()

    if remaining_seconds > 0:

        retry_after = max(
            1,
            int(remaining_seconds + 0.999999),
        )

        raise HTTPException(
            status_code=429,
            detail=(
                f"Please wait {retry_after} seconds "
                "before requesting another OTP."
            ),
            headers={
                "Retry-After": str(retry_after)
            },
        )
