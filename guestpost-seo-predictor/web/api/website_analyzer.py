"""Calibrated Website & Domain Evaluator for GuestPostIQ (open telemetry + ML)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from feature_extractor import NICHES
from open_telemetry import DOMAIN_FEATURE_COLUMNS, collect_domain_telemetry

NICHE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Technology & AI": (
        "ai", "software", "cloud", "developer", "api", "data", "tech",
        "code", "engineering", "kubernetes", "machine learning", "cybersecurity",
    ),
    "Digital Marketing & SEO": (
        "seo", "marketing", "backlink", "content", "traffic", "search",
        "analytics", "keyword", "conversion", "growth", "agency", "digital",
    ),
    "SaaS & Business": (
        "saas", "b2b", "startup", "crm", "revenue", "enterprise", "workflow",
        "productivity", "management", "sales", "customer", "platform",
    ),
    "Finance & FinTech": (
        "finance", "fintech", "banking", "invest", "payment", "crypto",
        "credit", "wealth", "tax", "accounting", "loan", "capital",
    ),
    "Health & Lifestyle": (
        "health", "wellness", "fitness", "nutrition", "medical", "sleep",
        "mental", "diet", "lifestyle", "workout", "care", "therapy",
    ),
}


def _detect_niche(text: str) -> str:
    low = text.lower()
    best_niche = NICHES[0]
    best_hits = -1
    for niche, keywords in NICHE_KEYWORDS.items():
        hits = sum(low.count(kw) for kw in keywords)
        if hits > best_hits:
            best_hits = hits
            best_niche = niche
    return best_niche


def _format_compact(num: int) -> str:
    if num >= 1_000_000:
        return f"{num / 1_000_000:.1f}M"
    if num >= 1_000:
        return f"{num / 1_000:.1f}K"
    return str(num)


def _tranco_rank_to_authority(rank: int) -> float:
    """Monotonic log-logistic calibration from Tranco Top-1M rank to 0-100 scale."""
    log_r = math.log10(max(1, rank))
    return float(100.0 / (1.0 + (log_r / 5.3) ** 2.6))


def evaluate_website(
    raw_url: str,
    domain_model: Any = None,
    manual_ahrefs_dr: int | None = None,
    manual_semrush_as: int | None = None,
    manual_organic_traffic: int | None = None,
) -> dict[str, Any]:
    """Evaluate a publisher domain from real open-web telemetry + calibrated ML model."""
    tel = collect_domain_telemetry(raw_url, include_tranco=True)
    feats = tel["features"]
    cc = tel["common_crawl"]
    wb = tel["wayback"]
    rdap = tel["rdap"]
    sm = tel["sitemap"]
    tr = tel["tranco"]
    opr = tel["open_pagerank"]

    detected_niche = _detect_niche(
        f"{tel['site_title']} {tel['meta_description']} {tel['body_excerpt']}"
    )

    # 1. Calibrated ML Authority Prediction (0-100) from real telemetry features
    if domain_model is not None:
        df_row = pd.DataFrame([{c: feats[c] for c in DOMAIN_FEATURE_COLUMNS}])
        ml_score = float(np.clip(domain_model.predict(df_row)[0], 5.0, 96.0))
    else:
        # Clean fallback if domain model hasn't loaded
        ml_score = min(
            90.0,
            max(
                8.0,
                12.0
                + min(25.0, feats["effective_age_years"] * 0.9)
                + min(22.0, feats["wb_30d_captures"] * 0.44)
                + min(16.0, feats["sitemap_url_count_log"] * 1.6)
                + (8.0 if feats["has_hsts"] else 0.0)
                + (5.0 if feats["has_schema_jsonld"] else 0.0),
            ),
        )

    # 2. Combine calibrated ML model with live Tranco / OpenPageRank / Editor Verified Input
    if manual_ahrefs_dr is not None or manual_semrush_as is not None:
        vals = [v for v in (manual_ahrefs_dr, manual_semrush_as) if v is not None]
        calibrated_authority = int(round(sum(vals) / len(vals)))
        authority_source = "Editor Verified Input (Ahrefs DR / Semrush AS)"
    elif opr["available"] and opr["page_rank"] is not None:
        opr_100 = min(98.0, max(5.0, float(opr["page_rank"]) * 9.8))
        calibrated_authority = int(round(0.60 * opr_100 + 0.40 * ml_score))
        authority_source = "OpenPageRank API + Calibrated Model"
    elif tr["available"] and tr["rank"] is not None:
        tr_100 = _tranco_rank_to_authority(int(tr["rank"]))
        calibrated_authority = int(round(0.55 * tr_100 + 0.45 * ml_score))
        authority_source = "Tranco Top-1M + Calibrated Model"
    else:
        # Unranked in Tranco Top-1M: prevent inflating small/new domains
        calibrated_authority = int(round(min(ml_score, 48.0)))
        authority_source = "Calibrated Model (Wayback + Common Crawl + RDAP + Sitemap)"

    # 3. Transparent Spam Risk Score (0-100%) from real HTML/security/history signals
    spam_risk = 5
    if not feats["has_https"]:
        spam_risk += 24
    if not feats["has_hsts"]:
        spam_risk += 6
    if not feats["has_robots"]:
        spam_risk += 8
    if not feats["has_meta_desc"]:
        spam_risk += 8
    if feats["outbound_link_ratio"] > 1.8:
        spam_risk += 22
    elif feats["outbound_link_ratio"] > 1.0:
        spam_risk += 10
    if feats["effective_age_years"] < 1.0:
        spam_risk += 16
    if tel["html_reachable"] and tel["page_words"] < 80:
        spam_risk += 12
    spam_risk_score = int(min(95, max(2, spam_risk)))

    # 4. Authority Tier & Publisher Fit Verdict
    if calibrated_authority >= 70 and spam_risk_score <= 25:
        authority_tier = "Tier 1 Authority"
        fit_verdict = "High-Authority Publisher Target"
    elif calibrated_authority >= 45 and spam_risk_score <= 35:
        authority_tier = "Tier 2 Established"
        fit_verdict = "Viable Editorial Target"
    elif calibrated_authority >= 25 and spam_risk_score <= 45:
        authority_tier = "Tier 3 Emerging"
        fit_verdict = "Small / Growing Site — Verify Traffic"
    else:
        authority_tier = "Tier 4 Low / New"
        fit_verdict = "Low Authority or High Risk"

    # 5. Calibrated Target Publisher Editorial Requirements
    if calibrated_authority >= 65:
        reqs = {
            "min_word_count": 1200,
            "max_promo_backlinks": 1,
            "min_h2_count": 4,
            "min_authority_links": 4,
            "min_flesch_score": 45.0,
            "max_keyword_density_pct": 2.5,
            "require_author_bio": True,
            "require_meta_description": True,
        }
    elif calibrated_authority >= 40:
        reqs = {
            "min_word_count": 850,
            "max_promo_backlinks": 2,
            "min_h2_count": 3,
            "min_authority_links": 2,
            "min_flesch_score": 40.0,
            "max_keyword_density_pct": 2.8,
            "require_author_bio": True,
            "require_meta_description": True,
        }
    else:
        reqs = {
            "min_word_count": 600,
            "max_promo_backlinks": 2,
            "min_h2_count": 2,
            "min_authority_links": 1,
            "min_flesch_score": 35.0,
            "max_keyword_density_pct": 3.2,
            "require_author_bio": False,
            "require_meta_description": False,
        }

    # 6. Structured Per-Metric Checks with Explicit Data-Source Badges
    cc_val = (
        f"{cc['captures']} captures · {cc['unique_urls']} URLs"
        if cc["available"]
        else cc["note"]
    )
    wb_val = (
        f"{wb['age_years']}y old · {wb['captures_30d']} snaps (30d)"
        if wb["available"] and wb["age_years"] is not None
        else f"{wb['captures_30d']} snaps (30d)"
    )
    rdap_val = (
        f"{rdap['age_years']} yrs (since {rdap['registered_at']})"
        if rdap["available"] and rdap["age_years"] is not None
        else "Registrar redacted / N/A"
    )
    sm_val = (
        f"{_format_compact(sm['sitemap_url_count'])} URLs"
        if sm["has_sitemap"]
        else ("robots.txt only" if sm["has_robots"] else "No sitemap.xml")
    )
    tr_val = (
        f"Rank #{tr['rank']:,}"
        if tr["available"] and tr["rank"] is not None
        else ("Unranked in Top 1M" if tr["available"] else "Rate-limited / N/A")
    )
    sec_val = (
        f"HTTP {tel['http_status']} · {'HSTS' if feats['has_hsts'] else 'No HSTS'} · {int(feats['ttfb_ms'])}ms"
    )

    checks = [
        {
            "check": "Global Web Rank",
            "value": tr_val,
            "status": "pass" if (tr["rank"] and tr["rank"] <= 100_000) else ("warning" if tr["rank"] else "warning"),
            "source": "Source: Tranco Top-1M",
            "detail": "Open academic ranking aggregating Chrome UX, Umbrella, Majestic & DNS popularity.",
        },
        {
            "check": "Common Crawl Index Presence",
            "value": cc_val,
            "status": "pass" if cc["captures"] >= 10 else ("warning" if cc["available"] else "warning"),
            "source": f"Source: Common Crawl ({cc['index_id']})",
            "detail": cc["note"],
        },
        {
            "check": "Historical Archive & Velocity",
            "value": wb_val,
            "status": "pass" if wb["captures_30d"] >= 10 else "warning",
            "source": "Source: Wayback Machine CDX",
            "detail": f"First archived {wb['first_seen'] or 'unknown'}; 30-day capture velocity reflects crawl importance.",
        },
        {
            "check": "Domain Registration Age",
            "value": rdap_val,
            "status": "pass" if (rdap["age_years"] or 0) >= 2.0 else "warning",
            "source": "Source: Public RDAP",
            "detail": "Official domain registry creation timestamp.",
        },
        {
            "check": "Indexed Pages (Sitemap)",
            "value": sm_val,
            "status": "pass" if sm["has_sitemap"] and sm["sitemap_url_count"] >= 20 else ("warning" if sm["has_sitemap"] else "fail"),
            "source": "Source: Sitemap XML",
            "detail": "Parsed directly from robots.txt / sitemap.xml <loc> entries.",
        },
        {
            "check": "Security, Schema & Link Hygiene",
            "value": sec_val,
            "status": "pass" if (feats["has_https"] and spam_risk_score <= 25) else ("warning" if feats["has_https"] else "fail"),
            "source": "Source: Live HTML & Headers",
            "detail": f"{feats['internal_links']} internal / {feats['external_links']} external links · JSON-LD: {'Yes' if feats['has_schema_jsonld'] else 'No'}",
        },
    ]

    # Normalized 0-100 Signal Profile for the UI Spline Chart (real signals, zero fake traffic!)
    telemetry_series = [
        {"label": "Age", "value": round(min(100.0, feats["effective_age_years"] * 4.0), 1)},
        {"label": "Wayback", "value": round(min(100.0, feats["wb_30d_captures"] * 2.0), 1)},
        {"label": "CCrawl", "value": round(min(100.0, feats["cc_captures"] * 2.0), 1)},
        {"label": "Sitemap", "value": round(min(100.0, feats["sitemap_url_count_log"] * 10.0), 1)},
        {"label": "Tech", "value": round((feats["has_https"] + feats["has_hsts"] + feats["has_schema_jsonld"] + feats["has_canonical"] + feats["has_meta_desc"]) * 20.0, 1)},
        {"label": "Score", "value": float(calibrated_authority)},
    ]

    return {
        "url": tel["url"],
        "domain": tel["domain"],
        "site_title": tel["site_title"],
        "detected_niche": detected_niche,
        "http_status": tel["http_status"],
        "html_reachable": tel["html_reachable"],
        "calibrated_authority_score": calibrated_authority,
        "authority_tier": authority_tier,
        "authority_source": authority_source,
        "spam_risk_score": spam_risk_score,
        "indexed_pages_sitemap": int(sm["sitemap_url_count"]),
        "has_sitemap": bool(sm["has_sitemap"]),
        "has_robots": bool(sm["has_robots"]),
        "has_hsts": bool(feats["has_hsts"]),
        "has_schema_jsonld": bool(feats["has_schema_jsonld"]),
        "response_time_ms": int(round(feats["ttfb_ms"])),
        "fit_verdict": fit_verdict,
        "common_crawl": cc,
        "wayback": wb,
        "rdap": rdap,
        "tranco": tr,
        "open_pagerank": opr,
        "manual_ahrefs_dr": manual_ahrefs_dr,
        "manual_semrush_as": manual_semrush_as,
        "manual_organic_traffic": manual_organic_traffic,
        "publisher_requirements": reqs,
        "website_checks": checks,
        "telemetry_series": telemetry_series,
        "_features": feats,
    }
