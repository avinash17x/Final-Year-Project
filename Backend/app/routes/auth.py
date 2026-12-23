from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db

from app.models.user import User

from app.schemas.auth import (
    SignUpRequest,
    SignInRequest,
    LoginVerifyRequest,
    LoginResendRequest,
    RefreshTokenRequest,
    RegistrationResponse,
    LoginChallengeResponse,
    AuthResponse,
    UserOut,
    GoogleOAuthStartResponse,
    GoogleOAuthExchangeRequest,
)

from app.services.google_auth_service import (
    start_google_auth,
    complete_google_auth,
)

from app.services.session_service import (
    refresh_user_session,
)

from app.services.auth_flow_service import (
    register_user,
    begin_login,
    complete_login,
    resend_login_otp,
)

from app.services.auth_service import (
    get_current_user,
)


from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)

from app.schemas.auth import LogoutResponse

from app.services.session_service import (
    logout_user_session,
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)


# REGISTER USER


@router.post(
    "/signup",
    response_model=RegistrationResponse,
    status_code=201,
)
def signup(
    payload: SignUpRequest,
    db: Session = Depends(get_db),
):
    try:
        return register_user(db, payload)

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


# BEGIN LOGIN


@router.post(
    "/login",
    response_model=LoginChallengeResponse,
)
def login(
    payload: SignInRequest,
    db: Session = Depends(get_db),
):
    try:
        return begin_login(db, payload)

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


# VERIFY LOGIN OTP


@router.post(
    "/login/verify",
    response_model=AuthResponse,
)
def verify_login(
    payload: LoginVerifyRequest,
    db: Session = Depends(get_db),
):
    try:
        return complete_login(db, payload)

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


@router.post(
    "/login/resend",
    response_model=LoginChallengeResponse,
)
def resend_login(
    payload: LoginResendRequest,
    db: Session = Depends(get_db),
) -> LoginChallengeResponse:

    try:
        return resend_login_otp(
            db=db,
            payload=payload,
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


@router.post(
    "/refresh",
    response_model=AuthResponse,
)
def refresh_session(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db),
) -> AuthResponse:

    try:
        return refresh_user_session(
            db=db,
            payload=payload,
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


@router.post(
    "/logout",
    response_model=LogoutResponse,
)
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        HTTPBearer(auto_error=False)
    ),
    db: Session = Depends(get_db),
) -> LogoutResponse:

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
            headers={
                "WWW-Authenticate": "Bearer",
            },
        )

    try:

        return logout_user_session(
            db=db,
            access_token=credentials.credentials,
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise

# GET AUTHENTICATED USER


@router.get(
    "/me",
    response_model=UserOut,
)
def me(
    current_user: User = Depends(get_current_user),
):
    return current_user


# --------------------------------------------------
# Start Google Authentication
# --------------------------------------------------


@router.post(
    "/google/start",
    response_model=GoogleOAuthStartResponse,
)
def google_start(
    db: Session = Depends(get_db),
):

    try:

        return start_google_auth(db)

    except HTTPException:

        db.rollback()
        raise

    except Exception:

        db.rollback()
        raise


# --------------------------------------------------
# Complete Google Authentication
# --------------------------------------------------


@router.post(
    "/google/exchange",
    response_model=AuthResponse,
)
def google_exchange(
    payload: GoogleOAuthExchangeRequest,
    db: Session = Depends(get_db),
):

    try:

        return complete_google_auth(
            db=db,
            payload=payload,
        )

    except HTTPException:

        db.rollback()
        raise

    except Exception:

        db.rollback()
        raise
