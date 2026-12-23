from datetime import datetime
import re
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_email(value: str) -> str:
    cleaned = value.strip().lower()
    if not EMAIL_PATTERN.match(cleaned) or len(cleaned) > 255:
        raise ValueError("Please enter a valid email address.")
    return cleaned


class SignUpRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class SignInRequest(BaseModel):
    email: str = Field(
        min_length=5,
        max_length=255,
    )

    password: str = Field(
        min_length=1,
        max_length=128,
    )

    registration_token: Optional[str] = Field(
        default=None,
        min_length=32,
        max_length=256,
    )

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    supabase_user_id: Optional[str] = None
    clerk_user_id: Optional[str] = None
    auth_provider: str = "local"
    oauth_provider: Optional[str] = None
    username: Optional[str] = None
    full_name: str
    email: str
    avatar_url: Optional[str] = None
    email_verified: bool = False
    email_verified_at: Optional[datetime] = None
    is_active: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime


class ClerkSyncRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=100)
    email: Optional[str] = Field(default=None, max_length=255)
    avatar_url: Optional[str] = Field(default=None, max_length=1000)
    oauth_provider: Optional[str] = Field(default=None, max_length=50)
    username: Optional[str] = Field(default=None, max_length=100)


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    expires_in: Optional[int] = None
    token_type: str = "bearer"
    user: UserOut


class OTPRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    purpose: str = Field(default="login", max_length=30)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("purpose")
    @classmethod
    def validate_purpose(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"login", "oauth_verify", "signup"}:
            raise ValueError("Invalid OTP purpose.")
        return cleaned


class OTPRequestResponse(BaseModel):
    sent: bool = True
    email: str
    purpose: str
    expires_in_seconds: int
    delivery_mode: str
    message: str


class OTPVerifyRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    code: str = Field(min_length=6, max_length=6)
    purpose: str = Field(default="login", max_length=30)
    full_name: Optional[str] = Field(default=None, max_length=100)
    oauth_provider: Optional[str] = Field(default=None, max_length=50)
    avatar_url: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str) -> str:
        cleaned = value.strip()
        if not (len(cleaned) == 6 and cleaned.isdigit()):
            raise ValueError("OTP code must be a 6-digit number.")
        return cleaned

    @field_validator("purpose")
    @classmethod
    def validate_purpose(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"login", "oauth_verify", "signup"}:
            raise ValueError("Invalid OTP purpose.")
        return cleaned


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(min_length=1)

# --------------------------------------------------
# New Supabase Authentication Schemas
# --------------------------------------------------


class RegistrationResponse(BaseModel):
    success: bool = True
    email: str
    registration_token: str
    verification_required: bool = True
    expires_in_seconds: int = 86400
    message: str


class LoginChallengeResponse(BaseModel):
    challenge_token: str
    email: str
    otp_required: bool = True
    is_first_login: bool = False
    expires_in_seconds: int = 300
    message: str


class LoginVerifyRequest(BaseModel):
    challenge_token: str = Field(
        min_length=32,
        max_length=256,
    )

    code: str = Field(
        min_length=6,
        max_length=6,
    )

    password: str = Field(
        min_length=1,
        max_length=128,
    )

    registration_token: Optional[str] = Field(
        default=None,
        min_length=32,
        max_length=256,
    )

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str) -> str:
        if not re.fullmatch(r"[0-9]{6}", value):
            raise ValueError(
                "OTP code must be a 6-digit number."
            )

        return value


class LoginResendRequest(BaseModel):
    challenge_token: str = Field(
        min_length=32,
        max_length=256,
    )


class LogoutResponse(BaseModel):
    success: bool = True
    message: str = "Logged out successfully."


class RegistrationRestartRequest(BaseModel):
    full_name: str = Field(
        min_length=2,
        max_length=100,
    )

    email: str = Field(
        min_length=5,
        max_length=255,
    )

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())

        if len(cleaned) < 2:
            raise ValueError(
                "Full name must be at least 2 characters."
            )

        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class GoogleOAuthStartResponse(BaseModel):

    authorization_url: str

    transaction_token: str

    expires_in_seconds: int = 300


class GoogleOAuthExchangeRequest(BaseModel):

    transaction_token: str = Field(
        min_length=32,
        max_length=256,
    )

    code: str = Field(
        min_length=1,
        max_length=2048,
    )
