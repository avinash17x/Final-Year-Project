from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import hashlib
import hmac
import secrets
import smtplib
from typing import Optional
import uuid
from sqlalchemy import desc, select
from sqlalchemy.orm import Session
from app.config import Settings
from app.models.user import EmailOTP, User

VALID_OTP_PURPOSES = {"login", "oauth_verify", "signup"}


class OTPDeliveryError(RuntimeError):
    """Raised when sending an OTP email via SMTP fails."""


class OTPRateLimitError(RuntimeError):
    """Raised when an OTP resend is requested before the cooldown expires."""


class OTPVerificationError(RuntimeError):
    """Raised when an OTP code is missing, expired, locked, or invalid."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def generate_otp_code(length: int = 6) -> str:
    upper = 10**length
    return f"{secrets.randbelow(upper):0{length}d}"


def hash_otp_code(email: str, purpose: str, code: str, secret_key: str) -> str:
    message = f"{email.strip().lower()}|{purpose.strip().lower()}|{code.strip()}".encode(
        "utf-8"
    )
    return hmac.new(secret_key.encode("utf-8"), message, hashlib.sha256).hexdigest()


def send_otp_email(
    recipient_email: str,
    code: str,
    purpose: str,
    settings: Settings,
) -> str:
    """
    Deliver the 6-digit OTP code via SMTP or print to backend stdout when
    EMAIL_DELIVERY_MODE=console (default for local development).
    Returns the delivery mode used ('smtp' or 'console').
    """
    mode = (settings.email_delivery_mode or "console").strip().lower()
    if mode != "smtp":
        print(
            f"[NutriGoa OTP][{purpose}] Email: {recipient_email} | "
            f"Code: {code} | Expires in {settings.otp_expire_minutes} min",
            flush=True,
        )
        return "console"

    if not settings.smtp_host or not settings.smtp_from_email:
        raise OTPDeliveryError(
            "SMTP is enabled (EMAIL_DELIVERY_MODE=smtp) but SMTP_HOST or SMTP_FROM_EMAIL is missing."
        )

    purpose_label = (
        "account verification" if purpose == "oauth_verify" else "sign-in verification"
    )
    msg = EmailMessage()
    msg["Subject"] = f"Your NutriGoa verification code: {code}"
    msg["From"] = settings.smtp_from_email
    msg["To"] = recipient_email
    msg.set_content(
        f"Hello,\n\n"
        f"Your NutriGoa {purpose_label} code is:\n\n"
        f"    {code}\n\n"
        f"This code expires in {settings.otp_expire_minutes} minutes.\n"
        f"If you did not request this code, you can safely ignore this email.\n\n"
        f"— NutriGoa"
    )

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            if settings.smtp_use_tls:
                server.starttls()
            if settings.smtp_username and settings.smtp_password:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(msg)
    except Exception as exc:
        raise OTPDeliveryError(
            "Failed to send verification email via SMTP. Check SMTP settings in Backend/.env."
        ) from exc

    return "smtp"


def create_and_send_otp(
    db: Session,
    email: str,
    purpose: str,
    settings: Settings,
) -> tuple[EmailOTP, str]:
    """
    Create a hashed OTP record (enforcing resend cooldown and invalidating
    previous unconsumed OTPs for the same email/purpose) and deliver it.
    """
    clean_email = email.strip().lower()
    clean_purpose = purpose.strip().lower() if purpose in VALID_OTP_PURPOSES else "login"
    now = _utc_now()

    latest = db.scalars(
        select(EmailOTP)
        .where(
            EmailOTP.email == clean_email,
            EmailOTP.purpose == clean_purpose,
            EmailOTP.consumed_at.is_(None),
        )
        .order_by(desc(EmailOTP.created_at))
    ).first()

    cooldown = max(0, settings.otp_resend_cooldown_seconds)
    if latest is not None and cooldown > 0:
        elapsed = (now - latest.created_at).total_seconds()
        if elapsed < cooldown:
            wait_sec = max(1, int(cooldown - elapsed))
            raise OTPRateLimitError(
                f"Please wait {wait_sec}s before requesting another OTP."
            )

    # Invalidate older unconsumed codes for this email & purpose
    older_otps = db.scalars(
        select(EmailOTP).where(
            EmailOTP.email == clean_email,
            EmailOTP.purpose == clean_purpose,
            EmailOTP.consumed_at.is_(None),
        )
    ).all()
    for row in older_otps:
        row.consumed_at = now

    code = generate_otp_code(6)
    otp_record = EmailOTP(
        otp_id=str(uuid.uuid4()),
        email=clean_email,
        purpose=clean_purpose,
        code_hash=hash_otp_code(clean_email, clean_purpose, code, settings.jwt_secret_key),
        attempts=0,
        max_attempts=max(1, settings.otp_max_attempts),
        expires_at=now + timedelta(minutes=max(1, settings.otp_expire_minutes)),
        consumed_at=None,
        created_at=now,
    )
    db.add(otp_record)
    db.commit()
    db.refresh(otp_record)

    try:
        delivery_mode = send_otp_email(clean_email, code, clean_purpose, settings)
    except OTPDeliveryError:
        otp_record.consumed_at = _utc_now()
        db.commit()
        raise

    return otp_record, delivery_mode


def verify_and_consume_otp(
    db: Session,
    email: str,
    purpose: str,
    code: str,
    settings: Settings,
) -> EmailOTP:
    """Validate an incoming 6-digit OTP against the latest active record."""
    clean_email = email.strip().lower()
    clean_purpose = purpose.strip().lower() if purpose in VALID_OTP_PURPOSES else "login"
    now = _utc_now()

    record = db.scalars(
        select(EmailOTP)
        .where(
            EmailOTP.email == clean_email,
            EmailOTP.purpose == clean_purpose,
            EmailOTP.consumed_at.is_(None),
        )
        .order_by(desc(EmailOTP.created_at))
    ).first()

    if record is None:
        raise OTPVerificationError(
            "No active verification code found. Please request a new OTP."
        )

    if record.expires_at < now:
        record.consumed_at = now
        db.commit()
        raise OTPVerificationError(
            "Verification code has expired. Please request a new OTP."
        )

    if record.attempts >= record.max_attempts:
        record.consumed_at = now
        db.commit()
        raise OTPVerificationError(
            "Too many incorrect attempts. Please request a new OTP."
        )

    expected_hash = hash_otp_code(
        clean_email, clean_purpose, code.strip(), settings.jwt_secret_key
    )
    if not hmac.compare_digest(record.code_hash, expected_hash):
        record.attempts += 1
        if record.attempts >= record.max_attempts:
            record.consumed_at = now
        db.commit()
        remaining = max(0, record.max_attempts - record.attempts)
        if remaining == 0:
            raise OTPVerificationError(
                "Too many incorrect attempts. Please request a new OTP."
            )
        raise OTPVerificationError(
            f"Incorrect verification code. {remaining} attempt(s) remaining."
        )

    record.consumed_at = now
    db.commit()
    db.refresh(record)
    return record


def get_or_create_verified_user(
    db: Session,
    email: str,
    full_name: Optional[str] = None,
    oauth_provider: Optional[str] = None,
    avatar_url: Optional[str] = None,
) -> User:
    """Fetch existing user or create a passwordless OTP-verified account."""
    clean_email = email.strip().lower()
    now = _utc_now()
    user = db.scalars(select(User).where(User.email == clean_email)).first()

    clean_provider = (
        oauth_provider.replace("oauth_", "").strip().lower()[:50]
        if oauth_provider
        else None
    )

    if user is None:
        display_name = (
            " ".join(str(full_name).strip().split())
            if full_name and str(full_name).strip()
            else clean_email.split("@")[0]
        )[:100]
        user = User(
            user_id=str(uuid.uuid4()),
            auth_provider="clerk" if clean_provider in {"google", "github"} else "email_otp",
            oauth_provider=clean_provider or "email_otp",
            full_name=display_name,
            email=clean_email,
            password_hash=None,
            avatar_url=avatar_url,
            email_verified=True,
            email_verified_at=now,
            is_active=True,
            last_login_at=now,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    user.email_verified = True
    user.email_verified_at = now
    user.last_login_at = now
    if full_name and str(full_name).strip() and user.full_name == clean_email.split("@")[0]:
        user.full_name = " ".join(str(full_name).strip().split())[:100]
    if clean_provider and not user.oauth_provider:
        user.oauth_provider = clean_provider
    if avatar_url and not user.avatar_url:
        user.avatar_url = avatar_url
    db.commit()
    db.refresh(user)
    return user
