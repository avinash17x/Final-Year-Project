# NutriGoa — Project Context and Implementation Brief

This file is the working source of truth for product intent, technical architecture, scope, integration, current status, and completion criteria. It is written to give a coding assistant such as Antigravity the full context needed to continue development. Update it whenever the team confirms a decision or implementation state changes. Treat unconfirmed details as open questions, not facts.

## 1. Project summary

**Name:** NutriGoa  
**Product:** Mobile-first food recognition and nutrition analysis app.  
**Goal:** A user takes or selects a food photo. The system identifies a supported dish, looks up its nutrition record, and displays nutrition per 100 grams.  
**Primary motivation:** Make nutrition information easier to find for everyday and regional foods, including Goan dishes.  
**Initial scope:** Around eight foods. This is a demonstrator and foundation that can expand later.

The planned end-to-end flow is: open the app → capture or choose a food image → preview and submit → backend invokes image recognition → model returns canonical food label and confidence → backend fetches the matching food and nutrition records from PostgreSQL → app displays the dish, confidence, and per-100g nutrition.

Out of scope for the first version: scan history, permanent image storage, portion-size estimation, dietary diagnosis or advice, and unrelated social features. (User sign-up / sign-in authentication was added by explicit product decision while keeping guest browsing and scanning optional.)

## 2. Product requirements

The app must:

1. Offer camera capture and gallery selection.
2. Preview the chosen image and allow the user to replace it.
3. Show a clear processing state while recognition is underway.
4. Display a recognized food name and real confidence when the backend provides it.
5. Display calories, protein, carbohydrates, fat and fibre per 100 g.
6. Communicate unsupported food, low confidence, missing data and connectivity errors in understandable language.
7. Make mock/demo content visibly different from real recognition and sourced nutrition.
8. Keep food identifiers consistent across the model, backend, database and app.

The app is not a medical or dietary recommendation tool. Do not imply certainty for a low-confidence model prediction. Do not present placeholder nutrition numbers as verified values.

## 3. Repository and current implementation status

The repository is a Git repository (`dev`, `main`, and `feature/*` branches) with four component folders: `Backend`, `Database`, `Frontend`, and `ImageProcessing` (`ImageProcessing` currently contains only `.gitkeep`).

Current Database files:

- `Database/schema.sql`: PostgreSQL schema for `public.foods`, `public.nutrition`, `public.users` (`clerk_user_id`, `auth_provider`, `oauth_provider`, `username`, nullable `password_hash`, `avatar_url`, `email_verified`, `email_verified_at`, `last_login_at`, plus idempotent `ALTER TABLE` statements), and `public.email_otps` (hashed 6-digit OTPs with expiry, max attempts, and `consumed_at`) with primary/foreign keys, `UNIQUE (food_id)` on `nutrition`, `UNIQUE (email)` on `users`, non-negative `CHECK` constraints, and Supabase Row Level Security (`ENABLE ROW LEVEL SECURITY`) enabled on all four public tables.
- `Database/seed.sql`: inserts the proposed 8 `foods` entries (`FOOD001`–`FOOD008`) with `ON CONFLICT DO NOTHING` and includes a documented template for verified `nutrition` inserts (illustrative numbers are not seeded as verified data).

Current Backend files:

