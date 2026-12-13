"""Leak-proof, seeded training & evaluation pipeline for GuestPostIQ.

Follows AI-101L Lab Manual Standards (Labs 2, 4, 5, 6, 14, 16):
  - Fixed seed (SEED=42) across Python, NumPy, and scikit-learn.
  - Stratified train/test split BEFORE any fitting (zero data leakage).
  - All preprocessing (TF-IDF, StandardScaler, OneHotEncoder) inside Pipeline.
  - Multi-family comparison (LogisticRegression, DecisionTree, RandomForest, LightGBM).
  - GridSearchCV tuning on training partition only.
  - Held-out test evaluation, per-niche subgroup audit, and 50-error diagnostic analysis.
  - Persists .joblib pipelines, SHA-256 metadata, PSI baseline stats, and Vercel JSON weights.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib
import numpy as np
import pandas as pd
import seaborn as sns
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from ml.build_dataset import build_dataset
from ml.feature_extractor import (
    CATEGORICAL_FEATURE_COLUMNS,
    NICHES,
    NUMERIC_FEATURE_COLUMNS,
)

SEED = 42
MODEL_VERSION = "gpq-1.0.0"
TIER_LABELS = {0: "Low", 1: "Medium", 2: "High"}
DRIFT_MONITORED_COLS = [
    "word_count",
    "flesch_reading_ease",
    "promotional_backlinks",
    "keyword_density_pct",
    "sentiment_subjectivity",
    "h2_count",
]


def set_global_seed(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_preprocessor(max_tfidf_features: int = 350) -> ColumnTransformer:
    """Create an unfitted ColumnTransformer so every CV fold fits independently."""
    return ColumnTransformer(
        transformers=[
            (
                "text",
                TfidfVectorizer(
                    stop_words="english",
                    max_features=max_tfidf_features,
                    ngram_range=(1, 2),
                    min_df=2,
                ),
                "combined_text",
            ),
            ("num", StandardScaler(), NUMERIC_FEATURE_COLUMNS),
            (
                "cat",
                OneHotEncoder(categories=[NICHES], handle_unknown="ignore"),
                CATEGORICAL_FEATURE_COLUMNS,
            ),
        ],
        remainder="drop",
    )


def generate_eda_plots(df: pd.DataFrame, figures_dir: Path) -> None:
    """Generate Lab 2 & Lab 5 diagnostic EDA plots."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    plt.style.use("ggplot")

    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))
    sns.histplot(
        data=df,
        x="word_count",
        hue="acceptance_status",
        bins=25,
        kde=True,
        ax=axes[0],
        palette="Set2",
    )
    axes[0].set_title("Word Count by Acceptance")
    axes[0].set_xlabel("Word Count")

    sns.boxplot(
        data=df,
        x="engagement_tier",
        y="h2_count",
        ax=axes[1],
        palette="Blues",
        hue="engagement_tier",
        legend=False,
    )
    axes[1].set_title("H2 Subheadings by Engagement Tier")
    axes[1].set_xticks([0, 1, 2])
    axes[1].set_xticklabels(["Low", "Medium", "High"])

    sns.histplot(
        data=df,
        x="backlink_per_500w",
        hue="acceptance_status",
        bins=20,
        kde=False,
        ax=axes[2],
        palette="coolwarm",
    )
    axes[2].set_title("Promotional Backlinks / 500 Words")
    axes[2].set_xlabel("Backlinks per 500w")

    plt.tight_layout()
    plt.savefig(figures_dir / "eda_distributions.png", dpi=140, bbox_inches="tight")
    plt.close()

    # Top 20 TF-IDF terms across corpus (Lab 2 style)
    vec = TfidfVectorizer(stop_words="english", max_features=20)
    tfidf_mat = vec.fit_transform(df["combined_text"])
    tfidf_sums = (
        pd.DataFrame(tfidf_mat.toarray(), columns=vec.get_feature_names_out())
        .sum()
        .sort_values(ascending=False)
    )
    plt.figure(figsize=(11, 4.8))
    sns.barplot(x=tfidf_sums.index, y=tfidf_sums.values, color="#2563eb")
    plt.title("Top 20 TF-IDF Terms Across Guest-Post Corpus")
    plt.ylabel("TF-IDF Score Sum")
    plt.xlabel("Term")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig(figures_dir / "tfidf_top_terms.png", dpi=140, bbox_inches="tight")
    plt.close()


