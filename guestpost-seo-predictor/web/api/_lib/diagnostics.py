"""SEO editorial diagnostics and Stage 8 PSI drift detection (pure Python stdlib)."""

from __future__ import annotations

import math
from typing import Any


def build_seo_diagnostics(features: dict[str, Any]) -> list[dict[str, str]]:
    """Produce actionable editorial & SEO checks for a pitched guest post."""
    diagnostics: list[dict[str, str]] = []

    wc = int(features["word_count"])
    if wc >= 800:
        diagnostics.append(
            {
                "metric": "Article Depth",
                "value": f"{wc} words",
                "status": "pass",
                "recommendation": "Strong long-form depth suitable for organic ranking.",
            }
        )
    elif wc >= 500:
        diagnostics.append(
            {
                "metric": "Article Depth",
                "value": f"{wc} words",
                "status": "warning",
                "recommendation": "Borderline length; expanding to 800+ words improves acceptance odds.",
            }
        )
    else:
        diagnostics.append(
            {
                "metric": "Article Depth",
                "value": f"{wc} words",
                "status": "fail",
                "recommendation": "Thin draft (< 500 words). Add substantive analysis and examples.",
            }
        )

    h2 = int(features["h2_count"])
    if h2 >= 3:
        diagnostics.append(
            {
                "metric": "Heading Structure",
                "value": f"{h2} H2 / {features['h3_count']} H3",
                "status": "pass",
                "recommendation": "Well-structured scannable hierarchy.",
            }
        )
    elif h2 >= 1:
        diagnostics.append(
            {
                "metric": "Heading Structure",
                "value": f"{h2} H2 / {features['h3_count']} H3",
                "status": "warning",
                "recommendation": "Add at least 3 descriptive H2 sections for better readability.",
            }
        )
    else:
        diagnostics.append(
            {
                "metric": "Heading Structure",
                "value": "0 H2 headings",
                "status": "fail",
                "recommendation": "Missing ## / <h2> section headings; break up body text.",
            }
        )

    tl = int(features["title_length"])
    if 42 <= tl <= 72:
        diagnostics.append(
            {
                "metric": "Headline SEO Length",
                "value": f"{tl} chars",
                "status": "pass",
                "recommendation": "Optimal SERP title length (42-72 characters).",
            }
        )
    else:
        diagnostics.append(
            {
                "metric": "Headline SEO Length",
                "value": f"{tl} chars",
                "status": "warning",
                "recommendation": "Aim for 45-68 characters to avoid SERP truncation.",
            }
        )

    flesch = float(features["flesch_reading_ease"])
    if 40.0 <= flesch <= 78.0:
        diagnostics.append(
            {
                "metric": "Readability (Flesch)",
                "value": f"{flesch:.1f}",
                "status": "pass",
                "recommendation": "Clear, accessible editorial readability.",
            }
        )
    else:
        diagnostics.append(
            {
                "metric": "Readability (Flesch)",
                "value": f"{flesch:.1f}",
                "status": "warning",
                "recommendation": "Adjust sentence length so Flesch score sits between 40 and 75.",
            }
        )

    promo = int(features["promotional_backlinks"])
    per_500 = float(features["backlink_per_500w"])
    if promo <= 2 and per_500 <= 1.5:
        diagnostics.append(
            {
                "metric": "Backlink Hygiene",
                "value": f"{promo} promo ({per_500:.2f}/500w)",
                "status": "pass",
                "recommendation": "Link profile looks natural and non-promotional.",
            }
        )
    elif promo <= 3 and per_500 <= 2.2:
        diagnostics.append(
            {
                "metric": "Backlink Hygiene",
                "value": f"{promo} promo ({per_500:.2f}/500w)",
                "status": "warning",
                "recommendation": "Trim promotional backlinks or balance with external authority citations.",
            }
        )
    else:
        diagnostics.append(
            {
                "metric": "Backlink Hygiene",
                "value": f"{promo} promo ({per_500:.2f}/500w)",
                "status": "fail",
                "recommendation": "Excessive commercial backlinks; most publishers cap at 1-2.",
            }
        )

    kwd = float(features["keyword_density_pct"])
    if 0.4 <= kwd <= 2.8:
        diagnostics.append(
            {
                "metric": "Keyword Density",
                "value": f"{kwd:.2f}%",
                "status": "pass",
                "recommendation": "Natural target keyword frequency.",
            }
        )
    elif kwd <= 3.8:
        diagnostics.append(
            {
                "metric": "Keyword Density",
                "value": f"{kwd:.2f}%",
                "status": "warning",
                "recommendation": "Slightly elevated keyword repetition; use semantic variations.",
            }
        )
    else:
        diagnostics.append(
            {
                "metric": "Keyword Density",
                "value": f"{kwd:.2f}%",
                "status": "fail",
                "recommendation": "Keyword stuffing risk (>3.8%). Rewrite naturally.",
            }
        )

    spam_hits = int(features["spam_phrase_hits"])
    subj = float(features["sentiment_subjectivity"])
    if spam_hits == 0 and subj <= 0.55:
        diagnostics.append(
            {
                "metric": "Editorial Tone & Spam",
                "value": f"Subj {subj:.2f} | {spam_hits} flags",
                "status": "pass",
                "recommendation": "Objective, evidence-led editorial voice.",
            }
        )
    elif spam_hits == 0:
        diagnostics.append(
            {
                "metric": "Editorial Tone & Spam",
                "value": f"Subj {subj:.2f} | 0 flags",
                "status": "warning",
                "recommendation": "Tone sounds promotional; replace superlatives with data/citations.",
            }
        )
    else:
        diagnostics.append(
            {
                "metric": "Editorial Tone & Spam",
                "value": f"Subj {subj:.2f} | {spam_hits} spam flags",
                "status": "fail",
                "recommendation": "Contains promotional/spam trigger phrases (e.g. 'click here', 'guaranteed').",
            }
        )

    return diagnostics