- `Backend/app/main.py`, `Backend/app/config.py`, `Backend/app/database.py`: FastAPI entrypoint, CORS middleware, SQLAlchemy engine/session setup (with Supabase PostgreSQL URL normalization to `postgresql+psycopg://`, automatic `sslmode=require`, and `prepare_threshold=None` for Supavisor poolers), and `SQLAlchemyError` -> `503` error handler.
- `Backend/app/models/` (`food.py`, `user.py`) & `Backend/app/schemas/` (`food.py`, `auth.py`): SQLAlchemy models and Pydantic schemas matching `Database/schema.sql` and the API contract.
- `Backend/app/routes/`: `health.py` (`GET /`, `GET /api/health/db`), `auth.py` (`POST /api/auth/signup`, `POST /api/auth/signin`, `POST /api/auth/clerk/sync`, `POST /api/auth/otp/request`, `POST /api/auth/otp/verify`, `GET /api/auth/me`), `foods.py` (`GET /api/foods`, `GET /api/foods/{food_id}`, `GET /api/foods/{food_id}/nutrition`), and `recognize.py` (`POST /api/food/recognize`).
- `Backend/app/services/`: `image_validator.py` (in-memory MIME, size, and JPEG/PNG/WebP magic-byte validation without storing photos), `auth_service.py` (PBKDF2-HMAC-SHA256 password hashing + HS256 JWT bearer tokens + RS256 Clerk delegation), `clerk_service.py` (Clerk JWKS RS256 verification and `public.users` upsert/sync), `otp_service.py` (HMAC-SHA256 hashed 6-digit email OTP generation, cooldown, max-attempt lockout, expiry, and SMTP/console delivery), `food_service.py`, and `predictor.py` (pluggable ML boundary supporting `unavailable` default, `module` for `ImageProcessing.prediction`, `http`, and explicit `dev_stub`).
- `Backend/scripts/init_supabase.py`: helper script to apply `Database/schema.sql` and `Database/seed.sql` to the configured Supabase PostgreSQL `DATABASE_URL`.
- `Backend/tests/`: `pytest` suite (`22` tests in `test_api.py`, `test_auth.py`, `test_clerk_auth.py`, `test_otp_auth.py`, and `test_supabase_config.py` using SQLite in-memory DB and mocked predictors/JWKS/SMTP) covering health, Supabase URL/pooler config, DB health check, local auth + Clerk RS256 sync/me + Email OTP request/verify/cooldown/lockout/expiry, active foods filtering, nutrition lookup, recognition, low-confidence nutrition hiding, unknown/unmapped labels, unavailable/failed ML predictor, image validation, and DB error handling.
- `Backend/package.json` (`npm run dev`, `npm start`, `npm test`, `npm run db:init`), `Backend/requirements.txt`, `Backend/.env.example`, `Backend/README.md`.

Current Frontend files:

- `Frontend/App.js`: root Expo shell managing bottom tabs (`Home`, `Scan`, `Foods`, `Profile`), Demo vs Live API state, and the nutrition `ResultModal`.
- `Frontend/app.json` and `Frontend/babel.config.js`: Expo SDK 54 configuration (`scheme: "nutrigoa"` for OAuth redirects, `userInterfaceStyle: "automatic"` for light/dark themes, camera/photo permission strings) and Babel config.
- `Frontend/package.json`: Expo SDK 54, React 19.1, React Native 0.81.4, `@clerk/expo`, `expo-secure-store`, `expo-auth-session`, `expo-crypto`, `expo-web-browser`, `expo-image-picker`, `react-native-safe-area-context`, `react-native-svg`, `lucide-react-native`, and `@react-native-async-storage/async-storage`.
- `Frontend/src/theme/`: `colors.js`, `typography.js`, `ThemeContext.js` implementing Light and Dark themes with the core palette (`#245C45` deep leafy green, `#DDE9DF` soft sage, `#FAF7F0` warm cream, `#D98268` muted coral, `#27312C` charcoal) and minimal-animation / reduced-motion support.
- `Frontend/src/components/`: `AccountAvatar.js` (header/profile user avatar displaying profile image `avatar_url` with initial fallback), `BrandMark.js`, `BotanicalLoader.js` (rotating dual-arc botanical ring with breathing leaf core), `ClerkAuthContext.js` (conditional ClerkProvider + `useSSO` Google/GitHub OAuth + email/code bridge + automatic backend DB user sync), `FoodIllustration.js` (custom vector SVG dish art replacing emoji placeholders), `NutritionCard.js`, `BottomTabBar.js`, and `Motion.js`.
- `Frontend/src/screens/`: `HomeScreen.js`, `ScanScreen.js`, `FoodsScreen.js`, `ResultModal.js`, `ProfileScreen.js`, and `AuthModal.js` (Google, GitHub + Email OTP verification, passwordless Email OTP, and Password Sign In / Sign Up).
- `Frontend/src/data/foods.js`, `Frontend/src/services/api.js`, & `Frontend/src/services/auth.js`: 8-dish illustrative catalogue (`FOOD001`–`FOOD008`), FastAPI client integration (`/`, `/api/foods`, `/api/foods/{food_id}/nutrition`, `/api/food/recognize`), and Clerk + local/Demo auth client.
- `Frontend/.env.example`: template for `EXPO_PUBLIC_CLERK_PUBLISHABLE_KEY`.
- `Frontend/nutrigoa-mobile-mockup.svg` & `Frontend/nutrigoa-dashboard-mockup.svg`: visual design mockups.

