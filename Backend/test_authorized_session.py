from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import engine
from app.models.user import User

from app.services.authorized_session_service import (
    create_authorized_session,
    get_authorized_session,
    revoke_authorized_session,
    utc_now,
)


def expect_error(function, status_code):

    try:
        function()

    except HTTPException as exc:
        assert exc.status_code == status_code
        return

    raise AssertionError(
        "Expected exception was not raised."
    )


def main():

    with Session(engine) as db:

        try:

            user = db.scalar(
                select(User).where(
                    User.is_active.is_(True),
                    User.supabase_user_id.is_not(None),
                ).limit(1)
            )

            assert user is not None, (
                "No existing active Supabase user found."
            )

            user_id = user.user_id
            session_id = uuid4()

            session = create_authorized_session(
                db=db,
                session_id=session_id,
                user_id=user_id,
                auth_method="password_otp",
            )

            assert session.session_id == session_id

            print("[PASS] Authorized session created")

            retrieved = get_authorized_session(
                db,
                session_id,
                user_id,
            )

            assert retrieved.user_id == user_id

            print("[PASS] Authorized session retrieved")

            expect_error(
                lambda: get_authorized_session(
                    db,
                    session_id,
                    str(uuid4()),
                ),
                401,
            )

            print("[PASS] Incorrect session owner rejected")

            expect_error(
                lambda: get_authorized_session(
                    db,
                    uuid4(),
                    user_id,
                ),
                401,
            )

            print("[PASS] Unknown session rejected")

            expect_error(
                lambda: create_authorized_session(
                    db,
                    session_id,
                    user_id,
                    "password_otp",
                ),
                409,
            )

            print("[PASS] Duplicate session rejected")

            session.expires_at = (
                utc_now() - timedelta(seconds=1)
            )

            db.flush()

            expect_error(
                lambda: get_authorized_session(
                    db,
                    session_id,
                    user_id,
                ),
                401,
            )

            print("[PASS] Expired session rejected")

            session.expires_at = (
                utc_now() + timedelta(days=1)
            )

            db.flush()

            revoke_authorized_session(
                db,
                session_id,
                user_id,
            )

            assert session.revoked_at is not None

            print("[PASS] Session revoked")

            expect_error(
                lambda: get_authorized_session(
                    db,
                    session_id,
                    user_id,
                ),
                401,
            )

            print("[PASS] Revoked session rejected")

            try:

                create_authorized_session(
                    db,
                    uuid4(),
                    user_id,
                    "password_only",
                )

            except ValueError:

                print("[PASS] Invalid auth method rejected")

            else:

                raise AssertionError(
                    "Invalid auth method accepted."
                )

            print(
                "\nAll 9 authorized session tests passed!"
            )

        finally:

            db.rollback()

            print("Test transaction rolled back.")


if __name__ == "__main__":
    main()