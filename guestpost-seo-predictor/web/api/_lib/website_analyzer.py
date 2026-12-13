"""Calibrated Website & Domain Evaluator for GuestPostIQ (100% real open telemetry + ML)."""

from __future__ import annotations

import math
from typing import Any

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
) -> dict[str, Any]:
    """Evaluate a publisher domain purely from live open-web telemetry + calibrated ML."""
    tel = collect_domain_telemetry(raw_url, include_tranco=True)
    feats = tel["features"]
    cc = tel["common_crawl"]
    wb = tel["wayback"]
    rdap = tel["rdap"]
    sm = tel["sitemap"]
    tr = tel["tranco"]
    wiki = tel["wikipedia"]
    dns_spf = tel["dns"]
    opr = tel["open_pagerank"]
    is_rereg = bool(tel["is_reregistered"])

    detected_niche = _detect_niche(
        f"{tel['site_title']} {tel['meta_description']} {tel['body_excerpt']}"
    )

    # 1. Calibrated ML Authority Prediction (0-100) from real telemetry features
    if domain_model is not None and hasattr(domain_model, "predict_row"):
        ml_score = min(96.0, max(5.0, float(domain_model.predict_row(feats))))
    elif domain_model is not None and hasattr(domain_model, "predict"):
        import pandas as pd  # offline sklearn fallback only

        df_row = pd.DataFrame([{c: feats[c] for c in DOMAIN_FEATURE_COLUMNS}])
        ml_score = min(96.0, max(5.0, float(domain_model.predict(df_row)[0])))
    else:
        ml_score = min(
            90.0,
            max(
                8.0,
                10.0
                + min(24.0, feats["effective_age_years"] * 0.9)
                + min(20.0, feats["wb_180d_captures"] * 0.40)
                + min(14.0, feats["sitemap_url_count_log"] * 1.5)
                + min(14.0, feats["wiki_mentions_log"] * 2.5)
                + (6.0 if feats["has_hsts"] else 0.0)
                + (4.0 if feats["has_spf_dns"] else 0.0),
            ),
        )

    # 2. Combine calibrated ML model with OpenPageRank, Tranco Global Rank & Wikipedia citations
    wiki_mentions = int(wiki.get("mentions", 0))
    if opr["available"] and opr["domain_rating"] is not None:
        link_domain_rating: int | None = int(opr["domain_rating"])
        link_rating_source = "Source: OpenPageRank API (Common Crawl)"
    elif opr["configured"]:
        link_domain_rating = None
        link_rating_source = "OpenPageRank: Unavailable / Unindexed"
    else:
        link_domain_rating = None
        link_rating_source = "Requires free OPENPAGERANK_API_KEY ($0)"

    if tr["available"] and tr["rank"] is not None:
        tr_rank = int(tr["rank"])
        if tr_rank <= 1_000:
            traffic_visibility_tier = "Top 1K Global Reach"
        elif tr_rank <= 10_000:
            traffic_visibility_tier = "Top 10K High Reach"
        elif tr_rank <= 100_000:
            traffic_visibility_tier = "Top 100K Mid-Tier Reach"
        elif tr_rank <= 1_000_000:
            traffic_visibility_tier = "Top 1M Ranked Reach"
        else:
            traffic_visibility_tier = "Top 2M Emerging Reach"
        traffic_visibility_source = "Source: Tranco Top-1M"
    elif wiki_mentions >= 10:
        traffic_visibility_tier = f"Niche Cited ({wiki_mentions:,} Wiki)"
        traffic_visibility_source = "Source: Wikipedia Citations"
    elif sm["has_sitemap"] and sm["sitemap_url_count"] >= 50:
        traffic_visibility_tier = "Unranked (< Top-1M Reach)"
        traffic_visibility_source = "Source: Tranco Top-1M + Sitemap"
    else:
        traffic_visibility_tier = "Minimal / Unranked Reach"
        traffic_visibility_source = "Source: Tranco Top-1M"

    if opr["available"] and opr["domain_rating"] is not None and tr["available"] and tr["rank"] is not None:
        tr_100 = _tranco_rank_to_authority(int(tr["rank"]))
        calibrated_authority = int(
            round(min(98.0, 0.40 * float(opr["domain_rating"]) + 0.35 * tr_100 + 0.25 * ml_score))
        )
        authority_source = "OpenPageRank + Tranco + Calibrated Model"
    elif opr["available"] and opr["domain_rating"] is not None:
        calibrated_authority = int(
            round(min(98.0, 0.55 * float(opr["domain_rating"]) + 0.45 * ml_score))
        )
        authority_source = "OpenPageRank API + Calibrated Model"
    elif tr["available"] and tr["rank"] is not None:
        tr_100 = _tranco_rank_to_authority(int(tr["rank"]))
        wiki_boost = min(4.0, math.log1p(wiki_mentions) * 0.6) if wiki_mentions > 0 else 0.0
        calibrated_authority = int(
            round(min(98.0, 0.55 * tr_100 + 0.45 * ml_score + wiki_boost))
        )
        authority_source = "Tranco Top-1M + Calibrated Model"
    elif wiki["available"] and wiki_mentions >= 5:
        wiki_scale = min(68.0, 28.0 + math.log1p(wiki_mentions) * 6.5)
        calibrated_authority = int(round(0.45 * wiki_scale + 0.55 * min(ml_score, 68.0)))
        authority_source = "Wikipedia Citations + Calibrated Model"
    else:
        # Unranked in Tranco Top-1M & low external citations: prevent inflating small/re-registered sites
        cap = 40.0 if is_rereg else 48.0
        calibrated_authority = int(round(min(ml_score, cap)))
        authority_source = "Calibrated Model (RDAP + Wayback + Common Crawl + Sitemap)"

    # 3. Transparent Spam / Domain Quality Risk Score (0-100%)
    spam_risk = 4
    if not feats["has_https"]:
        spam_risk += 24
    if not feats["has_hsts"]:
        spam_risk += 6
    if not feats["has_robots"]:
        spam_risk += 8
    if not feats["has_meta_desc"]:
        spam_risk += 7
    if not feats["has_spf_dns"]:
        spam_risk += 5
    if is_rereg:
        spam_risk += 14
    if feats["outbound_link_ratio"] > 1.8:
        spam_risk += 20
    elif feats["outbound_link_ratio"] > 1.0:
        spam_risk += 9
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
    elif calibrated_authority >= 25 and spam_risk_score <= 48:
        authority_tier = "Tier 3 Emerging"
        fit_verdict = "Re-registered Site — Audit Manually" if is_rereg else "Small / Niche Publication"
    else:
        authority_tier = "Tier 4 Low / New"
        fit_verdict = "Low Authority or Elevated Risk"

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

    # 6. Structured Per-Metric Checks with Explicit Live Data-Source Badges
    cc_val = (
        f"{cc['captures']} captures · {cc['unique_urls']} URLs"
        if cc["available"]
        else cc["note"]
    )
    wb_val = (
        f"Archived {wb['age_years']}y ago · {wb['captures_180d']} snaps (180d)"
        if wb["available"] and wb["age_years"] is not None
        else f"{wb['captures_180d']} snaps (180d)"
    )
    if rdap["available"] and rdap["age_years"] is not None:
        rdap_val = f"{rdap['age_years']} yrs (reg {rdap['registered_at']})"
        if is_rereg:
            rdap_val += " · Re-registered"
    else:
        rdap_val = "Registrar redacted / N/A"

    if sm["has_sitemap"]:
        suffix = "+" if sm.get("is_partial") else ""
        sm_val = f"{_format_compact(sm['sitemap_url_count'])}{suffix} URLs"
    else:
        sm_val = "robots.txt only" if sm["has_robots"] else "No sitemap.xml"

    tr_val = (
        f"Rank #{tr['rank']:,}"
        if tr["available"] and tr["rank"] is not None
        else ("Unranked in Top 1M" if tr["available"] else "Rate-limited / N/A")
    )
    wiki_val = (
        f"{wiki_mentions:,} citations"
        if wiki["available"]
        else "Wikipedia API unavailable"
    )
    sec_val = (
        f"HTTP {tel['http_status']} · {'HSTS' if feats['has_hsts'] else 'No HSTS'} · "
        f"{'SPF' if feats['has_spf_dns'] else 'No SPF'} · {int(feats['ttfb_ms'])}ms"
    )

    checks = [
        {
            "check": "Global Web Rank & Citations",
            "value": f"{tr_val} · Wiki: {wiki_val}",
            "status": (
                "pass"
                if (tr["rank"] and tr["rank"] <= 100_000) or wiki_mentions >= 20
                else "warning"
            ),
            "source": "Source: Tranco Top-1M & Wikipedia",
            "detail": "Real Tranco Top-1M academic popularity + English Wikipedia editorial citations.",
        },
        {
            "check": "Common Crawl Index Presence",
            "value": cc_val,
            "status": "pass" if cc["captures"] >= 10 else "warning",
            "source": f"Source: Common Crawl ({cc['index_id']})",
            "detail": cc["note"],
        },
        {
            "check": "Archive History & 180d Velocity",
            "value": wb_val,
            "status": "pass" if wb["captures_180d"] >= 15 else "warning",
            "source": "Source: Wayback Machine CDX",
            "detail": f"First archived {wb['first_seen'] or 'unknown'}; 180-day snapshots indicate crawl frequency.",
        },
        {
            "check": "Official Registration Age",
            "value": rdap_val,
            "status": (
                "warning"
                if is_rereg or (rdap["age_years"] or 0) < 2.0
                else "pass"
            ),
            "source": "Source: Registry RDAP",
            "detail": (
                f"Notice: RDAP registration ({rdap['age_years']}y) is much newer than Wayback archive ({wb['age_years']}y), suggesting re-registration."
                if is_rereg
                else "Direct Verisign / IANA RDAP registration timestamp."
            ),
        },
        {
            "check": "Indexed Pages (Exact Sitemap Sum)",
            "value": sm_val,
            "status": (
                "pass"
                if sm["has_sitemap"] and sm["sitemap_url_count"] >= 20
                else ("warning" if sm["has_sitemap"] else "fail")
            ),
            "source": "Source: Sitemap XML",
            "detail": (
                f"Counted {sm['sitemaps_parsed']}/{sm['sitemaps_total']} XML sitemaps directly (zero multipliers)."
                if sm["has_sitemap"]
                else "No public XML sitemap discovered."
            ),
        },
        {
            "check": "Security, DNS SPF & Links",
            "value": sec_val,
            "status": (
                "pass"
                if (feats["has_https"] and spam_risk_score <= 25)
                else ("warning" if feats["has_https"] else "fail")
            ),
            "source": "Source: Live HTML & DoH DNS",
            "detail": f"{feats['internal_links']} internal / {feats['external_links']} external links · JSON-LD: {'Yes' if feats['has_schema_jsonld'] else 'No'}",
        },
    ]

    # Normalized 0-100 Signal Profile for Spline Chart
    telemetry_series = [
        {"label": "Age", "value": round(min(100.0, feats["effective_age_years"] * 4.0), 1)},
        {"label": "Wayback", "value": round(min(100.0, feats["wb_180d_captures"] * 2.0), 1)},
        {"label": "CCrawl", "value": round(min(100.0, feats["cc_captures"] * 2.0), 1)},
        {"label": "Sitemap", "value": round(min(100.0, feats["sitemap_url_count_log"] * 10.0), 1)},
        {
            "label": "Tech",
            "value": round(
                (
                    feats["has_https"]
                    + feats["has_hsts"]
                    + feats["has_schema_jsonld"]
                    + feats["has_canonical"]
                    + feats["has_spf_dns"]
                )
                * 20.0,
                1,
            ),
        },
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
        "link_domain_rating": link_domain_rating,
        "link_rating_source": link_rating_source,
        "traffic_visibility_tier": traffic_visibility_tier,
        "traffic_visibility_source": traffic_visibility_source,
        "spam_risk_score": spam_risk_score,
        "indexed_pages_sitemap": int(sm["sitemap_url_count"]),
        "sitemap_is_partial": bool(sm.get("is_partial", False)),
        "has_sitemap": bool(sm["has_sitemap"]),
        "has_robots": bool(sm["has_robots"]),
        "has_hsts": bool(feats["has_hsts"]),
        "has_schema_jsonld": bool(feats["has_schema_jsonld"]),
        "is_reregistered": is_rereg,
        "response_time_ms": int(round(feats["ttfb_ms"])),
        "fit_verdict": fit_verdict,
        "common_crawl": cc,
        "wayback": wb,
        "rdap": rdap,
        "tranco": tr,
        "wikipedia": wiki,
        "dns": dns_spf,
        "open_pagerank": opr,
        "publisher_requirements": reqs,
        "website_checks": checks,
        "telemetry_series": telemetry_series,
        "_features": feats,
    }
