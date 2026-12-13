"""Zero-dependency pure-Python inference runtime for exported scikit-learn models.

Eliminates numpy, scipy, pandas, and scikit-learn from the Vercel Serverless
Lambda runtime (< 35 MB total bundle, < 0.2s cold start, zero pickle skew)
while reproducing sklearn predict/predict_proba outputs cleanly.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

_TOKEN_RE = re.compile(r"(?u)\b\w\w+\b")


def _build_tfidf_vector(
    text: str,
    vocab: dict[str, int],
    idf: list[float],
    stop_words: set[str],
    ngram_range: tuple[int, int] = (1, 2),
) -> list[float]:
    n_vocab = len(idf)
    vec = [0.0] * n_vocab
    unigrams = [tok for tok in _TOKEN_RE.findall(text.lower()) if tok not in stop_words]
    tokens = list(unigrams) if ngram_range[0] == 1 else []
    if ngram_range[1] >= 2 and len(unigrams) >= 2:
        for i in range(len(unigrams) - 1):
            tokens.append(f"{unigrams[i]} {unigrams[i + 1]}")

    for tok in tokens:
        idx = vocab.get(tok)
        if idx is not None:
            vec[idx] += 1.0

    # Multiply raw TF by smooth IDF and L2 normalize
    sq_sum = 0.0
    for i in range(n_vocab):
        if vec[i] != 0.0:
            v = vec[i] * idf[i]
            vec[i] = v
            sq_sum += v * v

    if sq_sum > 0.0:
        inv_norm = 1.0 / math.sqrt(sq_sum)
        for i in range(n_vocab):
            if vec[i] != 0.0:
                vec[i] *= inv_norm
    return vec


def _transform_article_features(
    row: dict[str, Any], prep: dict[str, Any]
) -> list[float]:
    stop_words = set(prep["stop_words"])
    tfidf_vec = _build_tfidf_vector(
        text=str(row.get("combined_text", "")),
        vocab=prep["vocab"],
        idf=prep["idf"],
        stop_words=stop_words,
        ngram_range=(int(prep["ngram_min"]), int(prep["ngram_max"])),
    )

    num_cols: list[str] = prep["numeric_columns"]
    means: list[float] = prep["scaler_mean"]
    scales: list[float] = prep["scaler_scale"]
    num_vec: list[float] = []
    for col, m, s in zip(num_cols, means, scales):
        val = float(row.get(col, 0.0))
        num_vec.append((val - m) / s if s != 0.0 else (val - m))

    niche = str(row.get("niche", ""))
    cat_vec = [1.0 if cat == niche else 0.0 for cat in prep["categories"]]
    return [*tfidf_vec, *num_vec, *cat_vec]


def _walk_tree(tree: dict[str, Any], x: list[float]) -> Any:
    left: list[int] = tree["left"]
    right: list[int] = tree["right"]
    feat: list[int] = tree["feature"]
    thresh: list[float] = tree["threshold"]
    values: list[Any] = tree["values"]
    node = 0
    while left[node] != -1:
        f_idx = feat[node]
        node = left[node] if x[f_idx] <= thresh[node] else right[node]
    return values[node]


class PureAcceptanceModel:
    def __init__(self, spec: dict[str, Any]) -> None:
        self.spec = spec
        self.prep = spec["preprocessor"]
        self.coef: list[float] = spec["coef"]
        self.intercept: float = float(spec["intercept"])

    @classmethod
    def from_json(cls, path: Path) -> "PureAcceptanceModel":
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    def predict_proba_row(self, row: dict[str, Any]) -> tuple[float, float]:
        x = _transform_article_features(row, self.prep)
        z = self.intercept + sum(c * v for c, v in zip(self.coef, x) if v != 0.0)
        z = max(-500.0, min(500.0, z))
        p1 = 1.0 / (1.0 + math.exp(-z))
        return (1.0 - p1, p1)


class PureEngagementModel:
    def __init__(self, spec: dict[str, Any]) -> None:
        self.spec = spec
        self.prep = spec["preprocessor"]
        self.trees: list[dict[str, Any]] = spec["trees"]
        self.n_classes: int = int(spec["n_classes"])

    @classmethod
    def from_json(cls, path: Path) -> "PureEngagementModel":
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    def predict_proba_row(self, row: dict[str, Any]) -> list[float]:
        x = _transform_article_features(row, self.prep)
        totals = [0.0] * self.n_classes
        for tree in self.trees:
            leaf_probs = _walk_tree(tree, x)
            for k in range(self.n_classes):
                totals[k] += float(leaf_probs[k])
        n_trees = max(1, len(self.trees))
        return [t / n_trees for t in totals]


class PureDomainAuthorityModel:
    def __init__(self, spec: dict[str, Any]) -> None:
        self.spec = spec
        self.feature_columns: list[str] = spec["feature_columns"]
        self.means: list[float] = spec["scaler_mean"]
        self.scales: list[float] = spec["scaler_scale"]
        self.init_value: float = float(spec["init_value"])
        self.learning_rate: float = float(spec["learning_rate"])
        self.trees: list[dict[str, Any]] = spec["trees"]

    @classmethod
    def from_json(cls, path: Path) -> "PureDomainAuthorityModel":
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    def predict_row(self, feats: dict[str, Any]) -> float:
        x: list[float] = []
        for col, m, s in zip(self.feature_columns, self.means, self.scales):
            val = float(feats.get(col, 0.0))
            x.append((val - m) / s if s != 0.0 else (val - m))
        score = self.init_value
        for tree in self.trees:
            score += self.learning_rate * float(_walk_tree(tree, x))
        return score