In Demo Mode (default while Backend/Database/ImageProcessing are empty), the UI displays visible `DEMO MODE · ILLUSTRATIVE DATA` badges, marks confidence as unavailable (`Unavailable (Demo Mode)`), and lets testers preview matched, low-confidence, or unsupported outcomes using local placeholder figures. Switching to Live API Mode in the Profile screen connects to the FastAPI backend URL once implemented.

Node `v26.15.0` and npm `11.21.3` are installed via `fnm`, Frontend dependencies are installed (`Frontend/package.json`), and an offline Metro web export (`npx expo export --platform web`) bundled cleanly (2,839 modules). Do not claim physical device/emulator Expo Go runtime verification or live Clerk Google/GitHub OAuth verification until keys are configured and tested on a device/emulator.

## 4. Confirmed decisions and provisional assumptions

Confirmed in the project brief:

- Mobile-first client using React Native and Expo, JavaScript initially.
- Python/FastAPI backend.
- PostgreSQL database.
- ML/image-processing component owned by the image-processing workstream.
- Nutrition values stored and displayed per 100 g.
- One defined preparation variant per food in the initial database.
- Frontend may use mock data during development, clearly marked.
- Optional Sign In / Sign Up authentication via Clerk (Google, GitHub, and email/password) or local email/password (`POST /api/auth/signup`, `POST /api/auth/signin`, `POST /api/auth/clerk/sync`, `GET /api/auth/me`); no scan history, image storage management or portion estimation in the initial scope.

Provisional or still to be agreed:

- Exact supported food list and preparation represented by each item.
- Stable food IDs and canonical model labels.
- TensorFlow versus PyTorch and model architecture.
- Confidence threshold and unknown-food behavior.
- Final endpoint request/response schemas and error formats.
- Credible nutrition sources, values and citation policy.
- Camera/navigation library details and final design assets.
- Hosting/deployment target and production API URL.

Do not silently decide provisional items in a way that causes incompatibility. Record any working assumption in code and update this file when the team confirms it.

## 5. Initial food catalogue (proposed)

The brief proposes the following eight entries. Confirm these with the database and image-processing teams. A preparation description must define what each record means; for example, prepared Poha rather than dry flattened rice.

| Food ID | Display name | Canonical model label | Proposed category |
|---|---|---|---|
| FOOD001 | Poha | poha | Breakfast |
| FOOD002 | Upma | upma | Breakfast |
| FOOD003 | Idli | idli | Breakfast |
| FOOD004 | Dosa | dosa | Breakfast |
| FOOD005 | Rice | rice | Staple |
| FOOD006 | Chapati | chapati | Staple |
| FOOD007 | Goan Fish Curry | goan_fish_curry | Goan |
| FOOD008 | Sol Kadhi | sol_kadhi | Goan |

Model labels are stable integration identifiers, not the preferred user-facing labels. Do not claim the provisional catalogue is final until the team agrees.

## 6. Architecture and technology

Target architecture:

    Expo React Native app
          | image upload and JSON
          v
       FastAPI backend
          | calls prediction service
          v
       ML image processing
          | label and confidence
          v
       FastAPI lookup
          | reads food and nutrition
          v
       PostgreSQL
          | structured response
          v
       Mobile result screen

The mobile app talks to the backend. It must not connect directly to PostgreSQL or call the model directly. Keep model inference behind a backend/service boundary.

Planned stack:

