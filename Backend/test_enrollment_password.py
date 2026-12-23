from fastapi import HTTPException

from app.services.supabase_enrollment_service import (
    validate_enrollment_password,
)


def expect_invalid(password):

    try:
        validate_enrollment_password(password)

    except HTTPException as exc:
        assert exc.status_code == 422
        return

    raise AssertionError(
        "Invalid password was accepted."
    )


validate_enrollment_password("TestPassword123")
print("[PASS] Valid password accepted")

expect_invalid("abc123")
print("[PASS] Short password rejected")

expect_invalid("PasswordOnly")
print("[PASS] Password without numbers rejected")

expect_invalid("123456789")
print("[PASS] Password without letters rejected")

expect_invalid("A1" * 65)
print("[PASS] Excessively long password rejected")

print("\nAll 5 password validation tests passed!")