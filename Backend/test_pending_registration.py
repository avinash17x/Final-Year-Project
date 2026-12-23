from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.database import engine

from app.services.pending_registration_service import (
    create_pending_registration,
    get_pending_registration,
    consume_pending_registration,
    hash_registration_token,
    utc_now,
)


def expect_error(token, email, db, expected_status):

    try:
        get_pending_registration(
            db=db,
            registration_token=token,
            email=email,
        )

    except HTTPException as exc:
        assert exc.status_code == expected_status
        return

    raise AssertionError(
        f"Expected HTTP {expected_status}"
    )


def main():

    with Session(engine) as db:

        try:

            # Test 1: Create registration

            token, registration = (
                create_pending_registration(
                    db=db,
                    full_name="  Test   User  ",
                    email="TEST@example.com",
                )
            )

            assert registration.registration_id is not None

            print("[PASS] Pending registration created")


            # Test 2: Verify stored token hash

            assert registration.registration_hash == (
                hash_registration_token(token)
            )

            assert registration.registration_hash != token

            print("[PASS] Registration token hash stored correctly")


            # Test 3: Verify normalized data

            assert registration.full_name == "Test User"
            assert registration.email == "test@example.com"

            print("[PASS] Registration data normalized")


            # Test 4: Retrieve registration

            retrieved = get_pending_registration(
                db=db,
                registration_token=token,
                email="test@example.com",
            )

            assert retrieved.registration_id == (
                registration.registration_id
            )

            print("[PASS] Registration retrieved")


            # Test 5: Reject mismatched email

            expect_error(
                token,
                "different@example.com",
                db,
                401,
            )

            print("[PASS] Mismatched email rejected")


            # Test 6: Verify registration validity

            validity = (
                registration.expires_at
                - registration.created_at
            ).total_seconds()

            assert validity == 86400

            print("[PASS] 24-hour registration validity verified")


            # Test 7: Consume registration

            consume_pending_registration(
                db,
                registration,
            )

            assert registration.consumed_at is not None

            print("[PASS] Registration consumed")


            # Test 8: Reject consumed registration

            expect_error(
                token,
                "test@example.com",
                db,
                401,
            )

            print("[PASS] Consumed registration rejected")


            # Test 9: Reject expired registration

            token2, registration2 = (
                create_pending_registration(
                    db=db,
                    full_name="Expired User",
                    email="expired@example.com",
                )
            )

            now = utc_now()

            registration2.created_at = (
                now - timedelta(hours=25)
            )

            registration2.expires_at = (
                now - timedelta(hours=1)
            )

            db.flush()

            expect_error(
                token2,
                "expired@example.com",
                db,
                401,
            )

            print("[PASS] Expired registration rejected")


            # Test 10: Reject invalid token

            expect_error(
                "invalid-registration-token",
                "test@example.com",
                db,
                401,
            )

            print("[PASS] Invalid registration token rejected")


            # Test 11: Independent registration tokens

            token3, registration3 = (
                create_pending_registration(
                    db=db,
                    full_name="First User",
                    email="duplicate@example.com",
                )
            )

            token4, registration4 = (
                create_pending_registration(
                    db=db,
                    full_name="Second User",
                    email="duplicate@example.com",
                )
            )

            assert token3 != token4

            assert registration3.registration_id != (
                registration4.registration_id
            )

            print("[PASS] Independent registrations supported")


            print("\nAll 11 registration tests passed!")

        finally:

            db.rollback()

            print("Test transaction rolled back.")


if __name__ == "__main__":
    main()