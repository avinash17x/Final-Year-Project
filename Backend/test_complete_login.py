from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.database import engine

from app.models.auth import (
    LoginChallenge,
    PendingRegistration,
)

from app.schemas.auth import LoginVerifyRequest

from app.services.auth_flow_service import complete_login

from app.services.login_challenge_service import (
    create_login_challenge,
)

from app.services.pending_registration_service import (
    create_pending_registration,
)


def expect_error(function, status_code):

    try:
        function()

    except HTTPException as exc:
        assert exc.status_code == status_code
        return

    raise AssertionError("Expected authentication error was not raised.")


def main():

    email = f"login-test-{uuid4().hex}@example.com"

    password = "TestPassword123"

    user_id = uuid4()

    target = "app.services.auth_flow_service"

    with Session(engine) as db:

        try:

            # TEST 1: Invalid challenge

            expect_error(
                lambda: complete_login(
                    db,
                    LoginVerifyRequest(
                        challenge_token="x" * 43,
                        code="123456",
                        password=password,
                    ),
                ),
                401,
            )

            db.rollback()

            print("[PASS] Invalid challenge rejected")

            # Create two independent registrations

            registration_token, registration = create_pending_registration(
                db,
                "Test User",
                email,
            )

            other_token, _ = create_pending_registration(
                db,
                "Other Test User",
                email,
            )

            challenge_token, challenge = create_login_challenge(
                db=db,
                supabase_user_id=str(user_id),
                email=email,
                registration_id=registration.registration_id,
            )

            db.commit()

            # TEST 2: Missing registration token

            expect_error(
                lambda: complete_login(
                    db,
                    LoginVerifyRequest(
                        challenge_token=challenge_token,
                        code="123456",
                        password=password,
                    ),
                ),
                401,
            )

            db.rollback()

            print("[PASS] Missing registration token rejected")

            # TEST 3: Mismatched registration token

            expect_error(
                lambda: complete_login(
                    db,
                    LoginVerifyRequest(
                        challenge_token=challenge_token,
                        code="123456",
                        password=password,
                        registration_token=other_token,
                    ),
                ),
                401,
            )

            db.rollback()

            print("[PASS] Mismatched registration token rejected")

            # TEST 4: Invalid first-login OTP

            with patch(
                f"{target}.activate_enrollment_password",
                side_effect=HTTPException(
                    status_code=401,
                    detail="Invalid OTP",
                ),
            ) as activation:

                expect_error(
                    lambda: complete_login(
                        db,
                        LoginVerifyRequest(
                            challenge_token=challenge_token,
                            code="123456",
                            password=password,
                            registration_token=registration_token,
                        ),
                    ),
                    401,
                )

                activation.assert_called_once()

            db.refresh(challenge)

            assert challenge.attempts == 1
            assert challenge.consumed_at is None

            print("[PASS] Invalid first-login OTP rejected")
            print("[PASS] Failed verification attempt persisted")

            # Create normal login challenge

            normal_token, normal_challenge = create_login_challenge(
                db=db,
                supabase_user_id=str(user_id),
                email=email,
                password_verified=True,
            )

            db.commit()

            # TEST 6: Incorrect password

            with patch(
                f"{target}.sign_in_with_password",
                side_effect=RuntimeError("Invalid password"),
            ), patch(f"{target}.verify_email_otp") as otp:

                expect_error(
                    lambda: complete_login(
                        db,
                        LoginVerifyRequest(
                            challenge_token=normal_token,
                            code="123456",
                            password="WrongPassword123",
                        ),
                    ),
                    401,
                )

                otp.assert_not_called()

            print("[PASS] Incorrect password rejected before OTP")

            # TEST 7: Invalid OTP after correct password

            mock_response = SimpleNamespace(
                user=SimpleNamespace(id=str(user_id)),
                session=SimpleNamespace(),
            )

            with patch(
                f"{target}.sign_in_with_password",
                return_value=mock_response,
            ), patch(
                f"{target}.verify_email_otp",
                side_effect=RuntimeError("Invalid OTP"),
            ):

                expect_error(
                    lambda: complete_login(
                        db,
                        LoginVerifyRequest(
                            challenge_token=normal_token,
                            code="123456",
                            password=password,
                        ),
                    ),
                    401,
                )

            db.refresh(normal_challenge)

            assert normal_challenge.attempts == 2
            assert normal_challenge.consumed_at is None

            print("[PASS] Invalid OTP rejected after correct password")

            print("\nAll 7 login security tests passed!")

        finally:

            db.rollback()

            db.execute(delete(LoginChallenge).where(LoginChallenge.email == email))

            db.execute(
                delete(PendingRegistration).where(PendingRegistration.email == email)
            )

            db.commit()

            print("Temporary authentication records cleaned up.")


if __name__ == "__main__":
    main()
