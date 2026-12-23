import hashlib

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session


def generate_email_lock_key(email: str) -> int:

    normalized_email = email.strip().lower()

    digest = hashlib.sha256(
        f"nutrigoa:auth:{normalized_email}".encode("utf-8")
    ).digest()

    return int.from_bytes(
        digest[:8],
        byteorder="big",
        signed=True,
    )


def acquire_email_lock(
    db: Session,
    email: str,
) -> None:

    lock_key = generate_email_lock_key(email)

    acquired = db.execute(
        text("""
            SELECT pg_try_advisory_xact_lock(
                CAST(:lock_key AS BIGINT)
            )
        """),
        {"lock_key": lock_key},
    ).scalar_one()

    if not acquired:
        raise HTTPException(
            status_code=409,
            detail=(
                "Another authentication request is "
                "in progress. Please try again."
            ),
        )