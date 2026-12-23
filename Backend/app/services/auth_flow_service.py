from app.services.authorized_session_service import (
    create_authorized_session,
)
from app.services.supabase_token_service import (
    verify_supabase_access_token,
)
from app.services.supabase_user_service import (
    sync_supabase_user,
)
from app.services.supabase_service import (
    sign_in_with_password,
    send_email_otp,
    verify_email_otp,
)
from app.services.supabase_enrollment_service import (
    validate_enrollment_password,
    validate_pending_enrollment_identity,
    request_enrollment_otp,
    activate_enrollment_password,
)
from app.services.supabase_identity_service import (
    get_identity_by_email,
)
from app.services.login_challenge_service import (
    create_login_challenge,
    get_login_challenge,
    hash_challenge_token,
    increment_challenge_attempts,
    consume_login_challenge,
    validate_resend_cooldown,
)
from app.services.pending_registration_service import (
    create_pending_registration,
    get_pending_registration,
    consume_pending_registration,
)
from app.services.auth_lock_service import (
    acquire_email_lock,
)
from app.schemas.auth import (
    SignUpRequest,
    SignInRequest,
    RegistrationResponse,
    LoginChallengeResponse,
    LoginVerifyRequest,
    LoginResendRequest,
    AuthResponse,
    UserOut,
)

from app.models.auth import LoginChallenge
from sqlalchemy.orm import Session
from sqlalchemy import select
from fastapi import HTTPException
import logging

logger = logging.getLogger(__name__)


def register_user(
    db: Session,
    payload: SignUpRequest,
) -> RegistrationResponse:

    email = payload.email.strip().lower()

    validate_enrollment_password(payload.password)

    acquire_email_lock(db, email)

    identity = get_identity_by_email(db, email)

    if identity is not None:
        validate_pending_enrollment_identity(
            db=db,
            identity=identity,
        )

    token, registration = create_pending_registration(
        db=db,
        full_name=payload.full_name,
        email=email,
    )

    db.commit()

    return RegistrationResponse(
        success=True,
        email=email,
        registration_token=token,
        verification_required=True,
        expires_in_seconds=86400,
        message=(
            "Registration initiated. Sign in to verify "
            "your email and establish your password."
        ),
    )


