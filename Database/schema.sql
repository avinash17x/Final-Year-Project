-- NutriGoa PostgreSQL Schema
-- Target database: nutrigoa_db (schema: public)
-- Aligned with context.md Section 7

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

CREATE TABLE IF NOT EXISTS public.nutrition (
    nutrition_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    food_id VARCHAR(10) NOT NULL UNIQUE REFERENCES public.foods(food_id) ON DELETE CASCADE,
    calories_kcal_per_100g DECIMAL(8, 2) NOT NULL CHECK (calories_kcal_per_100g >= 0),
    protein_g_per_100g DECIMAL(8, 2) NOT NULL CHECK (protein_g_per_100g >= 0),
    carbohydrates_g_per_100g DECIMAL(8, 2) NOT NULL CHECK (carbohydrates_g_per_100g >= 0),
    fat_g_per_100g DECIMAL(8, 2) NOT NULL CHECK (fat_g_per_100g >= 0),
    fibre_g_per_100g DECIMAL(8, 2) NOT NULL CHECK (fibre_g_per_100g >= 0),
    data_source TEXT,
    source_url TEXT,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_foods_model_label ON public.foods(model_label);
CREATE INDEX IF NOT EXISTS idx_foods_is_active ON public.foods(is_active);

CREATE TABLE IF NOT EXISTS public.users (
    user_id VARCHAR(36) PRIMARY KEY,
    clerk_user_id VARCHAR(128) UNIQUE,
    auth_provider VARCHAR(30) NOT NULL DEFAULT 'local',
    oauth_provider VARCHAR(50),
    username VARCHAR(100),
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT,
    avatar_url TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_login_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Idempotent column migrations for existing databases adopting Clerk / OAuth
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS clerk_user_id VARCHAR(128) UNIQUE;
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS auth_provider VARCHAR(30) NOT NULL DEFAULT 'local';
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS oauth_provider VARCHAR(50);
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS username VARCHAR(100);
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS avatar_url TEXT;
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS last_login_at TIMESTAMP;
ALTER TABLE public.users ALTER COLUMN password_hash DROP NOT NULL;

CREATE INDEX IF NOT EXISTS idx_users_email ON public.users(email);
CREATE INDEX IF NOT EXISTS idx_users_clerk_user_id ON public.users(clerk_user_id);

-- Supabase security hardening:
-- Enable Row Level Security (RLS) on all public tables so Supabase's public
-- PostgREST anon key cannot read users/password_hash or modify catalogue rows.
-- FastAPI connects directly via PostgreSQL URI (DATABASE_URL) using the
-- backend database role, keeping all inference and auth behind the API.
ALTER TABLE public.foods ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.nutrition ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;


