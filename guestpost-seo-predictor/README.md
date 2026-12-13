# GuestPostIQ — Guest-Post & Content SEO Quality / Acceptance Predictor

**Problem & Decision:** Predict whether a pitched guest-post article or blog draft meets publisher acceptance criteria (`ACCEPTED` vs `REVISION_NEEDED`) and estimate its organic traffic/engagement tier (`Low`, `Medium`, `High`) **before** manual editorial review—saving publishers and SEO/content dealers screening time while surfacing a 7-point actionable SEO audit.

Built to satisfy the full 16-laboratory AI Product Engineering Life Cycle (**AI-101L**) and deploy as a **single unified Next.js + FastAPI Python Serverless app on Vercel** (no Render, Railway, or Streamlit required).

## Architecture

```text
Browser (Next.js App Router, Tailwind CSS, TypeScript)
   └──> /api/* (web/vercel.json rewrite) ──> web/api/index.py (FastAPI Python Serverless)
                                                ├──> web/api/_lib/model_files/*.json (zero-dep pure inference)
                                                └──> PostgreSQL (DATABASE_URL) or /tmp/guestpost.db
```

- **`web/`** — Next.js 14 TypeScript + Tailwind CSS monochrome UI featuring live Open-Telemetry Website Evaluation (**Domain Rating** via `$0` OpenPageRank / Keywords Everywhere key, **Monthly Traffic** via `$0` SameAPI free tier, Common Crawl CDX, Wayback CDX 180d, Verisign/IANA RDAP with re-registration check, exact XML Sitemaps, Tranco Top-1M, DoH DNS SPF, per-metric `Source:` badges, 0–100 telemetry spline chart), Article Evaluation synced to publisher requirements (all 5 AI states), Session History, Feedback Loop, and Dual PSI Drift monitoring.
- **`web/api/`** — Single-entrypoint Vercel FastAPI Serverless function (`index.py`), zero-dependency backend modules under `_lib/` (`main.py`, `pure_inference.py`, `open_telemetry.py`, `website_analyzer.py`, `schemas.py`, `models.py`, `database.py`, `diagnostics.py`, `feature_extractor.py`, `scrape_corpus.py`), compact pure-JSON models (`web/api/_lib/model_files/*.json`), `_alembic/` migrations, `_scripts/`, and pytest suite (`web/api/_tests/test_api.py`).
- **`ml/`** — Offline dataset builders & trainers (`build_dataset.py`, `train_pipeline.py`, `train_domain_authority.py`) + pure-JSON exporter (`export_pure_models.py`).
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
# Train & export article acceptance + engagement pipelines
python -m ml.train_pipeline

# Collect/retrain calibrated domain authority model (use --retrain-only to reuse cached CSV)
python -m ml.train_domain_authority --retrain-only

# Run FastAPI standalone on port 8000
cd web
uvicorn api.index:app --reload --port 8000
```

### 2. Run Automated FastAPI Tests
```bash
pytest web/api/_tests/test_api.py -v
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
| `OPENPAGERANK_API_KEY` | Vercel Env / `.env` | `$0` OpenPageRank key (`openpagerank.keywordseverywhere.com`, 30K/mo) for **Domain Rating** | `your-free-opr-key` |
| `SAMEAPI_API_KEY` | Vercel Env / `.env` | `$0` SameAPI key (`sameapi.io`, 200 free lookups, no credit card) for **Monthly Traffic** | `your-free-sameapi-key` |
| `ALLOWED_ORIGINS` | Vercel Env / `.env` | Comma-separated CORS allowed origins | `https://your-app.vercel.app` |
