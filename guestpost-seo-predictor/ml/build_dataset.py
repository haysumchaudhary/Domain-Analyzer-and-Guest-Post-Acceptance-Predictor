"""Seeded dataset builder for GuestPostIQ (2,400 guest-post & blog pitches).

Constructs a reproducible corpus combining realistic editorial prose across
five content niches with structural SEO, readability, and link-hygiene signals.
Labels represent:
  1) acceptance_status: 1 = ACCEPTED, 0 = NOT_ACCEPTED (Revision Needed / Reject)
  2) engagement_tier: 0 = Low, 1 = Medium, 2 = High organic traffic/engagement tier
"""

from __future__ import annotations

import os
import random
from pathlib import Path

import numpy as np
import pandas as pd

from ml.feature_extractor import NICHES, extract_article_features

SEED = 42

NICHE_TOPICS: dict[str, list[dict[str, str]]] = {
    "Technology & AI": [
        {"kw": "vector database", "sub": "RAG latency optimization", "cite": "Stanford AI Index 2025"},
        {"kw": "API rate limiting", "sub": "token bucket algorithms", "cite": "Cloudflare Engineering Report"},
        {"kw": "edge inference", "sub": "quantized neural networks", "cite": "MLPerf Benchmark Study"},
        {"kw": "kubernetes autoscaling", "sub": "vertical pod rightsizing", "cite": "CNCF Cloud Survey"},
        {"kw": "observability pipelines", "sub": "OpenTelemetry tracing", "cite": "Datadog State of DevOps"},
    ],
    "Digital Marketing & SEO": [
        {"kw": "technical SEO audit", "sub": "Core Web Vitals crawl budget", "cite": "Ahrefs Search Study"},
        {"kw": "topic clusters", "sub": "semantic internal linking", "cite": "Semrush Ranking Factors"},
        {"kw": "schema markup", "sub": "structured JSON-LD rich results", "cite": "Search Engine Land Benchmark"},
        {"kw": "link building outreach", "sub": "digital PR editorial mentions", "cite": "BuzzSumo Content Report"},
        {"kw": "content decay", "sub": "historical post refreshing", "cite": "HubSpot Traffic Analysis"},
    ],
    "SaaS & Business": [
        {"kw": "net revenue retention", "sub": "expansion MRR cohorts", "cite": "OpenView SaaS Benchmarks"},
        {"kw": "product-led growth", "sub": "self-serve onboarding activation", "cite": "ChartMogul Retention Study"},
        {"kw": "B2B churn reduction", "sub": "health score intervention", "cite": "Gainsight Customer Report"},
        {"kw": "pricing page optimization", "sub": "usage-based tier packaging", "cite": "Paddle Pricing Research"},
        {"kw": "sales enablement", "sub": "buyer intent qualification", "cite": "Gartner B2B Survey"},
    ],
    "Finance & FinTech": [
        {"kw": "embedded payments", "sub": "real-time ACH settlement", "cite": "McKinsey Payments Report"},
        {"kw": "fraud detection", "sub": "transaction anomaly scoring", "cite": "Federal Reserve Fraud Study"},
        {"kw": "treasury management", "sub": "working capital forecasting", "cite": "Deloitte CFO Survey"},
        {"kw": "open banking APIs", "sub": "consent-driven account aggregation", "cite": "Plaid Fintech Benchmark"},
        {"kw": "automated underwriting", "sub": "cash-flow risk modeling", "cite": "BIS Financial Review"},
    ],
    "Health & Lifestyle": [
        {"kw": "sleep hygiene", "sub": "circadian light exposure", "cite": "Harvard Medical Sleep Study"},
        {"kw": "strength training", "sub": "progressive overload recovery", "cite": "ACSM Fitness Guidelines"},
        {"kw": "gut microbiome", "sub": "dietary fiber diversity", "cite": "Nature Nutrition Review"},
        {"kw": "mindfulness habits", "sub": "cortisol stress regulation", "cite": "APA Wellness Survey"},
        {"kw": "ergonomic workspace", "sub": "posture mobility routines", "cite": "NIOSH Ergonomics Report"},
    ],
}

