from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import engine

from app.models.auth import PendingRegistration

from app.schemas.auth import SignUpRequest

from app.services.auth_flow_service import register_user

from app.services.pending_registration_service import (
    hash_registration_token,
)


def main():

    email = f"test-{uuid4().hex}@example.com"

    with Session(engine) as db:

        try:

            payload = SignUpRequest(
                full_name="Registration Test User",
                email=email,
                password="TestPassword123",
            )

            response = register_user(db, payload)

            assert response.success is True
            print("[PASS] Registration successful")

            assert response.verification_required is True
            print("[PASS] Email verification required")

            assert len(response.registration_token) >= 32
            print("[PASS] Registration token generated")

            registration = db.scalar(
                select(PendingRegistration).where(
                    PendingRegistration.registration_hash
                    == hash_registration_token(
                        response.registration_token
                    )
                )
            )

            assert registration is not None
            print("[PASS] Pending registration persisted")

            assert registration.email == email
            print("[PASS] Registration email matches")

            assert registration.consumed_at is None
            print("[PASS] Registration remains pending")

            assert not hasattr(response, "access_token")
            print("[PASS] No access token issued")

            print("\nAll 7 registration flow tests passed!")

        finally:

            db.rollback()

            registration = db.scalar(
                select(PendingRegistration).where(
                    PendingRegistration.email == email
                )
            )

            if registration is not None:

                db.delete(registration)
                db.commit()

            print("Temporary registration cleaned up.")


if __name__ == "__main__":
    main()