- Mobile: React Native, Expo, JavaScript, Expo Image Picker and/or Expo Camera. React Navigation or Expo Router may be introduced as the screen flow grows. Lucide React Native is an optional icon set.
- Backend: Python, FastAPI, Uvicorn, SQLAlchemy, Psycopg.
- Database: PostgreSQL on Supabase (`public` schema; `foods`, `nutrition`, and `users` tables).
- ML: Python, OpenCV for preprocessing as needed, TensorFlow or PyTorch pending team decision.
- Tools: VS Code, Git/GitHub, Postman, Android phone with Expo Go; Android Studio and Docker are optional.
- Windows Node is intended to be managed with FNM.

The current package manifest uses the Expo SDK 54 family, Expo Image Picker 17 family, React 19.1 and React Native 0.81.4. Check Expo version compatibility when installing or updating; keep Expo, React and React Native versions aligned.

## 7. Database design

Proposed database: nutrigoa_db. Proposed schema: public. Two primary tables:

### foods

| Field | Type | Purpose |
|---|---|---|
| food_id | VARCHAR(10) | Primary key, stable identifier |
| food_name | VARCHAR(100) | Display name |
| model_label | VARCHAR(100) | Canonical model label |
| category | VARCHAR(50) | Food grouping |
| description | TEXT | Brief description |
| preparation_description | TEXT | Preparation represented by this record |
| is_active | BOOLEAN | Whether supported |
| created_at | TIMESTAMP | Record creation time |

### nutrition

| Field | Type | Purpose |
|---|---|---|
| nutrition_id | INTEGER | Primary key |
| food_id | VARCHAR(10) | Foreign key to foods |
| calories_kcal_per_100g | DECIMAL(8,2) | Calories per 100 g |
| protein_g_per_100g | DECIMAL(8,2) | Protein per 100 g |
| carbohydrates_g_per_100g | DECIMAL(8,2) | Carbohydrates per 100 g |
| fat_g_per_100g | DECIMAL(8,2) | Fat per 100 g |
| fibre_g_per_100g | DECIMAL(8,2) | Fibre per 100 g |
| data_source | TEXT | Attribution/method |
| source_url | TEXT | Reference |
| updated_at | TIMESTAMP | Last update |

Constraints and quality:

- Primary keys on food_id and nutrition_id.
- nutrition.food_id foreign key to foods.food_id.
- UNIQUE on nutrition.food_id to enforce at most one nutrition row per food.
- CHECK constraints prevent negative nutrient values.
- The FK/unique constraint does not guarantee every food has nutrition. Validate completeness in seeds or application logic.
- Store credible source and preparation information. Do not seed illustrative examples as verified data.
- Initial relation is one-to-one. Multiple preparation variants are outside the initial scope.

## 8. API contract (proposed; finalize jointly)

The backend brief proposes:

- GET / — backend health/root check.
- POST /api/auth/signup — create account and return JWT bearer token + user profile.
- POST /api/auth/signin — verify credentials and return JWT bearer token + user profile.
- POST /api/auth/clerk/sync — verify Clerk RS256 bearer token and sync user into PostgreSQL `public.users`.
- GET /api/auth/me — return currently authenticated user profile (`Authorization: Bearer <token>`, supporting both Clerk RS256 and local HS256 tokens).
- POST /api/food/recognize — accepts an image upload, runs prediction, then looks up food and nutrition.
- GET /api/foods — list supported foods.
- GET /api/foods/{food_id} — food detail.
- GET /api/foods/{food_id}/nutrition — per-100g nutrition.

The ML prediction contract example is:

    { "label": "poha", "confidence": 0.95 }

The final recognition API response should include a stable food ID, display name, canonical label if useful, confidence, and nutrition object. Example shape only; the nutrition values here are illustrative and MUST NOT be used as verified facts:

    {
      "food_id": "FOOD001",
      "food_name": "Poha",
      "model_label": "poha",
      "confidence": 0.95,
      "nutrition": {
        "calories_kcal_per_100g": 180,
        "protein_g_per_100g": 3.5,
        "carbohydrates_g_per_100g": 30,
        "fat_g_per_100g": 5,
        "fibre_g_per_100g": 2
      }
    }