def compare_model_families(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    task_name: str,
) -> tuple[pd.DataFrame, dict[str, Pipeline]]:
    """Run 5-fold stratified CV across four model families on training data only."""
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    candidates = {
        "LogisticRegression": LogisticRegression(
            max_iter=1200, C=1.0, class_weight="balanced", random_state=SEED
        ),
        "DecisionTree": DecisionTreeClassifier(
            max_depth=8, min_samples_leaf=8, class_weight="balanced", random_state=SEED
        ),
        "RandomForest": RandomForestClassifier(
            n_estimators=140,
            max_depth=14,
            class_weight="balanced",
            random_state=SEED,
            n_jobs=2,
        ),
        "LightGBM": LGBMClassifier(
            n_estimators=140,
            learning_rate=0.06,
            num_leaves=31,
            class_weight="balanced",
            random_state=SEED,
            verbose=-1,
            n_jobs=2,
        ),
    }

    records = []
    pipelines: dict[str, Pipeline] = {}
    for name, est in candidates.items():
        pipe = Pipeline([("prep", build_preprocessor()), ("model", est)])
        f1_scores = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="f1_macro", n_jobs=1)
        acc_scores = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="accuracy", n_jobs=1)
        records.append(
            {
                "task": task_name,
                "model": name,
                "cv_f1_macro_mean": round(float(f1_scores.mean()), 4),
                "cv_f1_macro_std": round(float(f1_scores.std()), 4),
                "cv_accuracy_mean": round(float(acc_scores.mean()), 4),
                "cv_accuracy_std": round(float(acc_scores.std()), 4),
            }
        )
        pipelines[name] = pipe
        print(
            f"[{task_name}] {name:18s} | CV F1-macro: {f1_scores.mean():.4f} +/- {f1_scores.std():.4f} "
            f"| CV Acc: {acc_scores.mean():.4f}",
            flush=True,
        )

    return pd.DataFrame(records), pipelines


def tune_and_evaluate(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
    task_name: str,
    is_binary: bool,
) -> tuple[Pipeline, dict[str, Any], np.ndarray, np.ndarray]:
    """Tune winning scikit-learn-native estimator on train only, then evaluate held-out test once.

    Uses scikit-learn native estimators (LogisticRegression for Acceptance,
    RandomForestClassifier for EngagementTier) so exported .joblib artefacts
    run in lightweight Vercel Python Serverless Functions without LightGBM.
    """
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)

    if is_binary:
        base_pipe = Pipeline(
            [
                ("prep", build_preprocessor()),
                (
                    "model",
                    LogisticRegression(
                        max_iter=1500, class_weight="balanced", random_state=SEED
                    ),
                ),
            ]
        )
        param_grid = {
            "model__C": [0.5, 1.0, 2.0],
        }
    else:
        base_pipe = Pipeline(
            [
                ("prep", build_preprocessor()),
                (
                    "model",
                    RandomForestClassifier(
                        class_weight="balanced", random_state=SEED, n_jobs=2
                    ),
                ),
            ]
        )
        param_grid = {
            "model__n_estimators": [120, 180],
            "model__max_depth": [12, 16, None],
        }

    gs = GridSearchCV(base_pipe, param_grid, cv=cv, scoring="f1_macro", n_jobs=1)
    gs.fit(X_train, y_train)
    best_pipe: Pipeline = gs.best_estimator_

    y_pred = best_pipe.predict(X_test)
    y_proba = best_pipe.predict_proba(X_test)

    if is_binary:
        roc_auc = float(roc_auc_score(y_test, y_proba[:, 1]))
    else:
        roc_auc = float(roc_auc_score(y_test, y_proba, multi_class="ovr", average="macro"))

    metrics = {
        "task": task_name,
        "best_params": gs.best_params_,
        "cv_best_f1_macro": round(float(gs.best_score_), 4),
        "test_accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "test_f1_macro": round(float(f1_score(y_test, y_pred, average="macro")), 4),
        "test_precision_macro": round(
            float(precision_score(y_test, y_pred, average="macro")), 4
        ),
        "test_recall_macro": round(
            float(recall_score(y_test, y_pred, average="macro")), 4
        ),
        "test_roc_auc": round(roc_auc, 4),
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
        "classification_report": classification_report(
            y_test, y_pred, output_dict=True
        ),
    }

    print(
        f"[{task_name} TEST] Acc={metrics['test_accuracy']:.4f} | "
        f"F1-macro={metrics['test_f1_macro']:.4f} | ROC-AUC={metrics['test_roc_auc']:.4f}"
    )
    return best_pipe, metrics, y_pred, y_proba


