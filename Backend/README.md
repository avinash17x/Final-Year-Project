# NutriGoa Backend (FastAPI)

FastAPI service that exposes authentication, the supported food catalogue, per-100g nutrition lookup from PostgreSQL (Supabase), and food recognition via a pluggable `ImageProcessing` boundary.

## Setup (with Supabase PostgreSQL)

1. Create and activate a Python virtual environment inside `Backend/`:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Create `Backend/.env` from `.env.example` and set:
   - `DATABASE_URL`: copy the **Session pooler** PostgreSQL URI from **Supabase Dashboard → Project Settings → Database → Connect → Session pooler** (recommended for Windows/IPv4 networks):
     `postgresql+psycopg://postgres.<PROJECT_REF>:<YOUR_DB_PASSWORD>@aws-0-<REGION>.pooler.supabase.com:5432/postgres?sslmode=require`
     *(Both `postgres://` and `postgresql://` URIs are automatically normalized to `postgresql+psycopg://` with SSL enabled and pooler prepared statements disabled when needed.)*
   - `JWT_SECRET_KEY`: set a strong random string for signing auth tokens.

3. Apply the schema (`Database/schema.sql`) and initial food catalogue (`Database/seed.sql`) either in the **Supabase SQL Editor** or with:

   ```powershell
   .\.venv\Scripts\python.exe scripts/init_supabase.py
   ```

   Remember to insert verified per-100g nutrition rows into `public.nutrition` with credible `data_source` and `source_url`.

4. Start the server for LAN device testing (accessible from Expo Go):

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

5. Verify Supabase connectivity by opening `http://localhost:8000/api/health/db`.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
