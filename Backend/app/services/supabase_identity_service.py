from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class SupabaseIdentity:

    user_id: UUID
    email: str
    email_verified: bool
    has_password: bool
    has_social_identity: bool
    is_nutrigoa_enrollment: bool


def get_identity_by_email(
    db: Session,
    email: str,
) -> SupabaseIdentity | None:

    query = text("""
        SELECT
            u.id AS user_id,
            u.email,
            u.email_confirmed_at IS NOT NULL
                AS email_verified,
            COALESCE(u.encrypted_password, '') <> ''
                AS has_password,
            EXISTS (
                SELECT 1
                FROM auth.identities i
                WHERE i.user_id = u.id
                AND i.provider <> 'email'
            ) AS has_social_identity,
            COALESCE(
                u.raw_app_meta_data ->> 'nutrigoa_enrollment',
                'false'
            ) = 'true' AS is_nutrigoa_enrollment
        FROM auth.users u
        WHERE LOWER(u.email) = :email
        LIMIT 2
    """)

    rows = db.execute(
        query,
        {"email": email.strip().lower()},
    ).mappings().all()

    if not rows:
        return None

    if len(rows) != 1:
        raise RuntimeError(
            "Ambiguous Supabase identity."
        )

    row = rows[0]

    return SupabaseIdentity(
        user_id=UUID(str(row["user_id"])),
        email=row["email"],
        email_verified=row["email_verified"],
        has_password=row["has_password"],
        has_social_identity=row["has_social_identity"],
        is_nutrigoa_enrollment=row["is_nutrigoa_enrollment"],
    )


def get_identity_by_id(
    db: Session,
    user_id: str | UUID,
) -> SupabaseIdentity | None:

    query = text("""
        SELECT
            u.id AS user_id,
            u.email,
            u.email_confirmed_at IS NOT NULL
                AS email_verified,
            COALESCE(u.encrypted_password, '') <> ''
                AS has_password,
            EXISTS (
                SELECT 1
                FROM auth.identities i
                WHERE i.user_id = u.id
                AND i.provider <> 'email'
            ) AS has_social_identity,
            COALESCE(
                u.raw_app_meta_data ->> 'nutrigoa_enrollment',
                'false'
            ) = 'true' AS is_nutrigoa_enrollment
        FROM auth.users u
        WHERE u.id = CAST(:user_id AS UUID)
    """)

    row = db.execute(
        query,
        {"user_id": str(user_id)},
    ).mappings().one_or_none()

    if row is None:
        return None

    return SupabaseIdentity(
        user_id=UUID(str(row["user_id"])),
        email=row["email"],
        email_verified=row["email_verified"],
        has_password=row["has_password"],
        has_social_identity=row["has_social_identity"],
        is_nutrigoa_enrollment=row["is_nutrigoa_enrollment"],
    )