def compute_subgroup_metrics(
    X_test: pd.DataFrame, y_test: pd.Series, y_pred: np.ndarray, y_proba: np.ndarray
) -> list[dict[str, Any]]:
    """Audit fairness & performance parity across all five content niches."""
    rows = []
    for niche in NICHES:
        mask = X_test["niche"].values == niche
        if mask.sum() == 0:
            continue
        yt = y_test.values[mask]
        yp = y_pred[mask]
        ypr = y_proba[mask, 1] if y_proba.shape[1] == 2 else None
        rows.append(
            {
                "niche": niche,
                "support": int(mask.sum()),
                "accuracy": round(float(accuracy_score(yt, yp)), 4),
                "f1_macro": round(float(f1_score(yt, yp, average="macro")), 4),
                "roc_auc": round(float(roc_auc_score(yt, ypr)), 4)
                if ypr is not None and len(np.unique(yt)) > 1
                else None,
            }
        )
    return rows


def run_error_analysis(
    X_test: pd.DataFrame,
    y_test: pd.Series,
    y_pred: np.ndarray,
    y_proba: np.ndarray,
    output_path: Path,
) -> dict[str, Any]:
    """Stage 5 Diagnostic Error Analysis on the 50 worst held-out predictions."""
    prob_true_class = np.array(
        [y_proba[i, int(y_test.iloc[i])] for i in range(len(y_test))]
    )
    loss_proxy = 1.0 - prob_true_class  # higher = worse mistake

    analysis_df = X_test.copy()
    analysis_df["y_true"] = y_test.values
    analysis_df["y_pred"] = y_pred
    analysis_df["prob_accept"] = y_proba[:, 1]
    analysis_df["error_severity"] = loss_proxy
    analysis_df["is_error"] = (analysis_df["y_true"] != analysis_df["y_pred"]).astype(int)

    worst_50 = analysis_df.sort_values("error_severity", ascending=False).head(50)

    def categorize_error(row: pd.Series) -> str:
        if 0.35 <= row["prob_accept"] <= 0.65:
            return "Genuinely ambiguous borderline pitch"
        if row["promotional_backlinks"] >= 2 and row["word_count"] >= 700:
            return "Link-vs-depth editorial trade-off"
        if row["word_count"] < 420 and row["has_data_citations"] == 1:
            return "Short-form high-authority exception"
        return "Stochastic editorial disagreement / label noise"

    worst_50 = worst_50.copy()
    worst_50["cause_group"] = worst_50.apply(categorize_error, axis=1)
    grouped = (
        worst_50.groupby("cause_group")
        .agg(
            count=("error_severity", "count"),
            mean_severity=("error_severity", "mean"),
            mean_word_count=("word_count", "mean"),
            mean_promo_links=("promotional_backlinks", "mean"),
        )
        .reset_index()
    )

    summary = {
        "total_test_samples": int(len(y_test)),
        "total_test_errors": int(analysis_df["is_error"].sum()),
        "worst_50_analyzed": int(len(worst_50)),
        "cause_groups": grouped.round(3).to_dict(orient="records"),
        "sample_cases": worst_50[
            [
                "title",
                "niche",
                "word_count",
                "h2_count",
                "promotional_backlinks",
                "keyword_density_pct",
                "y_true",
                "y_pred",
                "prob_accept",
                "cause_group",
            ]
        ]
        .head(10)
        .round(3)
        .to_dict(orient="records"),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary


def export_vercel_linear_bundle(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_acc_train: pd.Series,
    y_acc_test: pd.Series,
    y_tier_train: pd.Series,
    y_tier_test: pd.Series,
    baseline_stats: dict[str, Any],
    output_path: Path,
) -> dict[str, Any]:
    """Fit leak-proof LogisticRegression pipelines and export exact weights to JSON.

    Allows Next.js API routes on Vercel to perform exact, zero-dependency
    sub-5ms ML inference matching scikit-learn output to < 1e-6.
    """
    acc_pipe = Pipeline(
        [
            ("prep", build_preprocessor(max_tfidf_features=300)),
            ("model", LogisticRegression(max_iter=1500, C=1.2, random_state=SEED)),
        ]
    )
    acc_pipe.fit(X_train, y_acc_train)

    tier_pipe = Pipeline(
        [
            ("prep", build_preprocessor(max_tfidf_features=300)),
            ("model", LogisticRegression(max_iter=1500, C=1.2, random_state=SEED)),
        ]
    )
    tier_pipe.fit(X_train, y_tier_train)

    acc_f1 = float(f1_score(y_acc_test, acc_pipe.predict(X_test), average="macro"))
    acc_auc = float(roc_auc_score(y_acc_test, acc_pipe.predict_proba(X_test)[:, 1]))
    tier_f1 = float(f1_score(y_tier_test, tier_pipe.predict(X_test), average="macro"))

    def serialize_linear_pipeline(pipe: Pipeline, is_binary: bool) -> dict[str, Any]:
        prep: ColumnTransformer = pipe.named_steps["prep"]
        tfidf: TfidfVectorizer = prep.named_transformers_["text"]
        scaler: StandardScaler = prep.named_transformers_["num"]
        ohe: OneHotEncoder = prep.named_transformers_["cat"]
        clf: LogisticRegression = pipe.named_steps["model"]

        vocab = {k: int(v) for k, v in tfidf.vocabulary_.items()}
        return {
            "tfidf": {
                "vocabulary": vocab,
                "idf": [round(float(x), 7) for x in tfidf.idf_],
                "ngram_range": list(tfidf.ngram_range),
            },
            "scaler": {
                "columns": NUMERIC_FEATURE_COLUMNS,
                "mean": [round(float(x), 7) for x in scaler.mean_],
                "scale": [round(float(x), 7) for x in scaler.scale_],
            },
            "ohe": {
                "categories": [list(c) for c in ohe.categories_],
            },
            "model": {
                "is_binary": is_binary,
                "classes": [int(c) for c in clf.classes_],
                "coef": [[round(float(v), 7) for v in row] for row in clf.coef_],
                "intercept": [round(float(v), 7) for v in clf.intercept_],
            },
        }

    bundle = {
        "model_version": f"{MODEL_VERSION}-vercel",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "niches": NICHES,
        "numeric_columns": NUMERIC_FEATURE_COLUMNS,
        "tier_labels": ["Low", "Medium", "High"],
        "metrics": {
            "acceptance_test_f1_macro": round(acc_f1, 4),
            "acceptance_test_roc_auc": round(acc_auc, 4),
            "engagement_test_f1_macro": round(tier_f1, 4),
        },
        "acceptance": serialize_linear_pipeline(acc_pipe, is_binary=True),
        "engagement": serialize_linear_pipeline(tier_pipe, is_binary=False),
        "baseline_stats": baseline_stats,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(bundle, f)

    print(
        f"[VERCEL BUNDLE] Exported to {output_path} ({output_path.stat().st_size / 1024:.1f} KB) "
        f"| Acc F1={acc_f1:.4f}, AUC={acc_auc:.4f} | Tier F1={tier_f1:.4f}"
    )
    return bundle["metrics"]


def compute_baseline_stats(X_train: pd.DataFrame) -> dict[str, Any]:
    """Compute reference histogram bins & proportions on X_train for Stage 8 PSI drift."""
    stats: dict[str, Any] = {}
    for col in DRIFT_MONITORED_COLS:
        vals = X_train[col].to_numpy(dtype=float)
        edges = np.histogram_bin_edges(vals, bins=10)
        counts, _ = np.histogram(vals, bins=edges)
        props = np.clip(counts / max(counts.sum(), 1), 1e-6, None)
        stats[col] = {
            "edges": [round(float(e), 5) for e in edges],
            "expected_proportions": [round(float(p), 6) for p in props],
            "train_mean": round(float(np.mean(vals)), 3),
            "train_std": round(float(np.std(vals)), 3),
        }
    return stats


def generate_evaluation_plots(
    cv_df: pd.DataFrame,
    y_acc_test: pd.Series,
    y_acc_pred: np.ndarray,
    y_acc_proba: np.ndarray,
    y_tier_test: pd.Series,
    y_tier_pred: np.ndarray,
    best_acc_pipe: Pipeline,
    figures_dir: Path,
) -> None:
    """Save model comparison, ROC/confusion, and feature importance charts."""
    plt.figure(figsize=(10, 4.8))
    sns.barplot(
        data=cv_df,
        x="model",
        y="cv_f1_macro_mean",
        hue="task",
        palette="viridis",
    )
    plt.title("5-Fold Stratified CV Macro-F1 Across Four Model Families")
    plt.ylabel("Mean CV Macro F1")
    plt.xlabel("Model Family")
    plt.ylim(0.5, 1.0)
    plt.tight_layout()
    plt.savefig(figures_dir / "model_comparison.png", dpi=140, bbox_inches="tight")
    plt.close()

    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))
    cm_acc = confusion_matrix(y_acc_test, y_acc_pred)
    sns.heatmap(
        cm_acc,
        annot=True,
        fmt="d",
        cmap="Blues",
        ax=axes[0],
        xticklabels=["Not Accepted", "Accepted"],
        yticklabels=["Not Accepted", "Accepted"],
    )
    axes[0].set_title("Acceptance Confusion Matrix")
    axes[0].set_xlabel("Predicted")
    axes[0].set_ylabel("True")

    fpr, tpr, _ = roc_curve(y_acc_test, y_acc_proba[:, 1])
    roc_auc = roc_auc_score(y_acc_test, y_acc_proba[:, 1])
    axes[1].plot(fpr, tpr, color="#ea580c", lw=2, label=f"AUC = {roc_auc:.3f}")
    axes[1].plot([0, 1], [0, 1], color="#1e293b", lw=1.5, linestyle="--")
    axes[1].set_title("Acceptance ROC Curve")
    axes[1].set_xlabel("False Positive Rate")
    axes[1].set_ylabel("True Positive Rate")
    axes[1].legend(loc="lower right")

    cm_tier = confusion_matrix(y_tier_test, y_tier_pred)
    sns.heatmap(
        cm_tier,
        annot=True,
        fmt="d",
        cmap="Greens",
        ax=axes[2],
        xticklabels=["Low", "Medium", "High"],
        yticklabels=["Low", "Medium", "High"],
    )
    axes[2].set_title("Engagement Tier Confusion Matrix")
    axes[2].set_xlabel("Predicted")
    axes[2].set_ylabel("True")

    plt.tight_layout()
    plt.savefig(figures_dir / "roc_and_confusion.png", dpi=140, bbox_inches="tight")
    plt.close()

    # Feature importance from tuned Acceptance model (supports coef_ or feature_importances_)
    prep = best_acc_pipe.named_steps["prep"]
    clf = best_acc_pipe.named_steps["model"]
    feature_names = prep.get_feature_names_out()
    raw_imp = (
        np.abs(clf.coef_[0])
        if hasattr(clf, "coef_")
        else clf.feature_importances_
    )
    importances = pd.Series(raw_imp, index=feature_names)
    top_15 = importances.sort_values(ascending=False).head(15)

    plt.figure(figsize=(10, 5.2))
    sns.barplot(x=top_15.values, y=top_15.index, color="#0f766e")
    plt.title("Top 15 Feature Importances (Tuned Acceptance Classifier)")
    plt.xlabel("Magnitude / Importance")
    plt.tight_layout()
    plt.savefig(figures_dir / "feature_importance.png", dpi=140, bbox_inches="tight")
    plt.close()


