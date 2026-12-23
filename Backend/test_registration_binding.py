from uuid import uuid4

from sqlalchemy.orm import Session

from app.database import engine

from app.services.pending_registration_service import (
    create_pending_registration,
)

from app.services.login_challenge_service import (
    create_login_challenge,
    get_login_challenge,
)


def main():

    with Session(engine) as db:

        try:

            email = "binding-test@example.com"

            registration_token, registration = (
                create_pending_registration(
                    db=db,
                    full_name="Test User",
                    email=email,
                )
            )

            print("[PASS] Pending registration created")

            challenge_token, challenge = (
                create_login_challenge(
                    db=db,
                    supabase_user_id=str(uuid4()),
                    email=email,
                    password_verified=False,
                    registration_id=registration.registration_id,
                )
            )

            assert (
                challenge.registration_id
                == registration.registration_id
            )

            print("[PASS] Challenge linked to registration")

            assert challenge.password_verified_at is None

            print("[PASS] First-login password not marked verified")

            retrieved = get_login_challenge(
                db,
                challenge_token,
            )

            assert (
                retrieved.registration_id
                == registration.registration_id
            )

            print("[PASS] Registration binding retrieved")

            _, normal_challenge = create_login_challenge(
                db=db,
                supabase_user_id=str(uuid4()),
                email=email,
                password_verified=True,
            )

            assert normal_challenge.registration_id is None

            print("[PASS] Normal login has no registration binding")

            assert normal_challenge.password_verified_at is not None

            print("[PASS] Normal login password marked verified")

            print("\nAll 6 registration binding tests passed!")

        finally:

            db.rollback()


if __name__ == "__main__":
    main()