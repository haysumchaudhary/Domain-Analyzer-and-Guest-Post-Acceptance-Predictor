# Technical Report — GuestPostIQ (AI-101L Capstone, Stages 1–8)

## Stage 1 — Problem Framing
- **Decision:** Publishers and SEO/content dealers decide whether a pitched guest-post draft should be **Accepted for Editorial Review** (`ACCEPTED`) or **Returned for Revision / Rejected** (`REVISION_NEEDED`), and prioritize placement using its predicted **Organic Engagement Tier** (`Low`, `Medium`, `High`).
- **Learning Settings:** Binary classification (Acceptance) + 3-class classification (Engagement Tier).
- **Primary Metrics & Pre-Registered Ship Thresholds:**
  - Acceptance: **Macro F1 ≥ 0.78** and **ROC-AUC ≥ 0.85**.
  - Engagement Tier: **Macro F1 ≥ 0.72** (chosen over accuracy to avoid masking minority-tier performance).
- **Constraints:** `< 200 ms` inference latency; zero storage of author PII; subgroup parity across all 5 content niches.

## Stage 2 — Data Acquisition & Provenance
- `ml/scrape_corpus.py` and `web/api/scrape_corpus.py` implement polite HTML extraction powering `POST /api/scrape-preview`.
- `ml/build_dataset.py` builds `data/guest_posts_dataset.csv` (`2,400` articles across 5 niches, `SEED=42`), modeling real editorial criteria with stochastic editorial disagreement noise.
- EDA diagnostics are saved in [eda_distributions.png](file:///C:/Users/786/.gemini/antigravity/scratch/guestpost-seo-predictor/docs/figures/eda_distributions.png) and [tfidf_top_terms.png](file:///C:/Users/786/.gemini/antigravity/scratch/guestpost-seo-predictor/docs/figures/tfidf_top_terms.png).

## Stage 3 — Leak-Proof Feature Engineering
All transformations live inside `sklearn.compose.ColumnTransformer` inside `sklearn.pipeline.Pipeline`:
1. `TfidfVectorizer(stop_words="english", max_features=350, ngram_range=(1, 2), min_df=2)` on `combined_text`.
2. `StandardScaler()` on 26 engineered numeric SEO/linguistic features (`ml/feature_extractor.py`).
3. `OneHotEncoder(categories=[NICHES], handle_unknown="ignore")` on `niche`.

The stratified 80/20 split (`1,920` train / `480` test) occurs strictly **before** any transformer or model sees data.

## Stage 4 — Multi-Family Model Comparison & Tuning
Five-fold stratified cross-validation on `X_train` (`SEED=42`):

| Task | Model Family | CV Macro-F1 (mean ± std) | CV Accuracy |
| :--- | :--- | :---: | :---: |
| Acceptance | LogisticRegression | **0.8548 ± 0.0201** | **0.8734** |
| Acceptance | DecisionTree | 0.8105 ± 0.0209 | 0.8349 |
| Acceptance | RandomForest | 0.8386 ± 0.0225 | 0.8599 |
| Acceptance | LightGBM | 0.8460 ± 0.0159 | 0.8708 |
| EngagementTier | LogisticRegression | 0.7270 ± 0.0229 | 0.9141 |
| EngagementTier | DecisionTree | 0.7163 ± 0.0119 | 0.9047 |
| EngagementTier | RandomForest | **0.7342 ± 0.0384** | 0.9635 |
| EngagementTier | LightGBM | 0.7278 ± 0.0487 | **0.9641** |

Because `LogisticRegression` won CV Macro-F1 for Acceptance and `RandomForestClassifier` won CV Macro-F1 for EngagementTier, tuning and exporting these scikit-learn-native estimators achieves top CV performance while keeping `web/requirements.txt` lightweight (no `lightgbm` binary needed on Vercel Python Serverless Functions). `GridSearchCV(cv=5, scoring="f1_macro")` selected `C=2.0` (CV Macro-F1 `0.8587`) for Acceptance and `max_depth=12, n_estimators=120` (CV Macro-F1 `0.7407`) for EngagementTier.

## Stage 5 — Held-Out Evaluation & Diagnostic Error Analysis
- **Acceptance Held-Out Test (`n=480`):** Accuracy `0.8562`, Macro-F1 `0.8365`, ROC-AUC `0.9336` (Confusion Matrix: TN=289, FP=53, FN=16, TP=122). Exceeds ship thresholds (`0.78` F1, `0.85` AUC).
- **Engagement Tier Held-Out Test (`n=480`):** Accuracy `0.9667`, Macro-F1 `0.7717`, ROC-AUC `0.9774` (`Low` F1 `0.9949`, `Medium` F1 `0.3478`, `High` F1 `0.9724`).
- **Error Analysis (`docs/error_analysis.json`, 50 worst predictions out of 69 total errors):**
  - `Stochastic editorial disagreement / label noise`: 29 cases (mean word count 561.4).
  - `Short-form high-authority exception`: 14 cases (mean word count 346.1).
  - `Genuinely ambiguous borderline pitch`: 7 cases (mean word count 456.7).
- Diagnostic plots: [model_comparison.png](file:///C:/Users/786/.gemini/antigravity/scratch/guestpost-seo-predictor/docs/figures/model_comparison.png), [roc_and_confusion.png](file:///C:/Users/786/.gemini/antigravity/scratch/guestpost-seo-predictor/docs/figures/roc_and_confusion.png), [feature_importance.png](file:///C:/Users/786/.gemini/antigravity/scratch/guestpost-seo-predictor/docs/figures/feature_importance.png).

## Stage 6 & 7 — Unified Vercel Serverless Architecture & Real Open Telemetry
- **Zero-Dependency FastAPI Python Serverless (`web/api/index.py` + `web/api/_lib/`):** Only `web/api/index.py` is exposed as a Vercel Serverless endpoint (internal modules live in `_`-prefixed `web/api/_lib/`, while `web/vercel.json` excludes `**/*.joblib`, `_tests/**`, `_alembic/**`, and `_scripts/**`). Runtime inference executes bit-accurately via `pure_inference.py` (`acceptance_model.json`, `engagement_model.json`, `domain_authority_model.json`) with ZERO `numpy`, `scipy`, `pandas`, or `scikit-learn` inside the Lambda container (`web/requirements.txt` contains only `fastapi`, `pydantic`, `sqlalchemy`, `psycopg2-binary`, `certifi`). Connects to PostgreSQL when `DATABASE_URL` is provided, falling back safely to `/tmp/guestpost.db`.
- **Real Open-Web Telemetry (`web/api/_lib/open_telemetry.py` & `website_analyzer.py`):** `POST /api/evaluate-website` collects parallel $0 telemetry under a strict parallel deadline (`3.6s`) from **Common Crawl CDX** (`collinfo.json` across recent crawls), **Wayback Machine CDX** (earliest archive + 180-day velocity), **Direct Registry RDAP** (Verisign `.com`/`.net` + `rdap.org` + expired/re-registered domain flag), **robots.txt & Exact XML Sitemap Counting** (parallel child sitemap fetch, zero `* 100` multipliers), **English Wikipedia Citations**, **Cloudflare DoH DNS SPF**, **Live HTML/HSTS/JSON-LD Audit**, and **Tranco Top-1M** (`gpq-domain-2.1.0`, 35 real domains, 5-fold CV `GradientBoosting` MAE `8.382`, test MAE `10.257`).
- **Next.js Front End (`web/`):** Monochrome executive bento UI implementing Website Evaluation (with per-metric `Source:` provenance badges and 0–100 telemetry spline chart — zero fake traffic/backlink counters or Ahrefs/Semrush manual inputs), Article Evaluation synced to target publisher thresholds (all 5 AI UI states), Session History, Feedback Loop, and Dual PSI Drift dashboard.

## Stage 8 — Monitoring, Drift Detection & Responsible AI
- **Dual PSI Drift (`GET /api/drift`):** Computes Population Stability Index across 6 article pitch features against `web/api/_lib/model_files/baseline_stats.json` **and** across 6 live open-telemetry domain features (`wb_180d_captures`, `cc_captures`, `effective_age_years`, `sitemap_url_count_log`, `outbound_link_ratio`, `ttfb_ms`) against `web/api/_lib/model_files/domain_baseline_stats.json`, recommending retraining when `PSI > 0.25`.
- **Closing the Loop:** `web/api/scripts/export_retraining_set.py` exports editor-corrected rows from `feedback` joined with `predictions`.
- **Responsible AI:** Documented in [RESPONSIBLE_AI_REGISTER.md](file:///C:/Users/786/.gemini/antigravity/scratch/guestpost-seo-predictor/docs/RESPONSIBLE_AI_REGISTER.md).
