"""Zero-key Website & Domain Evaluator for GuestPostIQ (open telemetry + ML + Zipf curve)."""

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


def _tranco_rank_to_dr(rank: int) -> float:
    """Calibrated log-logistic authority mapping from Tranco global rank to 0-100."""
    log_r = math.log10(max(1, rank))
    return float(100.0 / (1.0 + (log_r / 5.3) ** 2.6))


def _zipf_monthly_traffic(rank: int, sitemap_log: float) -> tuple[int, int, int]:
    """Calibrated Zipf power-law curve adjusted by indexed sitemap depth."""
    zipf_base = 3.6e10 / (max(1, rank) ** 1.014)
    sitemap_factor = 0.85 + min(0.30, sitemap_log * 0.03)
    est = max(1_000, int(round(zipf_base * sitemap_factor)))
    low = max(500, int(round(est * 0.75)))
    high = max(low + 500, int(round(est * 1.35)))
    return est, low, high


def evaluate_website(
    raw_url: str,
    domain_model: Any = None,
    manual_ahrefs_dr: int | None = None,
    manual_semrush_as: int | None = None,
    manual_organic_traffic: int | None = None,
) -> dict[str, Any]:
    """Evaluate a publisher domain automatically with zero external API keys."""
    tel = collect_domain_telemetry(raw_url, include_tranco=True)
    feats = tel["features"]
    cc = tel["common_crawl"]
    wb = tel["wayback"]
    rdap = tel["rdap"]
    sm = tel["sitemap"]
    tr = tel["tranco"]
    wiki = tel["wikipedia"]
    dns_mat = tel["dns"]
    is_rereg = bool(tel["is_reregistered"])

    detected_niche = _detect_niche(
        f"{tel['site_title']} {tel['meta_description']} {tel['body_excerpt']}"
    )

    # 1. Calibrated ML Score (0-100) from real telemetry features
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

    wiki_mentions = int(wiki.get("mentions", 0))
    dns_maturity_pts = (
        (1.0 if dns_mat.get("has_mx") else 0.0)
        + (1.5 if dns_mat.get("has_spf") else 0.0)
        + (1.5 if dns_mat.get("has_dmarc") else 0.0)
    )

    # 2. Automatic Zero-Key Domain Rating (0-100)
    if manual_ahrefs_dr is not None or manual_semrush_as is not None:
        vals = [v for v in (manual_ahrefs_dr, manual_semrush_as) if v is not None]
        domain_rating = int(round(sum(vals) / len(vals)))
        domain_rating_source = "Source: Editor Verified Input (Ahrefs DR / Semrush AS)"
    elif tr["available"] and tr["rank"] is not None:
        rank = int(tr["rank"])
        tr_dr = _tranco_rank_to_dr(rank)
        wiki_boost = min(3.5, math.log1p(wiki_mentions) * 0.55) if wiki_mentions > 0 else 0.0
        blended = (
            0.55 * tr_dr
            + 0.45 * ml_score
            + wiki_boost
            + (dns_maturity_pts * 0.5 if rank > 100_000 else 0.0)
        )
        # Ensure high-ranked sites (e.g. techradar.com) sit in realistic top tier while mid-tier stays 35-55
        if rank > 1_000_000:
            blended = min(55.0, max(30.0, blended * 0.85))
        domain_rating = int(round(min(98.0, max(5.0, blended))))
        domain_rating_source = f"Source: Tranco Rank #{rank:,} + Calibrated Model"
    elif wiki["available"] and wiki_mentions >= 5:
        wiki_scale = min(64.0, 26.0 + math.log1p(wiki_mentions) * 6.0)
        domain_rating = int(round(0.45 * wiki_scale + 0.55 * min(ml_score, 62.0)))
        domain_rating_source = "Source: Wikipedia Citations + Calibrated Model"
    else:
        # Unranked in Tranco: cleanly separate established niche blogs vs new/tiny sites (5-20)
        evidence_dr = (
            4.0
            + min(11.0, feats["effective_age_years"] * 1.6)
            + min(12.0, feats["sitemap_url_count_log"] * 1.8)
            + min(5.0, feats["cc_captures"] * 0.10)
            + min(5.0, feats["wb_180d_captures"] * 0.20)
            + dns_maturity_pts
            - (5.0 if is_rereg else 0.0)
        )
        is_new_or_tiny = (
            feats["effective_age_years"] < 1.5
            or (sm["sitemap_url_count"] < 25 and cc["captures"] == 0 and feats["wb_180d_captures"] < 5)
        )
        if is_new_or_tiny:
            domain_rating = int(round(min(20.0, max(5.0, evidence_dr))))
        else:
            blended_unranked = 0.50 * min(ml_score, 44.0) + 0.50 * evidence_dr
            domain_rating = int(round(min(40.0 if is_rereg else 44.0, max(12.0, blended_unranked))))
        domain_rating_source = "Estimated via Calibrated Model (Unranked)"

    # 3. Calibrated Zipf-Law Monthly Organic Traffic Estimator (no keys required)
    if manual_organic_traffic is not None:
        monthly_traffic = int(max(0, manual_organic_traffic))
        traffic_low = int(round(monthly_traffic * 0.90))
        traffic_high = int(round(monthly_traffic * 1.10))
        monthly_traffic_source = "Source: Editor Verified Input"
    elif tr["available"] and tr["rank"] is not None:
        rank = int(tr["rank"])
        monthly_traffic, traffic_low, traffic_high = _zipf_monthly_traffic(
            rank, float(feats["sitemap_url_count_log"])
        )
        monthly_traffic_source = f"Source: Tranco Rank #{rank:,} + Sitemap Model"
    else:
        # Conservative niche range: 500 - 12,000 / mo for unranked domains
        raw_niche = (
            500
            + int(min(6_500, feats["sitemap_url_count_log"] * 850.0))
            + int(min(2_800, feats["wb_180d_captures"] * 56.0))
            + int(min(1_800, feats["effective_age_years"] * 180.0))
            + int(dns_maturity_pts * 150)
        )
        monthly_traffic = int(min(12_000, max(500, raw_niche)))
        traffic_low = int(max(350, round(monthly_traffic * 0.70)))
        traffic_high = int(min(15_000, round(monthly_traffic * 1.35)))
        monthly_traffic_source = "Estimated via Sitemap + Wayback Model (Unranked)"

    # 4. Transparent Spam / Domain Quality Risk Score (0-100%)
    spam_risk = 4
    if not feats["has_https"]:
        spam_risk += 24
    if not feats["has_hsts"]:
        spam_risk += 6
    if not feats["has_robots"]:
        spam_risk += 8
    if not feats["has_meta_desc"]:
        spam_risk += 7
    if not dns_mat.get("has_spf"):
        spam_risk += 4
    if not dns_mat.get("has_dmarc"):
        spam_risk += 3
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

    # 4b. Calibrated Domain Authority (DA 0-100: ML pipeline + longevity + DNS/technical trust)
    if manual_semrush_as is not None:
        domain_authority = int(manual_semrush_as)
        domain_authority_source = "Source: Editor Verified Input (Semrush AS)"
    elif manual_ahrefs_dr is not None:
        domain_authority = int(manual_ahrefs_dr)
        domain_authority_source = "Source: Editor Verified Input (Override)"
    else:
        tech_trust = (
            (1.5 if feats["has_https"] else -4.0)
            + (2.0 if feats["has_hsts"] else 0.0)
            + (2.0 if feats["has_schema_jsonld"] else 0.0)
            + dns_maturity_pts
            - (5.0 if is_rereg else 0.0)
            - (4.0 if spam_risk_score >= 35 else 0.0)
        )
        if tr["available"] and tr["rank"] is not None:
            raw_da = 0.60 * ml_score + 0.40 * _tranco_rank_to_dr(int(tr["rank"])) + tech_trust * 0.65
            if int(tr["rank"]) > 1_000_000:
                raw_da = min(58.0, max(32.0, raw_da * 0.90))
            domain_authority = int(round(min(98.0, max(6.0, raw_da))))
            domain_authority_source = "Source: ML Authority Model + Tranco + RDAP/DNS"
        elif is_new_or_tiny if "is_new_or_tiny" in locals() else (
            feats["effective_age_years"] < 1.5
            or (sm["sitemap_url_count"] < 25 and cc["captures"] == 0 and feats["wb_180d_captures"] < 5)
        ):
            raw_da = 4.0 + min(10.0, feats["effective_age_years"] * 1.4) + min(8.0, feats["sitemap_url_count_log"] * 1.3) + tech_trust * 0.5
            domain_authority = int(round(min(20.0, max(5.0, raw_da))))
            domain_authority_source = "Estimated via Calibrated ML + Maturity Model"
        else:
            raw_da = 0.55 * min(ml_score, 46.0) + 0.45 * (domain_rating + tech_trust * 0.5)
            domain_authority = int(round(min(46.0, max(12.0, raw_da))))
            domain_authority_source = "Estimated via Calibrated ML + Maturity Model"

    composite_auth = int(round((domain_authority + domain_rating) / 2.0))

    # 5. Authority Tier & Publisher Fit Verdict
    if composite_auth >= 70 and spam_risk_score <= 25:
        authority_tier = "Tier 1 Authority"
        fit_verdict = "High-Authority Publisher Target"
    elif composite_auth >= 45 and spam_risk_score <= 35:
        authority_tier = "Tier 2 Established"
        fit_verdict = "Viable Editorial Target"
    elif composite_auth >= 25 and spam_risk_score <= 48:
        authority_tier = "Tier 3 Emerging"
        fit_verdict = (
            "Re-registered Site — Audit Manually"
            if is_rereg
            else "Growing Niche Publication"
        )
    else:
        authority_tier = "Tier 4 Small / New"
        fit_verdict = "Low Authority or Emerging Domain"

    # 6. Calibrated Target Publisher Editorial Requirements
    if composite_auth >= 65:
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
    elif composite_auth >= 38:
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

    # 7. Structured Per-Metric Checks with Explicit Data-Source Badges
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
        else "Unranked in Tranco Top list"
    )
    dns_parts = [
        lbl
        for lbl, ok in (
            ("MX", dns_mat.get("has_mx")),
            ("SPF", dns_mat.get("has_spf")),
            ("DMARC", dns_mat.get("has_dmarc")),
            ("HSTS", feats["has_hsts"]),
        )
        if ok
    ]
    sec_val = f"HTTP {tel['http_status']} · {' · '.join(dns_parts) or 'Basic TLS'} · {int(feats['ttfb_ms'])}ms"

    checks = [
        {
            "check": "Global Popularity & Zipf Traffic",
            "value": f"{tr_val} · ~{_format_compact(monthly_traffic)}/mo",
            "status": (
                "pass"
                if (tr["rank"] and tr["rank"] <= 200_000)
                else ("warning" if tr["rank"] else "warning")
            ),
            "source": "Source: Tranco List & Zipf Model",
            "detail": f"Estimated range {_format_compact(traffic_low)}–{_format_compact(traffic_high)} visits/mo · Wikipedia citations: {wiki_mentions:,}.",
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
            "detail": f"First archived {wb['first_seen'] or 'unknown'}; 180-day snapshots indicate crawl importance.",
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
                f"Notice: RDAP registration ({rdap['age_years']}y) is newer than Wayback archive ({wb['age_years']}y), suggesting re-registration."
                if is_rereg
                else "Direct Verisign / IANA RDAP registration creation date."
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
                f"Counted {sm['sitemaps_parsed']}/{sm['sitemaps_total']} XML sitemaps directly."
                if sm["has_sitemap"]
                else "No public XML sitemap discovered."
            ),
        },
        {
            "check": "DNS Maturity, TLS & Links",
            "value": sec_val,
            "status": (
                "pass"
                if (feats["has_https"] and spam_risk_score <= 25)
                else ("warning" if feats["has_https"] else "fail")
            ),
            "source": "Source: Cloudflare DoH & HTML Audit",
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
            "label": "DNS/TLS",
            "value": round(
                (
                    feats["has_https"]
                    + feats["has_hsts"]
                    + (1 if dns_mat.get("has_mx") else 0)
                    + (1 if dns_mat.get("has_spf") else 0)
                    + (1 if dns_mat.get("has_dmarc") else 0)
                )
                * 20.0,
                1,
            ),
        },
        {"label": "DR", "value": float(domain_rating)},
        {"label": "DA", "value": float(domain_authority)},
    ]

    return {
        "url": tel["url"],
        "domain": tel["domain"],
        "site_title": tel["site_title"],
        "detected_niche": detected_niche,
        "http_status": tel["http_status"],
        "html_reachable": tel["html_reachable"],
        "domain_authority": domain_authority,
        "domain_authority_source": domain_authority_source,
        "domain_rating": domain_rating,
        "domain_rating_source": domain_rating_source,
        "calibrated_authority_score": domain_authority,
        "authority_tier": authority_tier,
        "monthly_traffic": monthly_traffic,
        "traffic_low": traffic_low,
        "traffic_high": traffic_high,
        "monthly_traffic_source": monthly_traffic_source,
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
        "dns": dns_mat,
        "manual_ahrefs_dr": manual_ahrefs_dr,
        "manual_semrush_as": manual_semrush_as,
        "manual_organic_traffic": manual_organic_traffic,
        "publisher_requirements": reqs,
        "website_checks": checks,
        "telemetry_series": telemetry_series,
        "_features": feats,
    }
