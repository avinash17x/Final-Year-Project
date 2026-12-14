import base64
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Dict, Optional, Tuple
import uuid
import httpx
import jwt
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.config import Settings
from app.models.user import User


class ClerkConfigurationError(RuntimeError):
    """Raised when a Clerk RS256 token arrives but Clerk issuer/JWKS is not configured."""


class ClerkVerificationError(RuntimeError):
    """Raised when a Clerk JWT fails signature, issuer, or expiration checks."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def derive_clerk_issuer_from_publishable_key(publishable_key: str) -> Optional[str]:
    """
    Clerk publishable keys encode the Frontend API domain in base64 after
    'pk_test_' or 'pk_live_', terminated by '$'.
    """
    key = (publishable_key or "").strip()
    for prefix in ("pk_test_", "pk_live_"):
        if key.startswith(prefix):
            encoded = key[len(prefix) :]
            padding = "=" * (-len(encoded) % 4)
            try:
                decoded = base64.b64decode(encoded + padding).decode("utf-8").rstrip("$")
            except Exception:
                return None
            if "." in decoded and not decoded.startswith("http"):
                return f"https://{decoded}"
            if decoded.startswith("https://"):
                return decoded.rstrip("/")
    return None


def resolve_clerk_issuer_and_jwks(settings: Settings) -> Tuple[Optional[str], Optional[str]]:
    issuer = (settings.clerk_issuer or "").strip().rstrip("/") or None
    if not issuer and settings.clerk_publishable_key:
        issuer = derive_clerk_issuer_from_publishable_key(settings.clerk_publishable_key)

    jwks_url = (settings.clerk_jwks_url or "").strip() or None
    if not jwks_url and issuer:
        jwks_url = f"{issuer}/.well-known/jwks.json"

    return issuer, jwks_url


@lru_cache(maxsize=4)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_jwk_set=True, lifespan=3600)


def verify_clerk_token(token: str, settings: Settings) -> Dict[str, Any]:
    """Verify an RS256 Clerk session JWT against Clerk's JWKS endpoint."""
    issuer, jwks_url = resolve_clerk_issuer_and_jwks(settings)
    if not jwks_url:
        raise ClerkConfigurationError(
            "Clerk authentication is not configured on the backend (set CLERK_PUBLISHABLE_KEY or CLERK_ISSUER)."
        )

    try:
        signing_key = _get_jwk_client(jwks_url).get_signing_key_from_jwt(token)
        decode_kwargs: Dict[str, Any] = {
            "algorithms": ["RS256"],
            "options": {"verify_aud": False},
        }
        if issuer:
            decode_kwargs["issuer"] = issuer
        claims = jwt.decode(token, signing_key.key, **decode_kwargs)
    except jwt.PyJWTError as exc:
        raise ClerkVerificationError("Invalid or expired Clerk session token.") from exc

    if not claims.get("sub"):
        raise ClerkVerificationError("Clerk token is missing subject claim.")
    return claims


def fetch_clerk_user_profile(clerk_user_id: str, settings: Settings) -> Dict[str, Optional[str]]:
    """Optional Clerk Backend API lookup when JWT claims omit email, provider, or avatar."""
    secret = (settings.clerk_secret_key or "").strip()
    if not secret:
        return {}
    try:
        res = httpx.get(
            f"https://api.clerk.com/v1/users/{clerk_user_id}",
            headers={"Authorization": f"Bearer {secret}"},
            timeout=5.0,
        )
        if not res.is_success:
            return {}
        data = res.json()
        primary_id = data.get("primary_email_address_id")
        emails = data.get("email_addresses") or []
        chosen_email = None
        for entry in emails:
            if entry.get("id") == primary_id:
                chosen_email = entry.get("email_address")
                break
        if not chosen_email and emails:
            chosen_email = emails[0].get("email_address")

        first = (data.get("first_name") or "").strip()
        last = (data.get("last_name") or "").strip()
        full_name = " ".join(part for part in (first, last) if part) or data.get("username")

        ext_accounts = data.get("external_accounts") or []
        oauth_provider = None
        for acc in ext_accounts:
            prov = (acc.get("provider") or "").replace("oauth_", "").strip()
            if prov:
                oauth_provider = prov
                break

        return {
            "email": chosen_email,
            "full_name": full_name,
            "avatar_url": data.get("image_url"),
            "username": data.get("username"),
            "oauth_provider": oauth_provider,
        }
    except Exception:
        return {}


def sync_clerk_user(
    db: Session,
    claims: Dict[str, Any],
    settings: Settings,
    hints: Optional[Dict[str, Optional[str]]] = None,
    record_login: bool = False,
) -> User:
    """Find or upsert a public.users record from verified Clerk JWT claims."""
    clerk_user_id = str(claims["sub"])
    hints = hints or {}

    email = (
        claims.get("email")
        or claims.get("email_address")
        or hints.get("email")
    )
    full_name = (
        claims.get("name")
        or claims.get("full_name")
        or hints.get("full_name")
    )
    avatar_url = (
        claims.get("picture")
        or claims.get("avatar_url")
        or hints.get("avatar_url")
    )
    username = claims.get("username") or hints.get("username")
    oauth_provider = hints.get("oauth_provider")

    if not email or not full_name or not avatar_url or not oauth_provider:
        api_profile = fetch_clerk_user_profile(clerk_user_id, settings)
        email = email or api_profile.get("email")
        full_name = full_name or api_profile.get("full_name")
        avatar_url = avatar_url or api_profile.get("avatar_url")
        username = username or api_profile.get("username")
        oauth_provider = oauth_provider or api_profile.get("oauth_provider")

    clean_email = (email or f"{clerk_user_id}@clerk.local").strip().lower()
    clean_name = (
        " ".join(str(full_name).strip().split())
        if full_name
        else clean_email.split("@")[0]
    )[:100]
    clean_provider = (
        oauth_provider.replace("oauth_", "").strip().lower()[:50]
        if oauth_provider
        else None
    )
    clean_username = username.strip()[:100] if username else None

    user = db.scalars(select(User).where(User.clerk_user_id == clerk_user_id)).first()
    if user is None and email:
        user = db.scalars(select(User).where(User.email == clean_email)).first()

    if user is None:
        user = User(
            user_id=str(uuid.uuid4()),
            clerk_user_id=clerk_user_id,
            auth_provider="clerk",
            oauth_provider=clean_provider or "email",
            username=clean_username,
            full_name=clean_name,
            email=clean_email,
            password_hash=None,
            avatar_url=avatar_url,
            is_active=True,
            last_login_at=_utc_now(),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    changed = False
    if user.clerk_user_id != clerk_user_id:
        user.clerk_user_id = clerk_user_id
        changed = True
    if user.auth_provider != "clerk":
        user.auth_provider = "clerk"
        changed = True
    if clean_provider and user.oauth_provider != clean_provider:
        user.oauth_provider = clean_provider
        changed = True
    if clean_username and user.username != clean_username:
        user.username = clean_username
        changed = True
    if clean_name and user.full_name != clean_name and full_name:
        user.full_name = clean_name
        changed = True
    if email and user.email != clean_email and user.email.endswith("@clerk.local"):
        user.email = clean_email
        changed = True
    if avatar_url and user.avatar_url != avatar_url:
        user.avatar_url = avatar_url
        changed = True
    if record_login or user.last_login_at is None:
        user.last_login_at = _utc_now()
        changed = True

    if changed:
        db.commit()
        db.refresh(user)

    return user
