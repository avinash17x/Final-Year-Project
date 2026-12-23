
-- ============================================================
-- NutriGoa PostgreSQL Database Schema
-- Database: Supabase PostgreSQL
-- Authentication: Supabase Auth + FastAPI
-- ============================================================

BEGIN;

-- ============================================================
-- 1. FOOD CATALOGUE
-- ============================================================

CREATE TABLE IF NOT EXISTS public.foods (
    food_id VARCHAR(10) PRIMARY KEY,
    food_name VARCHAR(100) NOT NULL,
    model_label VARCHAR(100) NOT NULL UNIQUE,
    category VARCHAR(50) NOT NULL,
    description TEXT,
    preparation_description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_foods_model_label
    ON public.foods(model_label);

CREATE INDEX IF NOT EXISTS idx_foods_is_active
    ON public.foods(is_active);


-- ============================================================
-- 2. NUTRITION INFORMATION
-- ============================================================

CREATE TABLE IF NOT EXISTS public.nutrition (
    nutrition_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    food_id VARCHAR(10) NOT NULL UNIQUE
        REFERENCES public.foods(food_id) ON DELETE CASCADE,

    calories_kcal_per_100g DECIMAL(8, 2) NOT NULL
        CHECK (calories_kcal_per_100g >= 0),

    protein_g_per_100g DECIMAL(8, 2) NOT NULL
        CHECK (protein_g_per_100g >= 0),

    carbohydrates_g_per_100g DECIMAL(8, 2) NOT NULL
        CHECK (carbohydrates_g_per_100g >= 0),

    fat_g_per_100g DECIMAL(8, 2) NOT NULL
        CHECK (fat_g_per_100g >= 0),

    fibre_g_per_100g DECIMAL(8, 2) NOT NULL
        CHECK (fibre_g_per_100g >= 0),

    data_source TEXT,
    source_url TEXT,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- ============================================================
-- 3. APPLICATION USER PROFILES
-- ============================================================

CREATE TABLE IF NOT EXISTS public.users (
    user_id VARCHAR(36) PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    supabase_user_id VARCHAR(36),
    clerk_user_id VARCHAR(128),
    auth_provider VARCHAR(30) NOT NULL DEFAULT 'local',
    oauth_provider VARCHAR(50),
    username VARCHAR(100),
    avatar_url TEXT,
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    email_verified_at TIMESTAMP,
    last_login_at TIMESTAMP
);

-- Compatibility migrations for existing databases

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS supabase_user_id VARCHAR(36);

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS clerk_user_id VARCHAR(128);

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS auth_provider VARCHAR(30)
    NOT NULL DEFAULT 'local';

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS oauth_provider VARCHAR(50);

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS username VARCHAR(100);

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS avatar_url TEXT;

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS email_verified BOOLEAN
    NOT NULL DEFAULT FALSE;

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS email_verified_at TIMESTAMP;

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS last_login_at TIMESTAMP;

ALTER TABLE public.users
    ALTER COLUMN password_hash DROP NOT NULL;

CREATE INDEX IF NOT EXISTS idx_users_email
    ON public.users(email);

CREATE UNIQUE INDEX IF NOT EXISTS idx_users_supabase_user_id
    ON public.users(supabase_user_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_users_clerk_user_id
    ON public.users(clerk_user_id);


-- ============================================================
-- 4. PRIVATE AUTHENTICATION SCHEMA
-- ============================================================

CREATE SCHEMA IF NOT EXISTS nutrigoa_auth;


-- ============================================================
-- 5. PENDING REGISTRATIONS
-- ============================================================

CREATE TABLE IF NOT EXISTS nutrigoa_auth.pending_registrations (
    registration_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    registration_hash TEXT NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,

    CONSTRAINT valid_registration_expiry
        CHECK (expires_at > created_at)
);

CREATE INDEX IF NOT EXISTS idx_pending_registrations_email
    ON nutrigoa_auth.pending_registrations(email);

CREATE INDEX IF NOT EXISTS idx_pending_registrations_expires_at
    ON nutrigoa_auth.pending_registrations(expires_at);


-- ============================================================
-- 6. LOGIN CHALLENGES
-- ============================================================

CREATE TABLE IF NOT EXISTS nutrigoa_auth.login_challenges (
    challenge_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    challenge_hash TEXT NOT NULL UNIQUE,
    supabase_user_id UUID NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_verified_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 5,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,

    registration_id UUID
        REFERENCES nutrigoa_auth.pending_registrations(registration_id),

    CONSTRAINT valid_attempts CHECK (
        attempts >= 0
        AND max_attempts > 0
        AND attempts <= max_attempts
    )
);

ALTER TABLE nutrigoa_auth.login_challenges
    ADD COLUMN IF NOT EXISTS registration_id UUID
    REFERENCES nutrigoa_auth.pending_registrations(registration_id);

CREATE INDEX IF NOT EXISTS idx_login_challenges_email
    ON nutrigoa_auth.login_challenges(email);

CREATE INDEX IF NOT EXISTS idx_login_challenges_expires_at
    ON nutrigoa_auth.login_challenges(expires_at);


-- ============================================================
-- 7. AUTHORIZED SESSIONS
-- ============================================================

CREATE TABLE IF NOT EXISTS nutrigoa_auth.authorized_sessions (
    session_id UUID PRIMARY KEY,

    user_id VARCHAR(36) NOT NULL
        REFERENCES public.users(user_id) ON DELETE CASCADE,

    auth_method VARCHAR(30) NOT NULL,
    verified_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,

    CONSTRAINT valid_auth_method CHECK (
        auth_method IN ('password_otp', 'google', 'github')
    )
);

CREATE INDEX IF NOT EXISTS idx_authorized_sessions_user_id
    ON nutrigoa_auth.authorized_sessions(user_id);


-- ============================================================
-- 8. GOOGLE OAUTH TRANSACTIONS
-- ============================================================

CREATE TABLE IF NOT EXISTS nutrigoa_auth.oauth_transactions (
    transaction_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_hash TEXT NOT NULL UNIQUE,
    code_verifier TEXT NOT NULL,
    provider VARCHAR(30) NOT NULL DEFAULT 'google',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,

    CONSTRAINT valid_oauth_provider
        CHECK (provider IN ('google')),

    CONSTRAINT valid_oauth_expiry
        CHECK (expires_at > created_at)
);

CREATE INDEX IF NOT EXISTS idx_oauth_transactions_expires_at
    ON nutrigoa_auth.oauth_transactions(expires_at);


-- ============================================================
-- 9. ROW LEVEL SECURITY
-- ============================================================

ALTER TABLE public.foods ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.nutrition ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;

ALTER TABLE nutrigoa_auth.pending_registrations
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE nutrigoa_auth.login_challenges
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE nutrigoa_auth.authorized_sessions
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE nutrigoa_auth.oauth_transactions
    ENABLE ROW LEVEL SECURITY;


-- ============================================================
-- 10. ACCESS CONTROL
-- ============================================================

-- Application profiles must be accessed through FastAPI.

REVOKE ALL ON TABLE public.users
    FROM PUBLIC, anon, authenticated;

-- Authentication internals must not be exposed to clients.

REVOKE ALL ON SCHEMA nutrigoa_auth
    FROM PUBLIC, anon, authenticated;

REVOKE ALL ON ALL TABLES IN SCHEMA nutrigoa_auth
    FROM PUBLIC, anon, authenticated;

COMMIT;