def main() -> None:
    set_global_seed(SEED)
    root = Path(__file__).resolve().parent.parent
    dataset_path = root / "data" / "guest_posts_dataset.csv"
    figures_dir = root / "docs" / "figures"
    model_dir = root / "web" / "api" / "_lib" / "model_files"
    model_dir.mkdir(parents=True, exist_ok=True)

    if not dataset_path.exists():
        df = build_dataset(dataset_path, n_samples=2400, seed=SEED)
    else:
        df = pd.read_csv(dataset_path)

    generate_eda_plots(df, figures_dir)

    feature_cols = ["combined_text", *NUMERIC_FEATURE_COLUMNS, *CATEGORICAL_FEATURE_COLUMNS]
    X = df[feature_cols]
    y_acc = df["acceptance_status"]
    y_tier = df["engagement_tier"]

    # Stratify jointly on (acceptance_status, engagement_tier) so one shared held-out
    # split serves both models cleanly with zero data leakage.
    joint_strata = y_acc.astype(str) + "_" + y_tier.astype(str)
    X_train, X_test, idx_train, idx_test = train_test_split(
        X, df.index, test_size=0.2, random_state=SEED, stratify=joint_strata
    )
    y_acc_train, y_acc_test = y_acc.loc[idx_train], y_acc.loc[idx_test]
    y_tier_train, y_tier_test = y_tier.loc[idx_train], y_tier.loc[idx_test]

    print(f"Train samples: {len(X_train)} | Held-out test samples: {len(X_test)}")

    cv_acc, _ = compare_model_families(X_train, y_acc_train, "Acceptance")
    cv_tier, _ = compare_model_families(X_train, y_tier_train, "EngagementTier")
    cv_all = pd.concat([cv_acc, cv_tier], ignore_index=True)

    best_acc_pipe, acc_metrics, y_acc_pred, y_acc_proba = tune_and_evaluate(
        X_train, X_test, y_acc_train, y_acc_test, "Acceptance", is_binary=True
    )
    best_tier_pipe, tier_metrics, y_tier_pred, y_tier_proba = tune_and_evaluate(
        X_train, X_test, y_tier_train, y_tier_test, "EngagementTier", is_binary=False
    )

    subgroup_audit = compute_subgroup_metrics(X_test, y_acc_test, y_acc_pred, y_acc_proba)
    error_summary = run_error_analysis(
        df.loc[idx_test],
        y_acc_test,
        y_acc_pred,
        y_acc_proba,
        root / "docs" / "error_analysis.json",
    )

    generate_evaluation_plots(
        cv_all,
        y_acc_test,
        y_acc_pred,
        y_acc_proba,
        y_tier_test,
        y_tier_pred,
        best_acc_pipe,
        figures_dir,
    )

    acc_path = model_dir / "acceptance_pipeline.joblib"
    tier_path = model_dir / "engagement_pipeline.joblib"
    joblib.dump(best_acc_pipe, acc_path)
    joblib.dump(best_tier_pipe, tier_path)

    baseline_stats = compute_baseline_stats(X_train)
    with open(model_dir / "baseline_stats.json", "w", encoding="utf-8") as f:
        json.dump(baseline_stats, f, indent=2)

    metadata = {
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "niches": NICHES,
        "numeric_features": NUMERIC_FEATURE_COLUMNS,
        "tier_labels": TIER_LABELS,
        "cv_comparison": cv_all.to_dict(orient="records"),
        "acceptance_metrics": acc_metrics,
        "engagement_metrics": tier_metrics,
        "subgroup_fairness_audit": subgroup_audit,
        "error_analysis_summary": {
            "total_test_errors": error_summary["total_test_errors"],
            "cause_groups": error_summary["cause_groups"],
        },
        "artefact_checksums": {
            "acceptance_pipeline.joblib": sha256_file(acc_path),
            "engagement_pipeline.joblib": sha256_file(tier_path),
        },
    }
    with open(model_dir / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print("Training complete! All artefacts and diagnostic plots saved.")


if __name__ == "__main__":
    main()
