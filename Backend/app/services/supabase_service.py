from urllib.parse import urlencode

from supabase import Client, create_client

from app.config import get_settings

import httpx

from fastapi import HTTPException
from supabase.lib.client_options import SyncClientOptions
from supabase_auth.errors import AuthRetryableError

supabase_http_client = httpx.Client(
    timeout=httpx.Timeout(
        60.0,
        connect=10.0,
    ),
    http2=False,
)


# --------------------------------------------------
# Supabase Client
# --------------------------------------------------


def get_supabase() -> Client:

    settings = get_settings()

    return create_client(
        settings.supabase_url,
        settings.supabase_key,
        options=SyncClientOptions(
            auto_refresh_token=False,
            persist_session=False,
            httpx_client=supabase_http_client,
        ),
    )


def get_supabase_admin() -> Client:

    settings = get_settings()

    return create_client(
        settings.supabase_url,
        settings.supabase_secret_key,
        options=SyncClientOptions(
            auto_refresh_token=False,
            persist_session=False,
            httpx_client=supabase_http_client,
        ),
    )


# --------------------------------------------------
# Password Authentication
# --------------------------------------------------


def sign_in_with_password(email: str, password: str):
    supabase = get_supabase()

    return supabase.auth.sign_in_with_password(
        {
            "email": email.strip().lower(),
            "password": password,
        }
    )


# --------------------------------------------------
# Email OTP Authentication
# --------------------------------------------------


def send_email_otp(email: str):

    supabase = get_supabase()

    try:

        return supabase.auth.sign_in_with_otp(
            {
                "email": email.strip().lower(),
                "options": {
                    "should_create_user": False,
                },
            }
        )

    except (AuthRetryableError, httpx.TimeoutException) as exc:

        raise HTTPException(
            status_code=503,
            detail=(
                "Email verification service is temporarily "
                "unavailable. Please wait before trying again."
            ),
        ) from exc


def verify_email_otp(email: str, code: str):
    supabase = get_supabase()

    return supabase.auth.verify_otp(
        {
            "email": email.strip().lower(),
            "token": code.strip(),
            "type": "email",
        }
    )


# --------------------------------------------------
# Signup Email Verification
# --------------------------------------------------


def resend_signup_otp(email: str):
    supabase = get_supabase()

    return supabase.auth.resend(
        {
            "type": "signup",
            "email": email.strip().lower(),
        }
    )


def verify_signup_otp(email: str, code: str):
    supabase = get_supabase()

    return supabase.auth.verify_otp(
        {
            "email": email.strip().lower(),
            "token": code.strip(),
            "type": "signup",
        }
    )


# --------------------------------------------------
# User and Session Management
# --------------------------------------------------


def get_supabase_user(access_token: str):
    supabase = get_supabase()

    return supabase.auth.get_user(access_token)


def refresh_supabase_session(refresh_token: str):
    supabase = get_supabase()

    return supabase.auth.refresh_session(refresh_token)


def sign_out_supabase_session(access_token: str) -> None:

    supabase = get_supabase_admin()

    supabase.auth.admin.sign_out(
        jwt=access_token,
        scope="local",
    )


def build_google_authorization_url(
    code_challenge: str,
    redirect_to: str,
) -> str:

    settings = get_settings()

    params = {
        "provider": "google",
        "redirect_to": redirect_to,
        "scopes": "openid email profile",
        "code_challenge": code_challenge,
        "code_challenge_method": "s256",
    }

    return (
        f"{settings.supabase_url.rstrip('/')}"
        f"/auth/v1/authorize?{urlencode(params)}"
    )


def exchange_google_authorization_code(
    code: str,
    code_verifier: str,
):

    supabase = get_supabase()

    return supabase.auth.exchange_code_for_session(
        {
            "auth_code": code,
            "code_verifier": code_verifier,
        }
    )
