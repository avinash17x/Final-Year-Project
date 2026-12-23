from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
    func,
)

from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PendingRegistration(Base):

    __tablename__ = "pending_registrations"

    __table_args__ = (
        CheckConstraint(
            "expires_at > created_at",
            name="valid_registration_expiry",
        ),
        Index(
            "idx_registration_email",
            "email",
        ),
        Index(
            "idx_registration_expiry",
            "expires_at",
        ),
        {"schema": "nutrigoa_auth"},
    )

    registration_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    registration_hash: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        unique=True,
    )

    full_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class LoginChallenge(Base):

    __tablename__ = "login_challenges"

    __table_args__ = (
        CheckConstraint(
            "attempts >= 0 AND max_attempts > 0 "
            "AND attempts <= max_attempts",
            name="valid_attempts",
        ),
        {"schema": "nutrigoa_auth"},
    )

    challenge_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    challenge_hash: Mapped[str] = mapped_column(
        Text,
        unique=True,
        nullable=False,
    )

    supabase_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    password_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )

    max_attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("5"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    registration_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "nutrigoa_auth.pending_registrations.registration_id"
        ),
        nullable=True,
    )


class AuthorizedSession(Base):

    __tablename__ = "authorized_sessions"

    __table_args__ = (
        CheckConstraint(
            "auth_method IN "
            "('password_otp', 'google', 'github')",
            name="valid_auth_method",
        ),
        {"schema": "nutrigoa_auth"},
    )

    session_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
    )

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "users.user_id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    auth_method: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class OAuthTransaction(Base):

    __tablename__ = "oauth_transactions"

    __table_args__ = (
        CheckConstraint(
            "provider IN ('google')",
            name="valid_oauth_provider",
        ),
        CheckConstraint(
            "expires_at > created_at",
            name="valid_oauth_expiry",
        ),
        {"schema": "nutrigoa_auth"},
    )

    transaction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    transaction_hash: Mapped[str] = mapped_column(
        Text,
        unique=True,
        nullable=False,
    )

    code_verifier: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    provider: Mapped[str] = mapped_column(
        String(30),
        default="google",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
