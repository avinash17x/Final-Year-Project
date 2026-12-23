
from types import SimpleNamespace
from uuid import uuid4

from app.services.supabase_user_service import (
    resolve_profile_name,
)


EMAIL = "recovery-test@example.com"
FULL_NAME = "Recovery Test User"
REGISTRATION_ID = str(uuid4())


def create_user(app_metadata=None, user_metadata=None):
    return SimpleNamespace(
        id=uuid4(),
        email=EMAIL,
        app_metadata=app_metadata or {},
        user_metadata=user_metadata or {},
    )


def valid_metadata():
    return {
        "nutrigoa_enrollment": False,
        "nutrigoa_registration_id": REGISTRATION_ID,
        "nutrigoa_full_name": FULL_NAME,
    }


def run_case(name, user, expected, full_name=None):

    result = resolve_profile_name(
        supabase_user=user,
        full_name=full_name,
    )

    assert result == expected, (
        f"{name}: expected {expected!r}, got {result!r}"
    )

    print(f"[PASS] {name}")


def main():

    run_case(
        "Validated registration name accepted",
        create_user(),
        expected=FULL_NAME,
        full_name=FULL_NAME,
    )

    run_case(
        "Registration name takes priority over metadata",
        create_user(app_metadata=valid_metadata()),
        expected="Original Name",
        full_name="Original Name",
    )

    run_case(
        "Trusted enrollment metadata restores original name",
        create_user(app_metadata=valid_metadata()),
        expected=FULL_NAME,
    )

    run_case(
        "Missing metadata uses email fallback",
        create_user(),
        expected="recovery-test",
    )

    metadata = valid_metadata()
    metadata["nutrigoa_enrollment"] = True

    run_case(
        "Pending enrollment metadata ignored",
        create_user(app_metadata=metadata),
        expected="recovery-test",
    )

    metadata = valid_metadata()
    metadata["nutrigoa_registration_id"] = "invalid-id"

    run_case(
        "Invalid registration UUID rejected",
        create_user(app_metadata=metadata),
        expected="recovery-test",
    )

    metadata = valid_metadata()
    del metadata["nutrigoa_registration_id"]

    run_case(
        "Missing registration reference rejected",
        create_user(app_metadata=metadata),
        expected="recovery-test",
    )

    metadata = valid_metadata()
    metadata["nutrigoa_full_name"] = " "

    run_case(
        "Empty metadata name rejected",
        create_user(app_metadata=metadata),
        expected="recovery-test",
    )

    metadata = valid_metadata()
    metadata["nutrigoa_full_name"] = "A" * 101

    run_case(
        "Excessively long metadata name rejected",
        create_user(app_metadata=metadata),
        expected="recovery-test",
    )

    run_case(
        "User-controlled metadata ignored",
        create_user(user_metadata=valid_metadata()),
        expected="recovery-test",
    )

    run_case(
        "Registration name whitespace normalized",
        create_user(),
        expected=FULL_NAME,
        full_name=f"  {FULL_NAME}  ",
    )

    print("\nAll 11 profile name resolution tests passed!")


if __name__ == "__main__":
    main()
