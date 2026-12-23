
import base64
import hashlib
import secrets

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import OAuthTransaction


OAUTH_EXPIRY_SECONDS = 300


def utc_now():
    return datetime.now(timezone.utc)


def generate_transaction_token() -> str:

    return secrets.token_urlsafe(32)


def hash_transaction_token(token: str) -> str:

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def generate_code_verifier() -> str:

    return secrets.token_urlsafe(64)


def generate_code_challenge(
    code_verifier: str,
) -> str:

    digest = hashlib.sha256(
        code_verifier.encode("ascii")
    ).digest()

    return (
        base64.urlsafe_b64encode(digest)
        .decode("ascii")
        .rstrip("=")
    )


# --------------------------------------------------
# Create OAuth Transaction
# --------------------------------------------------


def create_oauth_transaction(
    db: Session,
) -> tuple[str, OAuthTransaction]:

    token = generate_transaction_token()

    now = utc_now()

    transaction = OAuthTransaction(
        transaction_hash=hash_transaction_token(token),
        code_verifier=generate_code_verifier(),
        provider="google",
        created_at=now,
        expires_at=now + timedelta(
            seconds=OAUTH_EXPIRY_SECONDS
        ),
        consumed_at=None,
    )

    db.add(transaction)
    db.flush()

    return token, transaction


# --------------------------------------------------
# Validate OAuth Transaction
# --------------------------------------------------


def get_oauth_transaction(
    db: Session,
    transaction_token: str,
) -> OAuthTransaction:

    transaction = db.scalar(
        select(OAuthTransaction)
        .where(
            OAuthTransaction.transaction_hash
            == hash_transaction_token(
                transaction_token
            )
        )
        .with_for_update()
    )

    if transaction is None:

        raise HTTPException(
            status_code=401,
            detail="Invalid OAuth transaction.",
        )

    if transaction.consumed_at is not None:

        raise HTTPException(
            status_code=401,
            detail="OAuth transaction already used.",
        )

    if transaction.expires_at <= utc_now():

        raise HTTPException(
            status_code=401,
            detail="OAuth transaction expired.",
        )

    if transaction.provider != "google":

        raise HTTPException(
            status_code=401,
            detail="Invalid OAuth provider.",
        )

    return transaction


# --------------------------------------------------
# Consume OAuth Transaction
# --------------------------------------------------


def consume_oauth_transaction(
    db: Session,
    transaction: OAuthTransaction,
) -> None:

    if transaction.consumed_at is not None:

        raise HTTPException(
            status_code=401,
            detail="OAuth transaction already used.",
        )

    transaction.consumed_at = utc_now()

    db.flush()
