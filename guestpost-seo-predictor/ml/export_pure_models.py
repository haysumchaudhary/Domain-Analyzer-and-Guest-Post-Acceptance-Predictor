"""Export trained scikit-learn .joblib pipelines to zero-dependency JSON specs.

Generates compact pure-JSON weights/trees alongside the training .joblib artefacts
so Vercel Serverless Functions run bit-accurate inference without numpy, scipy,
pandas, or scikit-learn inside the Lambda runtime.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
LIB_DIR = ROOT / "web" / "api" / "_lib"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

from feature_extractor import (  # noqa: E402
    CATEGORICAL_FEATURE_COLUMNS,
    NICHES,
    NUMERIC_FEATURE_COLUMNS,
    extract_article_features,
)
from open_telemetry import DOMAIN_FEATURE_COLUMNS  # noqa: E402
from pure_inference import (  # noqa: E402
    PureAcceptanceModel,
    PureDomainAuthorityModel,
    PureEngagementModel,
)


def _export_article_preprocessor(prep: Any) -> dict[str, Any]:
    tv = prep.named_transformers_["text"]
    scaler = prep.named_transformers_["num"]
    ohe = prep.named_transformers_["cat"]
    return {
        "vocab": {str(k): int(v) for k, v in tv.vocabulary_.items()},
        "idf": [round(float(x), 8) for x in tv.idf_.tolist()],
        "stop_words": sorted(str(w) for w in tv.get_stop_words()),
        "ngram_min": int(tv.ngram_range[0]),
        "ngram_max": int(tv.ngram_range[1]),
        "numeric_columns": list(NUMERIC_FEATURE_COLUMNS),
        "scaler_mean": [round(float(x), 8) for x in scaler.mean_.tolist()],
        "scaler_scale": [round(float(x), 8) for x in scaler.scale_.tolist()],
        "categories": [str(c) for c in ohe.categories_[0].tolist()],
    }


def _export_tree_classifier(estimator: Any) -> dict[str, Any]:
    tr = estimator.tree_
    values: list[list[float]] = []
    for i in range(tr.node_count):
        if tr.children_left[i] == -1:
            counts = tr.value[i][0]
            tot = float(counts.sum())
            probs = (counts / tot).tolist() if tot > 0 else [0.0] * len(counts)
            values.append([round(float(p), 7) for p in probs])
        else:
            values.append([])
    return {
        "left": [int(v) for v in tr.children_left.tolist()],
        "right": [int(v) for v in tr.children_right.tolist()],
        "feature": [int(v) for v in tr.feature.tolist()],
        "threshold": [float(np.float32(v)) for v in tr.threshold.tolist()],
        "values": values,
    }


def _export_tree_regressor(estimator: Any) -> dict[str, Any]:
    tr = estimator.tree_
    values: list[float] = []
    for i in range(tr.node_count):
        if tr.children_left[i] == -1:
            values.append(round(float(tr.value[i][0][0]), 8))
        else:
            values.append(0.0)
    return {
        "left": [int(v) for v in tr.children_left.tolist()],
        "right": [int(v) for v in tr.children_right.tolist()],
        "feature": [int(v) for v in tr.feature.tolist()],
        "threshold": [float(np.float32(v)) for v in tr.threshold.tolist()],
        "values": values,
    }


def export_all_models(model_dir: Path | None = None) -> None:
    target_dir = model_dir or (LIB_DIR / "model_files")
    target_dir.mkdir(parents=True, exist_ok=True)

    # 1. Acceptance Classifier
    acc_path = target_dir / "acceptance_pipeline.joblib"
    if acc_path.exists():
        acc_pipe = joblib.load(acc_path)
        acc_lr = acc_pipe.named_steps["model"]
        acc_spec = {
            "preprocessor": _export_article_preprocessor(acc_pipe.named_steps["prep"]),
            "coef": [round(float(x), 8) for x in acc_lr.coef_[0].tolist()],
            "intercept": round(float(acc_lr.intercept_[0]), 8),
        }
        acc_json = target_dir / "acceptance_model.json"
        acc_json.write_text(json.dumps(acc_spec), encoding="utf-8")

        # Verify parity against sklearn on sample article
        sample = extract_article_features(
            title="7 Proven Vector Database Architecture Frameworks for RAG Latency",
            body_text=(
                "## Indexing Benchmarks\n\n"
                "Production RAG teams benchmarked HNSW latency and recall in 2025. "
                "According to Stanford AI Index, semantic caching lowers tail latency.\n\n"
                "## Practical Tuning\n\n"
                "Validate recall metrics alongside internal links and authority citations."
            ),
            niche=NICHES[0],
            target_keyword="vector database",
            internal_links=3,
            external_authority_links=4,
            promotional_backlinks=1,
            has_author_bio=True,
            meta_description_present=True,
        )
        cols = ["combined_text", *NUMERIC_FEATURE_COLUMNS, *CATEGORICAL_FEATURE_COLUMNS]
        df_s = pd.DataFrame([{c: sample[c] for c in cols}])
        sk_p1 = float(acc_pipe.predict_proba(df_s)[0][1])
        pure_p1 = PureAcceptanceModel.from_json(acc_json).predict_proba_row(sample)[1]
        diff = abs(sk_p1 - pure_p1)
        assert diff < 1e-4, f"Acceptance parity drift {diff}"
        print(f"Exported {acc_json.name} ({acc_json.stat().st_size/1024:.1f} KB) | max_diff={diff:.2e}")

    # 2. Engagement Tier Classifier
    eng_path = target_dir / "engagement_pipeline.joblib"
    if eng_path.exists():
        eng_pipe = joblib.load(eng_path)
        eng_rf = eng_pipe.named_steps["model"]
        eng_spec = {
            "preprocessor": _export_article_preprocessor(eng_pipe.named_steps["prep"]),
            "n_classes": int(eng_rf.n_classes_),
            "trees": [_export_tree_classifier(est) for est in eng_rf.estimators_],
        }
        eng_json = target_dir / "engagement_model.json"
        eng_json.write_text(json.dumps(eng_spec), encoding="utf-8")

        sk_probs = eng_pipe.predict_proba(df_s)[0]
        pure_probs = PureEngagementModel.from_json(eng_json).predict_proba_row(sample)
        max_diff = max(abs(float(a) - b) for a, b in zip(sk_probs, pure_probs))
        assert max_diff < 1e-4, f"Engagement parity drift {max_diff}"
        print(f"Exported {eng_json.name} ({eng_json.stat().st_size/1024:.1f} KB) | max_diff={max_diff:.2e}")

    # 3. Domain Authority Regressor
    dom_path = target_dir / "domain_authority_pipeline.joblib"
    if dom_path.exists():
        dom_pipe = joblib.load(dom_path)
        scaler = dom_pipe.named_steps["scaler"]
        gbr = dom_pipe.named_steps["model"]
        init_val = float(gbr.init_.constant_[0][0]) if hasattr(gbr.init_, "constant_") else 50.0
        dom_spec = {
            "feature_columns": list(DOMAIN_FEATURE_COLUMNS),
            "scaler_mean": [round(float(x), 8) for x in scaler.mean_.tolist()],
            "scaler_scale": [round(float(x), 8) for x in scaler.scale_.tolist()],
            "init_value": round(init_val, 8),
            "learning_rate": float(gbr.learning_rate),
            "trees": [_export_tree_regressor(stage[0]) for stage in gbr.estimators_],
        }
        dom_json = target_dir / "domain_authority_model.json"
        dom_json.write_text(json.dumps(dom_spec), encoding="utf-8")

        dummy = {c: 1.0 for c in DOMAIN_FEATURE_COLUMNS}
        df_d = pd.DataFrame([dummy])
        sk_dom = float(dom_pipe.predict(df_d)[0])
        pure_dom = PureDomainAuthorityModel.from_json(dom_json).predict_row(dummy)
        dom_diff = abs(sk_dom - pure_dom)
        assert dom_diff < 1e-4, f"Domain parity drift {dom_diff}"
        print(f"Exported {dom_json.name} ({dom_json.stat().st_size/1024:.1f} KB) | max_diff={dom_diff:.2e}")


if __name__ == "__main__":
    export_all_models()
