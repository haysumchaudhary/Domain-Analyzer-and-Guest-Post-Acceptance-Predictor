# Model Card — GuestPostIQ (`gpq-1.0.0`)

## 1. Model Overview & Purpose
- **Model Name:** GuestPostIQ Dual-Head Screener (`gpq-1.0.0`) & Open-Telemetry Calibrated Domain Authority (`gpq-domain-2.1.0`), served via a zero-dependency pure-Python JSON inference engine (`web/api/_lib/pure_inference.py`) on Vercel Python Serverless (`< 35 MB` bundle, `< 0.25s` cold start).
- **Task 1 (Acceptance Classifier):** Tuned `LogisticRegression` Pipeline (`ACCEPTED` vs `REVISION_NEEDED`), exported bit-accurately (`max_diff = 1.19e-10`) to `acceptance_model.json` (`19.7 KB`).
- **Task 2 (Engagement Tier Predictor):** Tuned `RandomForestClassifier` Pipeline (`Low`, `Medium`, `High`), exported bit-accurately (`max_diff = 3.56e-10`) to `engagement_model.json` (`497.3 KB`).
- **Task 3 (Calibrated Publisher Authority Estimator):** `GradientBoostingRegressor` (`gpq-domain-2.1.0`, exported to `domain_authority_model.json`, `23.7 KB`, `max_diff = 1.15e-09`) trained on `25` verifiable open-telemetry features across 35 real domains (`ml/train_domain_authority.py`), calibrated live against Tranco Top-1M rank, English Wikipedia editorial citations, direct Verisign/IANA RDAP registration age (including re-registered expired domain detection), Wayback Machine CDX, Common Crawl CDX, DoH DNS SPF, and exact XML sitemap counts.
- **Intended Users:** Content publishers, managing editors, and SEO/guest-post dealers screening websites & articles using purely verifiable telemetry (no Ahrefs/Semrush guesswork or fabricated traffic counters).

## 2. Training Data & Provenance
- **Dataset:** `data/guest_posts_dataset.csv` generated reproducibly via `ml/build_dataset.py` (`SEED=42`), comprising **2,400** pitched articles balanced across 5 niches (`Technology & AI`, `Digital Marketing & SEO`, `SaaS & Business`, `Finance & FinTech`, `Health & Lifestyle`).
- **Partitioning (Leak-Free):** Stratified 80/20 split (`1,920` training, `480` held-out test) on joint `(acceptance_status, engagement_tier)` before any feature scaling, TF-IDF fitting, or encoding.
- **Features:** 26 deterministic SEO, readability, link-hygiene, and sentiment features (`web/api/feature_extractor.py`) + TF-IDF 1–2 n-grams (`combined_text`) + one-hot `niche`, all encapsulated inside `sklearn.pipeline.Pipeline` (`ColumnTransformer`).

## 3. Evaluation Metrics (Held-Out Test Set, n = 480)

### Overall Performance
| Model / Target | Accuracy | Macro F1 | Macro Precision | Macro Recall | ROC-AUC |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Acceptance (Tuned LogisticRegression)** | 0.8562 | 0.8365 | 0.8223 | 0.8645 | 0.9336 |
| **Engagement Tier (Tuned RandomForest)** | 0.9667 | 0.7717 | 0.8188 | 0.7484 | 0.9774 |

### Per-Niche Subgroup Fairness Audit (Acceptance Classifier)
| Content Niche | Support | Accuracy | Macro F1 | ROC-AUC |
| :--- | :---: | :---: | :---: | :---: |
| Technology & AI | 102 | 0.8137 | 0.7997 | 0.8920 |
| Digital Marketing & SEO | 101 | 0.8911 | 0.8683 | 0.9605 |
| SaaS & Business | 85 | 0.8824 | 0.8419 | 0.9562 |
| Finance & FinTech | 96 | 0.8542 | 0.8303 | 0.9281 |
| Health & Lifestyle | 96 | 0.8438 | 0.8374 | 0.9253 |

### Calibrated Domain Authority Benchmark (`gpq-domain-2.1.0`, 35 Real Domains)
- **Partitioning (Stratified by Authority Tier, SEED=42):** `27` training domains / `8` held-out test domains across Tiers 1–4 (`data/domain_authority_benchmark.csv`, `25` verifiable open-telemetry features).
- **5-Fold Cross-Validation Winner:** `GradientBoosting` (`n_estimators=80, max_depth=2, subsample=0.8, learning_rate=0.05`) — **CV MAE `8.382`**, CV R² `0.448` (`ExtraTrees` MAE `8.639`, `RandomForest` MAE `9.220`, `Ridge` MAE `11.488`).
- **Held-Out Test Evaluation (`n = 8`):** **MAE `10.257`**, **RMSE `16.037`**, R² `0.192`, Spearman ρ `0.524`.

## 4. Artefacts & Checksums (`web/api/_lib/model_files/`)
- `acceptance_pipeline.joblib` (SHA-256: `1bbd313a1867ee8c47ee31d23659a18c71b2bb3cd96ef84facf2a75590306cc2`) -> runtime `acceptance_model.json` (`19.7 KB`)
- `engagement_pipeline.joblib` (SHA-256: `f4b613acf760476bd4d427d0dfb29f1c01f857ac79b82e24c9a92b9638643c92`) -> runtime `engagement_model.json` (`497.3 KB`)
- `domain_authority_pipeline.joblib` -> runtime `domain_authority_model.json` (`23.7 KB`)

## 5. Limitations, Out-of-Scope Uses & Ethical Considerations
- **Not a Plagiarism or Factuality Checker:** The model evaluates structural SEO, readability, link hygiene, and linguistic tone; it does not verify factual claims or detect copied content across external web indices.
- **Zero Fabricated Metrics or Paid SEO Shortcuts:** GuestPostIQ never fabricates monthly organic visitor numbers or referring backlink counts. When `$0` `OPENPAGERANK_API_KEY` is configured, it displays Common Crawl's real web-graph Domain Rating (`0–100`); otherwise it prompts for the optional free key. Traffic visibility is reported strictly as a verified tier (**`Top 1K` / `Top 10K` / `Top 100K` / `Top 1M` / `Niche Cited` / `Unranked (< Top-1M)`**) derived from Tranco Top-1M, Wikipedia citations, and exact XML Sitemap counts (`Indexed Pages`, `RDAP Registration Age`, `Wayback 180d Velocity`, `DoH DNS SPF`, `Spam Risk Score`), with explicit `Source:` badges on every metric.
- **WAF / Crawl Limits:** Some publishers block automated HTML GET requests (`403`) or massive wildcard Common Crawl queries time out; `open_telemetry.py` marks timed-out sources `available: false` (`0` is never conflated with unreachable) and relies on Tranco, Wayback, and RDAP signals.
- **Medium Tier Class Imbalance:** The `Medium` engagement tier has smaller support (`n=15` in held-out test, F1 = `0.3478`) compared to `Low` (`n=198`, F1 = `0.9949`) and `High` (`n=267`, F1 = `0.9724`).
- **Human-in-the-Loop Requirement:** Predictions with confidence `< 65%` are explicitly flagged as **Close Calls** requiring human editorial review. No author PII (emails, IPs) is collected or logged.
