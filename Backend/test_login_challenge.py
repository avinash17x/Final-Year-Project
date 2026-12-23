from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.database import engine

from app.services.login_challenge_service import (
    create_login_challenge,
    get_login_challenge,
    increment_challenge_attempts,
    mark_password_verified,
    consume_login_challenge,
    hash_challenge_token,
    utc_now,
)


def expect_error(token, db, expected_status):
    try:
        get_login_challenge(db, token)

    except HTTPException as exc:
        assert exc.status_code == expected_status
        return

    raise AssertionError(
        f"Expected HTTP {expected_status}"
    )


def main():

    with Session(engine) as db:

        try:

            # Test 1: Create challenge
            token, challenge = create_login_challenge(
                db=db,
                supabase_user_id=str(uuid4()),
                email="challenge-test@example.com",
                password_verified=False,
            )

            assert challenge.challenge_id is not None

            print("[PASS] Challenge created")


            # Test 2: Verify stored hash
            assert challenge.challenge_hash == (
                hash_challenge_token(token)
            )

            assert challenge.challenge_hash != token

            print("[PASS] Token hash stored correctly")


            # Test 3: Retrieve challenge
            retrieved = get_login_challenge(db, token)

            assert retrieved.challenge_id == (
                challenge.challenge_id
            )

            print("[PASS] Challenge retrieved")


            # Test 4: Password verification
            mark_password_verified(db, challenge)

            assert challenge.password_verified_at is not None

            print("[PASS] Password verification recorded")


            # Test 5: Verification attempts
            increment_challenge_attempts(db, challenge)

            assert challenge.attempts == 1

            print("[PASS] Attempt counter updated")


            # Test 6: Attempt limit
            for _ in range(4):
                increment_challenge_attempts(
                    db,
                    challenge,
                )

            expect_error(token, db, 429)

            print("[PASS] Maximum attempts enforced")


            # Test 7: Challenge consumption
            token2, challenge2 = create_login_challenge(
                db=db,
                supabase_user_id=str(uuid4()),
                email="challenge-test@example.com",
            )

            consume_login_challenge(db, challenge2)

            expect_error(token2, db, 401)

            print("[PASS] Consumed challenge rejected")


            # Test 8: Expired challenge
            token3, challenge3 = create_login_challenge(
                db=db,
                supabase_user_id=str(uuid4()),
                email="challenge-test@example.com",
            )

            challenge3.expires_at = (
                utc_now() - timedelta(seconds=1)
            )

            db.flush()

            expect_error(token3, db, 401)

            print("[PASS] Expired challenge rejected")


            # Test 9: Invalid token
            expect_error(
                "invalid-challenge-token",
                db,
                401,
            )

            print("[PASS] Invalid token rejected")


            print("\nAll 9 challenge tests passed!")

        finally:

            # Remove all uncommitted test records
            db.rollback()

            print("Test transaction rolled back.")


if __name__ == "__main__":
    main()