# GuestPostIQ — Guest-Post & Content SEO Quality / Acceptance Predictor

**Problem & Decision:** Predict whether a pitched guest-post article or blog draft meets publisher acceptance criteria (`ACCEPTED` vs `REVISION_NEEDED`) and estimate its organic traffic/engagement tier (`Low`, `Medium`, `High`) **before** manual editorial review—saving publishers and SEO/content dealers screening time while surfacing a 7-point actionable SEO audit.

Built to satisfy the full 16-laboratory AI Product Engineering Life Cycle (**AI-101L**) and deploy as a **single unified Next.js + FastAPI Python Serverless app on Vercel** (no Render, Railway, or Streamlit required).

## Architecture

```text
Browser (Next.js App Router, Tailwind CSS, TypeScript)
   └──> /api/* (web/vercel.json rewrite) ──> web/api/index.py (FastAPI Python Serverless)
                                                ├──> web/api/model_files/*.joblib (scikit-learn)
                                                └──> PostgreSQL (DATABASE_URL) or /tmp/guestpost.db
```

- **`web/`** — Next.js 14 TypeScript + Tailwind CSS UI implementing all 5 AI states (Empty, Loading skeleton, Success, Low-Confidence Close Call, Error), URL draft importer, sample pitch presets, session history, feedback loop, and PSI drift dashboard.
- **`web/api/`** — FastAPI Python Serverless backend (`index.py`, `main.py`, `schemas.py`, `models.py`, `database.py`, `diagnostics.py`, `feature_extractor.py`, `scrape_corpus.py`), persisted `.joblib` pipelines (`web/api/model_files/`), Alembic migrations (`web/api/alembic/`), retraining export script, and `pytest` suite (`web/api/tests/test_api.py`).
- **`ml/`** — Dataset builder (`build_dataset.py`), shared feature extractor (`feature_extractor.py`), polite scraper (`scrape_corpus.py`), and leak-proof CV/GridSearchCV training & evaluation pipeline (`train_pipeline.py`).
- **`docs/`** — [Model Card](docs/MODEL_CARD.md), [Technical Report](docs/TECHNICAL_REPORT.md), [Responsible AI Register](docs/RESPONSIBLE_AI_REGISTER.md), [UI/UX Design](docs/UI_UX_DESIGN.md), [Deployment Runbook](docs/DEPLOYMENT.md), and diagnostic plots.

## Deploy Live on Vercel (Single Project)
1. Push this repository to GitHub.
2. Open [vercel.com/new](https://vercel.com/new) and import the repository.
3. Set **Root Directory** to `web` (Framework Preset: **Next.js**).
4. Optional: add `DATABASE_URL` (Neon/Supabase PostgreSQL) in Vercel Environment Variables; if omitted, `web/api/database.py` safely uses `/tmp/guestpost.db`.
5. Click **Deploy** — `web/vercel.json` routes `/api/(.*)` directly to `web/api/index.py`.

## Run Locally

### 1. Train ML Pipelines & Run FastAPI Standalone
```bash
# Train & export scikit-learn .joblib pipelines into web/api/model_files/
python -m ml.train_pipeline

# Run FastAPI standalone on port 8000
cd web
uvicorn api.index:app --reload --port 8000
```

### 2. Run Automated FastAPI Tests
```bash
pytest web/api/tests -v
```

### 3. Run Next.js Front End
```bash
cd web
npm install
# web/.env.local sets NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 for local standalone FastAPI
npm run dev
```

## Environment Variables
| Variable | Where Set | Purpose | Example |
| :--- | :--- | :--- | :--- |
| `NEXT_PUBLIC_API_URL` | `web/.env.local` / Vercel | Defaults to `/api` on Vercel; set to `http://127.0.0.1:8000` locally | `/api` |
| `DATABASE_URL` | Vercel Env / `.env` | PostgreSQL connection string; falls back to `/tmp/guestpost.db` | `postgresql+psycopg2://...` |
| `ALLOWED_ORIGINS` | Vercel Env / `.env` | Comma-separated CORS allowed origins | `https://your-app.vercel.app` |