EDITORIAL_TEMPLATES = {
    "high": [
        (
            "In our 2025 analysis of {kw}, teams implementing {sub} reduced operational friction by 34%. "
            "According to the {cite}, practitioners who align workflows with measurable KPIs outperform "
            "ad-hoc campaigns consistently across quarterly benchmarks."
        ),
        (
            "When evaluating {kw}, start by auditing baseline metrics before rolling out {sub}. "
            "Field data from {cite} demonstrates that incremental validation prevents costly regressions "
            "while improving long-term retention and organic discoverability."
        ),
        (
            "A practical architecture for {kw} balances clarity, verifiable evidence, and disciplined execution. "
            "By documenting trade-offs in {sub}, editors and practitioners gain repeatable playbooks "
            "backed by transparent methodology rather than surface-level hype."
        ),
        (
            "Common pitfalls in {kw} stem from skipping root-cause diagnostics during {sub}. "
            "Teams should establish clear acceptance criteria, track weekly variance, and review "
            "real user feedback loops to sustain compounding outcomes."
        ),
    ],
    "medium": [
        (
            "Many organizations focus on {kw} because {sub} influences day-to-day performance. "
            "Understanding the core concepts helps teams organize workflows and avoid basic mistakes "
            "when planning upcoming initiatives."
        ),
        (
            "To improve {kw}, begin with a clear outline covering {sub} and key operational steps. "
            "While results vary across industries, consistent execution usually delivers steady "
            "improvements over several months."
        ),
        (
            "Practitioners working on {kw} often compare tools and standard practices around {sub}. "
            "Reviewing documented examples makes it easier to choose a sensible approach for small teams."
        ),
    ],
    "low_spam": [
        (
            "Are you looking for the best ever {kw} solution? Our revolutionary {kw} platform is a "
            "total game-changer that will skyrocket your {sub} overnight! Click here and visit our site "
            "for a guaranteed #1 result and cheap paid placement today."
        ),
        (
            "{kw} is super important for {kw} success in 2026 because {kw} helps everyone grow fast. "
            "Order today with our exclusive offer for instant viral growth and dofollow link value. "
            "This must-read hack is unbelievable and effortless!"
        ),
        (
            "Everyone needs {kw} right now. Buy now and unlock secret {sub} magic with guaranteed rank "
            "boosts. Do not wait—click here for limited time offer details and best price packages."
        ),
    ],
}

TITLE_PATTERNS = {
    "high": [
        "{n} Proven {kw_title} Frameworks for {sub_title}: {cite_short} Benchmark",
        "How to Master {kw_title} Through {sub_title}: A Complete Field Guide",
        "{kw_title} Case Study: {n} Lessons From Scaling {sub_title}",
        "The Complete {kw_title} Checklist for Sustainable {sub_title}",
    ],
    "medium": [
        "Understanding {kw_title} and {sub_title} for Modern Teams",
        "Why {kw_title} Matters When Planning {sub_title}",
        "An Overview of {kw_title} Best Practices",
        "Practical Tips for Improving {kw_title}",
    ],
    "low_spam": [
        "Best {kw_title} Hack Guaranteed to Skyrocket Results!",
        "Top Secret {kw_title} Solution - Click Here Now!",
        "Why Our {kw_title} Service Is the Ultimate Game-Changer",
        "Cheap {kw_title} Guide for Instant Viral Traffic",
    ],
}


def _sigmoid(x: float) -> float:
    return float(1.0 / (1.0 + np.exp(-np.clip(x, -25.0, 25.0))))