def evaluate_website_requirements(
    features: dict[str, Any],
    reqs: dict[str, Any],
    acceptance_prob: float,
) -> tuple[int, bool, str, list[dict[str, Any]]]:
    """Check whether the article draft meets target website editorial requirements."""
    wc = int(features["word_count"])
    min_wc = int(reqs.get("min_word_count", 850))
    promo = int(features["promotional_backlinks"])
    max_promo = int(reqs.get("max_promo_backlinks", 2))
    h2 = int(features["h2_count"])
    min_h2 = int(reqs.get("min_h2_count", 3))
    auth = int(features["external_authority_links"])
    min_auth = int(reqs.get("min_authority_links", 2))
    flesch = float(features["flesch_reading_ease"])
    min_flesch = float(reqs.get("min_flesch_score", 40.0))
    kwd = float(features["keyword_density_pct"])
    max_kwd = float(reqs.get("max_keyword_density_pct", 2.8))
    has_bio = bool(features["has_author_bio"])
    req_bio = bool(reqs.get("require_author_bio", True))
    has_meta = bool(features["meta_description_present"])
    req_meta = bool(reqs.get("require_meta_description", True))
    spam_hits = int(features["spam_phrase_hits"])

    checks: list[dict[str, Any]] = [
        {
            "requirement": "Minimum Word Count",
            "target": f">= {min_wc} words",
            "actual": f"{wc} words",
            "met": wc >= min_wc,
            "detail": (
                "Meets target site depth."
                if wc >= min_wc
                else f"Add {min_wc - wc} more words to reach target."
            ),
        },
        {
            "requirement": "Promotional Backlink Cap",
            "target": f"<= {max_promo} links",
            "actual": f"{promo} links",
            "met": promo <= max_promo,
            "detail": (
                "Within publisher link tolerance."
                if promo <= max_promo
                else f"Remove {promo - max_promo} commercial link(s)."
            ),
        },
        {
            "requirement": "Section Heading Structure",
            "target": f">= {min_h2} H2s",
            "actual": f"{h2} H2s",
            "met": h2 >= min_h2,
            "detail": (
                "Clean scannable layout."
                if h2 >= min_h2
                else f"Add {min_h2 - h2} more ## H2 subheading(s)."
            ),
        },
        {
            "requirement": "Authority Citations",
            "target": f">= {min_auth} citations",
            "actual": f"{auth} links",
            "met": auth >= min_auth,
            "detail": (
                "Well-supported claims."
                if auth >= min_auth
                else f"Include {min_auth - auth} non-promotional source link(s)."
            ),
        },
        {
            "requirement": "Readability & Keyword Hygiene",
            "target": f"Flesch >= {min_flesch:.0f}, KW <= {max_kwd:.1f}%",
            "actual": f"Flesch {flesch:.1f}, KW {kwd:.1f}%",
            "met": flesch >= min_flesch and kwd <= max_kwd and spam_hits == 0,
            "detail": (
                "Natural editorial tone."
                if (flesch >= min_flesch and kwd <= max_kwd and spam_hits == 0)
                else "Simplify long sentences, lower keyword repetition, or remove hype phrases."
            ),
        },
        {
            "requirement": "Author Bio & Meta Description",
            "target": (
                "Bio + Meta"
                if (req_bio and req_meta)
                else ("Bio" if req_bio else ("Meta" if req_meta else "Optional"))
            ),
            "actual": f"Bio: {'Yes' if has_bio else 'No'} · Meta: {'Yes' if has_meta else 'No'}",
            "met": (has_bio or not req_bio) and (has_meta or not req_meta),
            "detail": (
                "Submission metadata complete."
                if ((has_bio or not req_bio) and (has_meta or not req_meta))
                else "Attach missing author bio / meta description."
            ),
        },
    ]

    passed_count = sum(1 for c in checks if c["met"])
    req_ratio = passed_count / len(checks)
    readiness_score = int(
        round(max(0.0, min(100.0, (0.55 * req_ratio + 0.45 * acceptance_prob) * 100.0)))
    )
    is_perfect = passed_count == len(checks) and acceptance_prob >= 0.65

    if is_perfect:
        verdict = "Perfect — Meets Target Website Requirements"
    elif passed_count >= len(checks) - 1 and acceptance_prob >= 0.50:
        verdict = "Almost Ready — Minor Tweaks Needed"
    else:
        verdict = "Needs Revision — Fails Website Rules"

    return readiness_score, is_perfect, verdict, checks