Confirm field names, multipart image field name, accepted image formats/size, error body, HTTP status codes, timeout and low-confidence behavior across all teams. Confidence should be numeric from 0 to 1. Do not fabricate confidence in the client. Keep API base URL in one config/service module. A physical phone cannot normally reach the development computer via localhost; use the computer's reachable LAN address or an approved tunnel for device testing.

## 9. Screen requirements and navigation

Intended screens/states: splash/launch, Home, Camera, Image Preview, Analysis, Recognition Result, Nutrition detail, Supported Foods, Profile/About. Bottom navigation: Home, Scan, Foods, Profile. Current preview uses four tabs; the result is opened from food selection or scan.

### Home

- Clear NutriGoa brand and explanation.
- Strong scan action.
- A few supported food previews and a link to the catalogue.
- Readable on small phones and inside safe areas.

### Scan / image preview

- Camera capture and gallery selection.
- Ask for permissions only when the user chooses the action.
- Preview selected image; replace or cancel it.
- Submit action and processing indicator.
- Prevent duplicate submission.
- Handle cancelled picker, denied permissions, invalid image, upload failure and unreachable API.

### Result / nutrition

- User-facing food name.
- Real confidence only when supplied by backend; handle low confidence and unknown food explicitly.
- Nutrition values and units per 100 g.
- Clear missing nutrition, loading and service failure states.
- Action to scan another food.

### Foods

- Show only active supported foods.
- Optional categories: All, Breakfast, Staple, Goan (already present in preview).
- Selecting a card opens details.
- Production catalogue should load from GET /api/foods to avoid drift from the database.

### Profile/About

- Brief purpose and supported collection.
- Explain nutrition per 100 g and source status.
- No persisted profile/account is required.

## 10. Visual direction and accessibility

Use a clean, modern food-tech look in both **Light and Dark themes** built around the core palette: Deep leafy green (`#245C45`) for buttons and headings, Soft sage (`#DDE9DF`) for secondary surfaces, Warm cream (`#FAF7F0`) for light page backgrounds, Muted coral (`#D98268`) for small accents, and Charcoal (`#27312C`) for light-mode text (with a coordinated deep botanical charcoal palette for dark mode). The UI uses custom vector SVG dish illustrations instead of emojis, rounded cards, bottom-tab navigation, and minimal animations (160ms opacity fades and subtle 90ms press scale) that respect system and in-app reduced-motion preferences.

Maintain readable type, sufficient contrast, accessible tap targets, safe-area handling and layouts that work on narrow phones. Do not communicate status by color alone. Check both the camera flow and longer catalogue/results on device.

## 11. Mock versus production behavior

Mocks are permitted during frontend development, but visible labeling is mandatory. Current behavior selects Poha after any image is analyzed and displays placeholder nutrient values. It is not ML recognition and its confidence is unavailable. The local records are not authoritative nutrition data.

Before calling the app production-ready, either integrate the API and verified data or keep the preview/demo warning prominent. Never describe the current mock as a functioning recognition model. Do not rely on Poha's illustrative values for dietary decisions or present them as validated.

## 12. Errors and edge cases

Handle at least:

- Camera/library permission denied or revoked.
- User cancels picker/capture.
- Invalid, unsupported, oversized or corrupted image.
- Network loss, timeout, server unavailable or rejected upload.
- Model failure, unsupported food and low confidence.
- Prediction label has no matching food row.
- Food exists but nutrition row is missing.
- Database unavailable.
- Malformed/incomplete API response.
- User leaves or replaces an image while request is pending.

Provide a recoverable next action such as retry, choose another photo, open the food list or return home. Do not show stale result data as if it matched the current image.

## 13. Privacy and security

- Do not store images permanently unless requirements and retention policy change.
- Do not put database credentials or server secrets in the mobile bundle.
- Validate file type and size on backend; client checks are only for user experience.
- Use HTTPS outside local development.
- Keep server secrets in environment configuration.
- Avoid logging image contents or sensitive local file paths.
- Authentication is not in initial scope.

## 14. Team ownership

**Avinash and Moreshwar — Backend and database:** schema, food IDs, preparation definitions, seed data and sources, PostgreSQL lookup, FastAPI routes, API contract, DB/model integration and backend documentation.