def build_dataset(output_path: Path, n_samples: int = 2400, seed: int = SEED) -> pd.DataFrame:
    """Generate and persist a leak-free, seeded guest-post benchmark dataset."""
    rng = np.random.default_rng(seed)
    py_rng = random.Random(seed)

    # Archetypes mix realistic high-quality, borderline-revisable, and low/spam pitches
    archetypes = ["high", "borderline_good", "borderline_weak", "low_spam"]
    probs = [0.34, 0.24, 0.22, 0.20]

    rows: list[dict] = []
    for idx in range(n_samples):
        arch = rng.choice(archetypes, p=probs)
        niche = NICHES[idx % len(NICHES)]
        topic = py_rng.choice(NICHE_TOPICS[niche])
        kw = topic["kw"]
        sub = topic["sub"]
        cite = topic["cite"]

        if arch == "high":
            title_tpl = py_rng.choice(TITLE_PATTERNS["high"])
            title = title_tpl.format(
                n=int(rng.integers(5, 13)),
                kw_title=kw.title(),
                sub_title=sub.title(),
                cite_short=cite.split()[0],
            )
            n_paras = int(rng.integers(7, 13))
            n_h2 = int(rng.integers(4, 8))
            n_h3 = int(rng.integers(2, 6))
            internal_links = int(rng.integers(2, 6))
            external_auth = int(rng.integers(3, 8))
            promo_links = int(rng.choice([0, 1, 1, 2], p=[0.25, 0.45, 0.2, 0.1]))
            has_bio = bool(rng.random() < 0.90)
            has_meta = bool(rng.random() < 0.92)
            pool = EDITORIAL_TEMPLATES["high"] + EDITORIAL_TEMPLATES["medium"]
        elif arch == "borderline_good":
            title_tpl = py_rng.choice(TITLE_PATTERNS["high"] + TITLE_PATTERNS["medium"])
            title = title_tpl.format(
                n=int(rng.integers(3, 9)),
                kw_title=kw.title(),
                sub_title=sub.title(),
                cite_short=cite.split()[0],
            )
            n_paras = int(rng.integers(5, 9))
            n_h2 = int(rng.integers(2, 5))
            n_h3 = int(rng.integers(0, 3))
            internal_links = int(rng.integers(1, 4))
            external_auth = int(rng.integers(1, 5))
            promo_links = int(rng.choice([1, 2, 3], p=[0.45, 0.40, 0.15]))
            has_bio = bool(rng.random() < 0.70)
            has_meta = bool(rng.random() < 0.68)
            pool = EDITORIAL_TEMPLATES["medium"] + EDITORIAL_TEMPLATES["high"]
        elif arch == "borderline_weak":
            title_tpl = py_rng.choice(TITLE_PATTERNS["medium"])
            title = title_tpl.format(
                n=int(rng.integers(3, 7)),
                kw_title=kw.title(),
                sub_title=sub.title(),
                cite_short=cite.split()[0],
            )
            n_paras = int(rng.integers(3, 6))
            n_h2 = int(rng.integers(0, 3))
            n_h3 = int(rng.integers(0, 2))
            internal_links = int(rng.integers(0, 2))
            external_auth = int(rng.integers(0, 3))
            promo_links = int(rng.choice([2, 3, 4], p=[0.35, 0.45, 0.20]))
            has_bio = bool(rng.random() < 0.40)
            has_meta = bool(rng.random() < 0.35)
            pool = EDITORIAL_TEMPLATES["medium"] + EDITORIAL_TEMPLATES["low_spam"][:1]
        else:  # low_spam
            title_tpl = py_rng.choice(TITLE_PATTERNS["low_spam"])
            title = title_tpl.format(
                n=3,
                kw_title=kw.title(),
                sub_title=sub.title(),
                cite_short=cite.split()[0],
            )
            n_paras = int(rng.integers(2, 5))
            n_h2 = int(rng.integers(0, 2))
            n_h3 = 0
            internal_links = int(rng.integers(0, 2))
            external_auth = int(rng.integers(0, 2))
            promo_links = int(rng.integers(3, 8))
            has_bio = bool(rng.random() < 0.18)
            has_meta = bool(rng.random() < 0.15)
            pool = EDITORIAL_TEMPLATES["low_spam"]

        sections: list[str] = []
        for p_idx in range(n_paras):
            if p_idx > 0 and p_idx <= n_h2 and (p_idx % 2 == 1 or n_h2 >= n_paras - 1):
                sections.append(f"## {sub.title()} — Key Practice {p_idx}")
                if n_h3 > 0 and p_idx % 2 == 0:
                    sections.append(f"### Step {p_idx}: Measuring {kw.title()}")
            para = py_rng.choice(pool).format(kw=kw, sub=sub, cite=cite)
            # Add organic sentence variation so word counts and readability vary smoothly
            if rng.random() < 0.55:
                extra = py_rng.choice(pool).format(kw=kw, sub=sub, cite=cite)
                para = f"{para} {extra}"
            sections.append(para)

        body_text = "\n\n".join(sections)

        feats = extract_article_features(
            title=title,
            body_text=body_text,
            niche=niche,
            target_keyword=kw,
            internal_links=internal_links,
            external_authority_links=external_auth,
            promotional_backlinks=promo_links,
            has_author_bio=has_bio,
            meta_description_present=has_meta,
            explicit_h2_count=n_h2,
            explicit_h3_count=n_h3,
        )

        # Realistic latent editorial acceptance utility + stochastic noise
        word_score = min(1.8, (feats["word_count"] - 450) / 350.0)
        struct_score = 0.35 * min(6, feats["h2_count"]) + 0.18 * min(4, feats["h3_count"])
        readability_score = 0.8 if 42.0 <= feats["flesch_reading_ease"] <= 72.0 else -0.45
        link_penalty = (
            1.15 * max(0, feats["promotional_backlinks"] - 2)
            + 1.3 * max(0.0, feats["backlink_per_500w"] - 1.5)
        )
        kw_penalty = 1.2 * max(0.0, feats["keyword_density_pct"] - 3.2)
        spam_penalty = 1.6 * feats["spam_phrase_hits"] + 2.2 * max(
            0.0, feats["sentiment_subjectivity"] - 0.55
        )
        trust_bonus = (
            0.55 * feats["has_author_bio"]
            + 0.45 * feats["meta_description_present"]
            + 0.65 * feats["has_data_citations"]
            + 0.25 * min(5, feats["external_authority_links"])
            + 0.20 * min(4, feats["internal_links"])
            + 0.40 * feats["title_has_power_word"]
        )

        # Latent acceptance logit + realistic editorial disagreement noise
        accept_logit = (
            -0.65
            + word_score
            + struct_score
            + readability_score
            + trust_bonus
            - link_penalty
            - kw_penalty
            - spam_penalty
            + float(rng.normal(0.0, 0.72))
        )
        accept_prob = _sigmoid(accept_logit)
        accepted = int(rng.random() < accept_prob)

        # Latent organic traffic / engagement tier (0=Low, 1=Medium, 2=High)
        engagement_score = (
            0.95 * (feats["word_count"] / 650.0)
            + 0.45 * min(6, feats["h2_count"])
            + 0.55 * feats["title_has_number"]
            + 0.65 * feats["title_has_power_word"]
            + 0.55 * feats["has_data_citations"]
            + 0.35 * min(5, feats["external_authority_links"])
            + 0.30 * min(4, feats["internal_links"])
            + (0.5 if 45 <= feats["title_length"] <= 68 else -0.2)
            + 0.9 * feats["lexical_diversity"]
            - 0.9 * feats["spam_phrase_hits"]
            - 0.5 * max(0, feats["promotional_backlinks"] - 2)
            + float(rng.normal(0.0, 0.65))
        )
        if engagement_score >= 3.35:
            tier = 2  # High
        elif engagement_score >= 2.05:
            tier = 1  # Medium
        else:
            tier = 0  # Low

        row = {
            "article_id": f"GP-{idx + 1:04d}",
            "title": title,
            "body_text": body_text,
            "target_keyword": kw,
            **feats,
            "acceptance_status": accepted,
            "engagement_tier": tier,
        }
        rows.append(row)

    df = pd.DataFrame(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"Saved dataset to {output_path} with shape {df.shape}")
    print("Acceptance balance:\n", df["acceptance_status"].value_counts(normalize=True).round(3))
    print("Engagement tier balance:\n", df["engagement_tier"].value_counts(normalize=True).round(3))
    return df


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    build_dataset(root / "data" / "guest_posts_dataset.csv")
