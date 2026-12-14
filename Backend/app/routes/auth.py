from typing import Optional
from fastapi import APIRouter, Body, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.config import Settings, get_settings
from app.database import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    ClerkSyncRequest,
    SignInRequest,
    SignUpRequest,
    UserOut,
)
from app.services.auth_service import (
    authenticate_user,
    bearer_scheme,
    create_access_token,
    create_user,
    get_current_user,
    get_user_by_email,
)
from app.services.clerk_service import (
    ClerkConfigurationError,
    ClerkVerificationError,
    sync_clerk_user,
    verify_clerk_token,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def sign_up(
    payload: SignUpRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Create a new NutriGoa account and return a bearer token."""
    existing = get_user_by_email(db, payload.email)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = create_user(
        db=db,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
    )
    token = create_access_token(user, settings)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/signin", response_model=AuthResponse)
def sign_in(
    payload: SignInRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Verify user credentials and return a bearer token."""
    user = authenticate_user(db, payload.email, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(user, settings)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the currently authenticated user's profile."""
    return UserOut.model_validate(current_user)


@router.post("/clerk/sync", response_model=UserOut)
def sync_clerk_session(
    payload: Optional[ClerkSyncRequest] = Body(default=None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserOut:
    """
    Verify a Clerk RS256 bearer token (from Google, GitHub, or email sign-in)
    and sync the user record into PostgreSQL public.users.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clerk bearer token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = verify_clerk_token(credentials.credentials, settings)
    except ClerkConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ClerkVerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    hints = payload.model_dump(exclude_none=True) if payload else None
    user = sync_clerk_user(db, claims, settings, hints=hints, record_login=True)
    return UserOut.model_validate(user)