**Manisha and Srushti — Image processing:** dataset, agreed labels, preprocessing, model integration/training, confidence semantics, unknown/low-confidence handling and prediction contract.

**Prajay — Mobile:** screens, navigation, camera/gallery, preview, loading/results/nutrition UI, API integration and client error states.

**Everyone:** agree on food names/IDs/labels/preparations and API contract, integrate components, test complete workflow, and keep docs aligned.

## 15. Suggested structure

    NutriGoa/
      Frontend/
        app/ or App.js
        components/
        screens/
        services/
        data/
        assets/
        package.json
      Backend/
        app/main.py
        app/database.py
        app/models/
        app/schemas/
        app/routes/
        app/services/
        tests/
        requirements.txt
      ImageProcessing/
        model/
        dataset/
        preprocessing/
        prediction.py
        requirements.txt
      Database/
        schema.sql
        seed.sql
      context.md
      README.md
      .gitignore

This is the target shape, not proof that the paths exist. Inspect before moving files, and preserve current work.

## 16. Roadmap

1. **Environment:** verify FNM/Node/npm, install Expo-compatible dependencies, start app on device/emulator, resolve Expo Go connectivity, set up Git and ignore files.
2. **Data/database:** confirm food list, labels and preparations; find credible nutrition references; create schema/constraints; seed documented values; check completeness.
3. **Backend:** implement FastAPI, PostgreSQL connection, schemas, health/list/detail/nutrition/recognition routes, image validation, model orchestration and error contract.
4. **Model:** prepare dataset, preprocessing and inference; define confidence and unknown-food semantics; align labels to DB.
5. **Frontend:** refine preview into appropriate reusable modules; implement image upload, loading, API errors and real result data; load catalogue from backend; remove/guard mock flow.
6. **Integration:** configure API URL for emulator/device, verify image → model → lookup → result, test low confidence and failures.
7. **Release prep:** verify every class, sources and limitations; document reproducible setup and demo; ensure no illustrative values look authoritative.

## 17. Definition of done

The first complete integrated version is done when:

1. The Expo app launches on a supported device.
2. User can take or choose a food image, preview it and replace it.
3. Image is uploaded to backend.
4. Backend returns a supported food and valid confidence, or a clear unsupported/low-confidence outcome.
5. Backend retrieves matching food and nutrition from PostgreSQL.
6. App shows recognized dish and sourced nutrients per 100 g with units.
7. Catalogue reflects active backend records.
8. Permission, network, model, missing food and missing nutrition states are recoverable.
9. Mock inference and illustrative data cannot be mistaken for production results.
10. No out-of-scope account, history or portion estimation is required.

## 18. Open questions for the project team

- Which eight food classes and which exact preparation for each?
- Are the proposed FOOD001…FOOD008 IDs and labels final?
- Which ML framework/model, input dimensions and image preprocessing?
- What confidence threshold triggers low-confidence/unknown?
- What exact multipart field and JSON success/error schemas will be used?
- Which credible nutrition references and assumptions are acceptable?
- Should recognition response embed nutrition or should the client fetch it separately?
- What upload size, formats, timeout and deployment URL?
- Which navigation library and final visual assets?

Resolve these with the responsible teammates before integration depends on them.

## 19. Instructions for Antigravity or another coding assistant

1. Read this context and inspect the live repository before editing; this document may become stale.
2. Preserve existing user work. Avoid destructive resets and unnecessary structure changes.
3. Implement one coherent step at a time and explain files changed, choices made and verification performed.
4. Do not claim a feature is integrated unless the actual flow works.
5. Keep food IDs and labels consistent across frontend, backend, database and model.
6. Keep mock mode visibly marked and keep unverified nutrition values out of production UI.
7. Do not add out-of-scope features without a product decision.
8. Treat permission, network, low-confidence and missing-data states as product requirements.
9. Update this file as soon as a team decision or material implementation status changes.

## 20. One-sentence final objective

Deliver an extensible Expo mobile app that accepts a food photo, recognizes one of the agreed initial food classes, retrieves its documented per-100g nutrition through FastAPI and PostgreSQL, and presents the result clearly and honestly.
