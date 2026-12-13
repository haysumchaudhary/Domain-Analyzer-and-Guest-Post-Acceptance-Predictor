"""Benchmark collector & calibrated Domain Authority training pipeline (SEED=42).

Queries real open-web telemetry (Common Crawl CDX, Wayback CDX + 30d velocity,
RDAP, XML Sitemaps, HTML/HSTS, and Tranco Top-1M rank) across 36 real domains
spanning four authority tiers. Trains and compares Ridge, RandomForestRegressor,
and GradientBoostingRegressor via 5-fold CV on X_train only, evaluates on held-out
test domains, and persists `domain_authority_pipeline.joblib` + PSI baseline stats.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import KFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
API_DIR = ROOT / "web" / "api" / "_lib"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from ml.export_pure_models import export_all_models  # noqa: E402
from open_telemetry import DOMAIN_FEATURE_COLUMNS, collect_domain_telemetry  # noqa: E402

SEED = 42

BENCHMARK_DOMAINS: list[tuple[str, float, str]] = [
    # Tier 1: Global Authority Publications & Platforms (84-95)
    ("forbes.com", 94.0, "Tier 1 Global"),
    ("nytimes.com", 95.0, "Tier 1 Global"),
    ("bbc.com", 94.0, "Tier 1 Global"),
    ("techradar.com", 89.0, "Tier 1 Global"),
    ("wired.com", 91.0, "Tier 1 Global"),
    ("theverge.com", 90.0, "Tier 1 Global"),
    ("hubspot.com", 91.0, "Tier 1 Global"),
    ("mozilla.org", 93.0, "Tier 1 Global"),
    ("github.com", 95.0, "Tier 1 Global"),
    ("python.org", 90.0, "Tier 1 Global"),
    # Tier 2: Established Tech / SEO / SaaS Publications (72-85)
    ("smashingmagazine.com", 83.0, "Tier 2 Established"),
    ("ahrefs.com", 84.0, "Tier 2 Established"),
    ("moz.com", 84.0, "Tier 2 Established"),
    ("semrush.com", 83.0, "Tier 2 Established"),
    ("digitalocean.com", 85.0, "Tier 2 Established"),
    ("cloudflare.com", 88.0, "Tier 2 Established"),
    ("vercel.com", 82.0, "Tier 2 Established"),
    ("searchenginejournal.com", 82.0, "Tier 2 Established"),
    ("backlinko.com", 78.0, "Tier 2 Established"),
    ("kinsta.com", 76.0, "Tier 2 Established"),
    # Tier 3: Mid-Tier Niche / Engineering Blogs & Docs (48-68)
    ("martinfowler.com", 67.0, "Tier 3 Mid-Tier"),
    ("realpython.com", 68.0, "Tier 3 Mid-Tier"),
    ("simonwillison.net", 60.0, "Tier 3 Mid-Tier"),
    ("jvns.ca", 58.0, "Tier 3 Mid-Tier"),
    ("danluu.com", 57.0, "Tier 3 Mid-Tier"),
    ("daringfireball.net", 64.0, "Tier 3 Mid-Tier"),
    ("fastapi.tiangolo.com", 63.0, "Tier 3 Mid-Tier"),
    ("docs.pydantic.dev", 55.0, "Tier 3 Mid-Tier"),
    ("hono.dev", 54.0, "Tier 3 Mid-Tier"),
    ("httpbin.org", 50.0, "Tier 3 Mid-Tier"),
    # Tier 4: Small / Personal / Minimal / Emerging Sites (14-40)
    ("justinjackson.ca", 38.0, "Tier 4 Small"),
    ("brandur.org", 39.0, "Tier 4 Small"),
    ("rachelbythebay.com", 36.0, "Tier 4 Small"),
    ("fabiensanglard.net", 35.0, "Tier 4 Small"),
    ("khalilstemmler.com", 33.0, "Tier 4 Small"),
    ("whatismyip.akamai.com", 16.0, "Tier 4 Small"),
]

DRIFT_COLS = [
    "wb_180d_captures",
    "cc_captures",
    "effective_age_years",
    "sitemap_url_count_log",
    "outbound_link_ratio",
    "ttfb_ms",
]


def set_seed(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)


def collect_benchmark_dataset(csv_path: Path) -> pd.DataFrame:
    """Fetch real open telemetry for all reachable benchmark domains."""
    rows: list[dict[str, Any]] = []
    for idx, (domain, anchor_score, tier_label) in enumerate(BENCHMARK_DOMAINS, start=1):
        try:
            tel = collect_domain_telemetry(domain, include_tranco=True)
            feats = tel["features"]
            tranco_rank = tel["tranco"].get("rank")
            row = {
                "domain": domain,
                "tier_group": tier_label,
                "authority_score": anchor_score,
                "tranco_rank": tranco_rank if tranco_rank is not None else -1,
                "http_status": tel["http_status"],
                "cc_available": int(tel["common_crawl"]["available"]),
                "wb_available": int(tel["wayback"]["available"]),
                "rdap_available": int(tel["rdap"]["available"]),
                "sitemap_urls": int(tel["sitemap"]["sitemap_url_count"]),
                **feats,
            }
            rows.append(row)
            print(
                f"[{idx:02d}/{len(BENCHMARK_DOMAINS)}] {domain:26s} | "
                f"WB180d={feats['wb_180d_captures']:2d} | CC={feats['cc_captures']:2d} | "
                f"RDAP={feats['rdap_age_years']:4.1f}y | Wiki={tel['wikipedia']['mentions']:4d} | "
                f"Tranco={str(tranco_rank):>7s} | Target={anchor_score:.0f}",
                flush=True,
            )
        except Exception as exc:
            print(f"[SKIP] {domain}: {exc}", flush=True)
        time.sleep(1.5)

    df = pd.DataFrame(rows)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False)
    print(f"Saved {len(df)} real domain benchmark records to {csv_path}", flush=True)
    return df


def compute_domain_baseline_stats(X_train: pd.DataFrame) -> dict[str, Any]:
    stats: dict[str, Any] = {}
    for col in DRIFT_COLS:
        vals = X_train[col].to_numpy(dtype=float)
        edges = np.histogram_bin_edges(vals, bins=6)
        counts, _ = np.histogram(vals, bins=edges)
        props = np.clip(counts / max(counts.sum(), 1), 1e-6, None)
        stats[col] = {
            "edges": [round(float(e), 5) for e in edges],
            "expected_proportions": [round(float(p), 6) for p in props],
            "train_mean": round(float(np.mean(vals)), 3),
            "train_std": round(float(np.std(vals)), 3),
        }
    return stats


def train_calibrated_model(df: pd.DataFrame) -> None:
    set_seed(SEED)
    X = df[DOMAIN_FEATURE_COLUMNS]
    y = df["authority_score"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.22, random_state=SEED, stratify=df["tier_group"]
    )

    cv = KFold(n_splits=5, shuffle=True, random_state=SEED)
    candidates = {
        "Ridge": Pipeline([("scaler", StandardScaler()), ("model", Ridge(alpha=8.0, random_state=SEED))]),
        "RandomForest": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("model", RandomForestRegressor(n_estimators=200, max_depth=5, min_samples_leaf=2, random_state=SEED)),
            ]
        ),
        "ExtraTrees": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("model", ExtraTreesRegressor(n_estimators=200, max_depth=5, min_samples_leaf=2, random_state=SEED)),
            ]
        ),
        "GradientBoosting": Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "model",
                    GradientBoostingRegressor(
                        n_estimators=80, max_depth=2, subsample=0.8, learning_rate=0.05, random_state=SEED
                    ),
                ),
            ]
        ),
    }

    cv_results = []
    best_name = ""
    best_mae = float("inf")
    for name, pipe in candidates.items():
        neg_mae = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="neg_mean_absolute_error")
        r2_scores = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="r2")
        mean_mae = float(-neg_mae.mean())
        mean_r2 = float(r2_scores.mean())
        cv_results.append(
            {
                "model": name,
                "cv_mae_mean": round(mean_mae, 3),
                "cv_mae_std": round(float(neg_mae.std()), 3),
                "cv_r2_mean": round(mean_r2, 3),
            }
        )
        print(f"[CV] {name:18s} | MAE={mean_mae:.3f} | R2={mean_r2:.3f}", flush=True)
        if mean_mae < best_mae:
            best_mae = mean_mae
            best_name = name

    winning_pipe = candidates[best_name]
    winning_pipe.fit(X_train, y_train)
    preds = np.clip(winning_pipe.predict(X_test), 1.0, 99.0)

    test_mae = float(mean_absolute_error(y_test, preds))
    test_rmse = float(root_mean_squared_error(y_test, preds))
    test_r2 = float(r2_score(y_test, preds))
    rho, _ = spearmanr(y_test, preds)

    print(
        f"[TEST] Winner={best_name} | MAE={test_mae:.2f} | RMSE={test_rmse:.2f} "
        f"| R2={test_r2:.3f} | Spearman={rho:.3f}",
        flush=True,
    )

    model_dir = API_DIR / "model_files"
    model_dir.mkdir(parents=True, exist_ok=True)
    model_path = model_dir / "domain_authority_pipeline.joblib"
    joblib.dump(winning_pipe, model_path)

    baseline_stats = compute_domain_baseline_stats(X_train)
    with open(model_dir / "domain_baseline_stats.json", "w", encoding="utf-8") as f:
        json.dump(baseline_stats, f, indent=2)

    metadata = {
        "model_version": "gpq-domain-2.1.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "benchmark_domains_count": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "feature_columns": DOMAIN_FEATURE_COLUMNS,
        "winning_model": best_name,
        "cv_comparison": cv_results,
        "test_metrics": {
            "mae": round(test_mae, 3),
            "rmse": round(test_rmse, 3),
            "r2": round(test_r2, 3),
            "spearman_rho": round(float(rho), 3),
        },
        "held_out_predictions": [
            {
                "domain": str(df.loc[idx, "domain"]),
                "tier_group": str(df.loc[idx, "tier_group"]),
                "anchor": float(y_test.loc[idx]),
                "predicted": round(float(pred), 1),
            }
            for idx, pred in zip(y_test.index, preds)
        ],
    }
    with open(model_dir / "domain_model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    export_all_models(model_dir)
    print("Saved calibrated domain authority pipeline, pure-JSON models & metadata.", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train calibrated domain authority model.")
    parser.add_argument(
        "--retrain-only",
        action="store_true",
        help="Reuse existing data/domain_authority_benchmark.csv without re-fetching external APIs.",
    )
    args = parser.parse_args()

    csv_path = ROOT / "data" / "domain_authority_benchmark.csv"
    if args.retrain_only and csv_path.exists():
        df = pd.read_csv(csv_path)
    else:
        df = collect_benchmark_dataset(csv_path)
    if len(df) < 20:
        raise RuntimeError(f"Expected >= 20 reachable benchmark domains, got {len(df)}")
    train_calibrated_model(df)


if __name__ == "__main__":
    main()
