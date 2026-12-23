from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

import jwt

from fastapi import HTTPException

from app.config import get_settings

from app.services.supabase_service import (
    get_supabase_user,
)


@dataclass(frozen=True)
class VerifiedSupabaseSession:

    session_id: UUID
    supabase_user_id: UUID
    email: str
    expires_at: datetime


def verify_supabase_access_token(
    access_token: str,
) -> VerifiedSupabaseSession:

    try:

        # Validate the token through Supabase Auth first.

        response = get_supabase_user(access_token)

        if response is None or response.user is None:
            raise ValueError("Invalid Supabase user.")

        user = response.user

        # Read claims from the same remotely validated token.
        # Never use this decoding operation alone
        # as proof of token authenticity.

        claims = jwt.decode(
            access_token,
            options={
                "verify_signature": False,
            },
        )

        settings = get_settings()

        expected_issuer = (
            settings.supabase_url.rstrip("/")
            + "/auth/v1"
        )

        if claims.get("iss") != expected_issuer:
            raise ValueError("Invalid token issuer.")

        audience = claims.get("aud")

        if isinstance(audience, str):
            audience = [audience]

        if (
            not isinstance(audience, list)
            or "authenticated" not in audience
        ):
            raise ValueError("Invalid token audience.")

        if claims.get("role") != "authenticated":
            raise ValueError("Invalid token role.")

        user_id = UUID(str(claims["sub"]))

        if user_id != UUID(str(user.id)):
            raise ValueError("Token identity mismatch.")

        session_id = UUID(str(claims["session_id"]))

        expires_at = datetime.fromtimestamp(
            claims["exp"],
            tz=timezone.utc,
        )

        if expires_at <= datetime.now(timezone.utc):
            raise ValueError("Token expired.")

        if not user.email_confirmed_at:
            raise ValueError("Email not verified.")

        email = (user.email or "").strip().lower()

        if not email:
            raise ValueError("Email unavailable.")

        return VerifiedSupabaseSession(
            session_id=session_id,
            supabase_user_id=user_id,
            email=email,
            expires_at=expires_at,
        )

    except Exception as exc:

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication session.",
            headers={
                "WWW-Authenticate": "Bearer",
            },
        ) from exc