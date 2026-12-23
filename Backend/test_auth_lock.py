from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.database import engine

from app.services.auth_lock_service import (
    acquire_email_lock,
)


def main():

    email = "lock-test@example.com"

    with Session(engine) as db1, Session(engine) as db2:

        try:

            acquire_email_lock(db1, email)

            print("[PASS] First request acquired lock")

            try:

                acquire_email_lock(db2, email)

            except HTTPException as exc:

                assert exc.status_code == 409

                print("[PASS] Concurrent request blocked")

            else:

                raise AssertionError(
                    "Concurrent request was not blocked"
                )

            acquire_email_lock(
                db2,
                "different-lock-test@example.com",
            )

            print("[PASS] Different email allowed")

            db2.rollback()
            db1.rollback()

            acquire_email_lock(db2, email)

            print("[PASS] Lock released after rollback")

            print("\nAll 4 authentication lock tests passed!")

        finally:

            db1.rollback()
            db2.rollback()


if __name__ == "__main__":
    main()