# Model Card — GuestPostIQ (`gpq-1.0.0`)

## 1. Model Overview & Purpose
- **Model Name:** GuestPostIQ Dual-Head Screener (`gpq-1.0.0`) & Open-Telemetry Calibrated Domain Authority (`gpq-domain-2.0.0`), deployed as FastAPI Python Serverless Functions on Vercel.
- **Task 1 (Acceptance Classifier):** Tuned `LogisticRegression` Pipeline (`ACCEPTED` vs `REVISION_NEEDED`) predicting whether a pitched guest-post article meets publisher editorial & SEO quality standards prior to human review.
- **Task 2 (Engagement Tier Predictor):** Tuned `RandomForestClassifier` Pipeline (`Low`, `Medium`, `High`) estimating organic traffic/engagement potential.
- **Task 3 (Calibrated Publisher Authority Estimator):** `GradientBoostingRegressor` Pipeline (`gpq-domain-2.0.0`, 0–100) trained on real open-web telemetry from 34 benchmark domains (`ml/train_domain_authority.py`), combined with live Tranco Top-1M rank, Common Crawl CDX, Wayback Machine CDX, Public RDAP, XML Sitemaps, HTML/HSTS audit, optional $0 `OPENPAGERANK_API_KEY`, or optional editor-verified Ahrefs DR / Semrush AS inputs.
- **Intended Users:** Content publishers, managing editors, and SEO/guest-post dealers triaging incoming submissions without fabricated traffic multipliers.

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

### Calibrated Domain Authority Benchmark (`gpq-domain-2.0.0`, 34 Real Domains)
- **Partitioning (Stratified by Authority Tier, SEED=42):** `26` training domains / `8` held-out test domains across Tiers 1–4 (`data/domain_authority_benchmark.csv`, 22 real open-telemetry features).
- **5-Fold Cross-Validation Winner:** `GradientBoosting` (`n_estimators=80, max_depth=2, subsample=0.8, learning_rate=0.05`) — **CV MAE `8.431`**, **CV R² `0.580`** (outperforming `ExtraTrees` MAE `8.454`, `Ridge` MAE `8.712`, and `RandomForest` MAE `10.495`).
- **Held-Out Test Evaluation (`n = 8`):** **MAE `11.914`**, **RMSE `15.585`**, **R² `0.598`**, **Spearman ρ `0.833`**.

## 4. Artefacts & Checksums (`web/api/model_files/`)
- `acceptance_pipeline.joblib` — SHA-256: `1bbd313a1867ee8c47ee31d23659a18c71b2bb3cd96ef84facf2a75590306cc2`
- `engagement_pipeline.joblib` — SHA-256: `f4b613acf760476bd4d427d0dfb29f1c01f857ac79b82e24c9a92b9638643c92`
- `domain_authority_pipeline.joblib` — SHA-256: `72edeafe986d5a8cb44d596be4c87d21d67280b828e49a9218330bc27169cb5b`

## 5. Limitations, Out-of-Scope Uses & Ethical Considerations
- **Not a Plagiarism or Factuality Checker:** The model evaluates structural SEO, readability, link hygiene, and linguistic tone; it does not verify factual claims or detect copied content across external web indices.
- **No Fabricated Paid SEO Counters:** Without a paid Ahrefs/Semrush subscription or explicit editor-verified input, GuestPostIQ never fabricates monthly organic traffic or referring backlink counts. It reports verifiable $0 signals (`Indexed Pages (Sitemap)`, `Common Crawl Presence`, `Wayback Age`, `RDAP Registration`, `Tranco Top-1M`, `Spam Risk Score`) and labels each metric's provenance badge explicitly.
- **WAF / Crawl Limits:** Some publishers block automated HTML GET requests (`403`) or massive wildcard Common Crawl queries time out; `open_telemetry.py` marks timed-out sources `available: false` (`0` is never conflated with unreachable) and relies on Tranco, Wayback, and RDAP signals.
- **Medium Tier Class Imbalance:** The `Medium` engagement tier has smaller support (`n=15` in held-out test, F1 = `0.3478`) compared to `Low` (`n=198`, F1 = `0.9949`) and `High` (`n=267`, F1 = `0.9724`).
- **Human-in-the-Loop Requirement:** Predictions with confidence `< 65%` are explicitly flagged as **Close Calls** requiring human editorial review. No author PII (emails, IPs) is collected or logged.