def compute_psi_from_baseline(
    edges: list[float], expected_props: list[float], live_values: list[float]
) -> float:
    """Compute Population Stability Index (PSI) in pure Python."""
    if not live_values or len(edges) < 2:
        return 0.0
    bin_edges = [float(e) for e in edges]
    bin_edges[0] = min(bin_edges[0], min(live_values) - 1e-6)
    bin_edges[-1] = max(bin_edges[-1], max(live_values) + 1e-6)

    n_bins = len(bin_edges) - 1
    counts = [0] * n_bins
    for val in live_values:
        for i in range(n_bins):
            lo, hi = bin_edges[i], bin_edges[i + 1]
            if (i < n_bins - 1 and lo <= val < hi) or (i == n_bins - 1 and lo <= val <= hi):
                counts[i] += 1
                break

    e_raw = [max(float(p), 1e-6) for p in expected_props[:n_bins]]
    e_sum = sum(e_raw) or 1.0
    e_norm = [v / e_sum for v in e_raw]

    total = max(sum(counts), 1)
    psi = 0.0
    for c, e_p in zip(counts, e_norm):
        a_p = max(c / total, 1e-6)
        psi += (a_p - e_p) * math.log(a_p / e_p)
    return float(psi)


def compute_drift_report(
    baseline_stats: dict[str, Any],
    live_rows: list[dict[str, float]],
    threshold: float = 0.25,
) -> dict[str, Any]:
    """Compute PSI per monitored numeric feature (Listing 16.2)."""
    if not live_rows:
        return {
            "sample_size": 0,
            "psi": {col: 0.0 for col in baseline_stats},
            "status_by_feature": {col: "insufficient_data" for col in baseline_stats},
            "drifted_features": [],
            "retrain_recommended": False,
        }

    psi_scores: dict[str, float] = {}
    status_by_feature: dict[str, str] = {}
    for col, ref in baseline_stats.items():
        vals = [float(r[col]) for r in live_rows if col in r and r[col] is not None]
        score = compute_psi_from_baseline(
            ref["edges"], ref["expected_proportions"], vals
        )
        psi_scores[col] = round(score, 4)
        if score < 0.10:
            status_by_feature[col] = "stable"
        elif score <= threshold:
            status_by_feature[col] = "moderate_shift"
        else:
            status_by_feature[col] = "significant_drift"

    drifted = {k: v for k, v in psi_scores.items() if v > threshold}
    return {
        "sample_size": len(live_rows),
        "psi": psi_scores,
        "status_by_feature": status_by_feature,
        "drifted_features": sorted(drifted, key=drifted.get, reverse=True),
        "retrain_recommended": bool(drifted),
    }