def begin_login(
    db: Session,
    payload: SignInRequest,
) -> LoginChallengeResponse:

    email = payload.email.strip().lower()

    acquire_email_lock(db, email)

    identity = get_identity_by_email(db, email)

    # FIRST LOGIN / ACCOUNT ENROLLMENT

    if payload.registration_token:

        validate_enrollment_password(payload.password)

        registration = get_pending_registration(
            db=db,
            registration_token=payload.registration_token,
            email=email,
        )

        identity = request_enrollment_otp(
            db=db,
            email=email,
        )

        token, challenge = create_login_challenge(
            db=db,
            supabase_user_id=str(identity.user_id),
            email=email,
            password_verified=False,
            registration_id=registration.registration_id,
        )

        db.commit()

        return LoginChallengeResponse(
            challenge_token=token,
            email=email,
            otp_required=True,
            is_first_login=True,
            expires_in_seconds=300,
            message="Verification code sent to your email.",
        )

    # EXISTING ACCOUNT LOGIN

    if (
        identity is None
        or not identity.email_verified
        or not identity.has_password
        or identity.is_nutrigoa_enrollment
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    try:

        response = sign_in_with_password(
            email=email,
            password=payload.password,
        )

    except Exception:

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    if (
        response.user is None
        or response.session is None
        or str(response.user.id) != str(identity.user_id)
    ):
        raise HTTPException(
            status_code=401,
            detail="Authentication failed.",
        )

    # Do not return the password-only session.

    send_email_otp(email)

    token, challenge = create_login_challenge(
        db=db,
        supabase_user_id=str(identity.user_id),
        email=email,
        password_verified=True,
    )

    db.commit()

    return LoginChallengeResponse(
        challenge_token=token,
        email=email,
        otp_required=True,
        is_first_login=False,
        expires_in_seconds=300,
        message="Verification code sent to your email.",
    )


def complete_login(
    db: Session,
    payload: LoginVerifyRequest,
) -> AuthResponse:

    # Locate the challenge email
    email = db.scalar(
        select(LoginChallenge.email).where(
            LoginChallenge.challenge_hash
            == hash_challenge_token(payload.challenge_token)
        )
    )

    if email is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid login challenge.",
        )

    # Prevent concurrent authentication requests
    acquire_email_lock(db, email)

    challenge = get_login_challenge(
        db,
        payload.challenge_token,
    )

    expected_user_id = str(challenge.supabase_user_id)

    registration = None
    full_name = None

    # Validate first-login registration
    if challenge.registration_id is not None:

        if not payload.registration_token:
            raise HTTPException(
                status_code=401,
                detail="Registration token required.",
            )

        registration = get_pending_registration(
            db=db,
            registration_token=payload.registration_token,
            email=email,
        )

        if registration.registration_id != challenge.registration_id:
            raise HTTPException(
                status_code=401,
                detail="Registration mismatch.",
            )

        validate_enrollment_password(payload.password)

        full_name = registration.full_name

    else:

        if challenge.password_verified_at is None:
            raise HTTPException(
                status_code=401,
                detail="Password verification required.",
            )

    # Count verification attempts
    increment_challenge_attempts(
        db,
        challenge,
    )

    try:
        # FIRST LOGIN
        if registration is not None:

            _, enrollment_response = activate_enrollment_password(
                db=db,
                email=email,
                code=payload.code,
                password=payload.password,
                expected_user_id=expected_user_id,
                registration_id=registration.registration_id,
                full_name=registration.full_name,
            )

            password_response = sign_in_with_password(
                email=email,
                password=payload.password,
            )

            if (
                password_response.user is None
                or password_response.session is None
                or str(password_response.user.id) != expected_user_id
            ):
                raise ValueError("Password activation not confirmed.")

            # Use the fresh session after successful OTP
            # verification and password activation.
            response = password_response

        # SUBSEQUENT LOGIN
        else:

            password_response = sign_in_with_password(
                email=email,
                password=payload.password,
            )

            if (
                password_response.user is None
                or password_response.session is None
                or str(password_response.user.id) != expected_user_id
            ):
                raise ValueError("Password verification failed.")

            response = verify_email_otp(
                email=email,
                code=payload.code,
            )

        # Validate Supabase authentication response
        if (
            response.user is None
            or response.session is None
            or str(response.user.id) != expected_user_id
        ):
            raise ValueError("Identity verification failed.")

        verified = verify_supabase_access_token(response.session.access_token)

        if (
            str(verified.supabase_user_id) != expected_user_id
            or verified.email != email
        ):
            raise ValueError("Session identity mismatch.")

    except Exception as exc:

        logger.error(
            "Login verification failed: type=%s, status=%s",
            type(exc).__name__,
            getattr(exc, "status_code", None),
        )

        db.commit()

        raise HTTPException(
            status_code=401, detail="Authentication could not be completed."
        ) from None

    # Synchronize user profile
    user = sync_supabase_user(
        db=db,
        supabase_user=response.user,
        full_name=full_name,
        commit=False,
    )

    # Authorize the authenticated session
    create_authorized_session(
        db=db,
        session_id=verified.session_id,
        user_id=user.user_id,
        auth_method="password_otp",
    )

    # Prevent challenge reuse
    consume_login_challenge(
        db,
        challenge,
    )

    if registration is not None:

        consume_pending_registration(
            db,
            registration,
        )

    db.flush()

    result = AuthResponse(
        access_token=response.session.access_token,
        refresh_token=response.session.refresh_token,
        expires_in=response.session.expires_in,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )

    db.commit()

    return result


def resend_login_otp(
    db: Session,
    payload: LoginResendRequest,
) -> LoginChallengeResponse:

    email = db.scalar(
        select(LoginChallenge.email).where(
            LoginChallenge.challenge_hash
            == hash_challenge_token(
                payload.challenge_token
            )
        )
    )

    if email is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid login challenge.",
        )

    acquire_email_lock(db, email)

    challenge = get_login_challenge(
        db=db,
        challenge_token=payload.challenge_token,
    )

    validate_resend_cooldown(challenge)

    is_first_login = (
        challenge.registration_id is not None
    )

    if (
        not is_first_login
        and challenge.password_verified_at is None
    ):
        raise HTTPException(
            status_code=401,
            detail="Password verification required.",
        )

    identity = get_identity_by_email(db, email)

    if (
        identity is None
        or str(identity.user_id)
        != str(challenge.supabase_user_id)
    ):
        raise HTTPException(
            status_code=401,
            detail="Account identity has changed.",
        )

    if is_first_login:
        validate_pending_enrollment_identity(
            db=db,
            identity=identity,
        )

    elif (
        not identity.email_verified
        or not identity.has_password
        or identity.is_nutrigoa_enrollment
    ):
        raise HTTPException(
            status_code=401,
            detail="Account is not eligible for login.",
        )

    # Send a new OTP.
    send_email_otp(email)

    # Create replacement challenge.
    new_token, new_challenge = create_login_challenge(
        db=db,
        supabase_user_id=str(
            challenge.supabase_user_id
        ),
        email=email,
        password_verified=(
            challenge.password_verified_at is not None
        ),
        registration_id=challenge.registration_id,
    )

    # Preserve existing security restrictions.
    new_challenge.attempts = challenge.attempts
    new_challenge.max_attempts = challenge.max_attempts
    new_challenge.password_verified_at = (
        challenge.password_verified_at
    )

    # Invalidate the old challenge.
    consume_login_challenge(
        db=db,
        challenge=challenge,
    )

    db.commit()

    return LoginChallengeResponse(
        challenge_token=new_token,
        email=email,
        otp_required=True,
        is_first_login=is_first_login,
        expires_in_seconds=300,
        message="A new verification code has been sent.",
    )
