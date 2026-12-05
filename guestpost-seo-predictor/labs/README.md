# Course Laboratory Mapping (AI-101L Labs 01–16)

This repository implements the complete 16-laboratory AI Product Life Cycle from *Introduction to Artificial Intelligence Laboratory Manual (v2.0)* for the **GuestPostIQ — Guest-Post & Content SEO Quality / Acceptance Predictor** capstone.

| Lab | Topic | Implemented Artefact in This Repository |
| :--- | :--- | :--- |
| **01** | Environment Setup & Git | `.venv/`, pinned `api/requirements.txt`, `.gitignore` |
| **02** | Web Scraping, Feature Eng & EDA | `ml/scrape_corpus.py`, `ml/feature_extractor.py`, `docs/figures/eda_distributions.png`, `docs/figures/tfidf_top_terms.png` |
| **03** | Text/Structured Vectorization | `TfidfVectorizer` (1–2 ngrams) + `StandardScaler` + `OneHotEncoder` inside `ml/train_pipeline.py` |
| **04** | Scikit-learn & Persistence | Leak-proof `Pipeline` + `ColumnTransformer`, persisted `.joblib` artefacts |
| **05** | Classification Protocol & Tuning | 4-family 5-fold Stratified CV comparison + `GridSearchCV` tuning (`ml/train_pipeline.py`) |
| **06** | FastAPI Service & Testing | `api/app/main.py`, `api/app/schemas.py`, `/health`, `/metadata`, `/version`, `/predict`, `api/tests/test_api.py` |
| **07–09** | Deep & Sequence NLP Context | Linguistic readability, TF-IDF n-gram context, and JSON model metadata (`api/model_files/model_metadata.json`) |
| **10** | Agentic / Tool Integration | Live web-scraping tool endpoint (`POST /scrape-preview`) feeding structured evidence to the predictor |
| **11** | UI/UX Design for AI Products | `docs/UI_UX_DESIGN.md` (persona, user flow, design tokens, 5 explicit AI UI states, accessibility) |
| **12** | Next.js Front End & Integration | `web/` (Next.js App Router, TypeScript, Tailwind CSS, session history, copy summary, 5 AI states) |
| **13** | GitHub Flow & CI/CD | `.github/workflows/ci.yml`, `.github/pull_request_template.md`, `CONTRIBUTING.md`, `README.md` |
| **14** | Databases & Alembic Migrations | `api/app/database.py`, `api/app/models.py`, `api/alembic/` (2 revisions), `/feedback`, `/stats`, `api/scripts/export_retraining_set.py` |
| **15** | Deployment on Vercel | `web/app/api/*` (zero-config Vercel inference) + `api/Dockerfile` + `docs/DEPLOYMENT.md` + `@vercel/analytics` |
| **16** | Capstone Complete Life Cycle | `docs/MODEL_CARD.md`, `docs/RESPONSIBLE_AI_REGISTER.md`, `docs/TECHNICAL_REPORT.md`, PSI drift (`GET /drift`) |
