"""Live Website & Domain Evaluator for GuestPostIQ.

Fetches live technical, structural, RDAP domain-age, sitemap, and optional
OpenPageRank signals using Python stdlib + optional API keys to estimate:
  - Domain Authority (DA-equivalent 0-100)
  - Domain Rating (DR-equivalent 0-100)
  - Referring Backlinks & Monthly Organic Traffic
  - Spam Risk Score (%)
  - Target Publisher Editorial Requirements for Guest Posts
"""

from __future__ import annotations

import json
import math
import os
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from feature_extractor import NICHES

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}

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


class _SiteHTMLParser(HTMLParser):
    def __init__(self, base_host: str) -> None:
        super().__init__()
        self.base_host = base_host
        self._skip = 0
        self._in_title = False
        self.title_parts: list[str] = []
        self.meta_description = ""
        self.has_og = False
        self.has_canonical = False
        self.has_schema = False
        self.h1_count = 0
        self.h2_count = 0
        self.internal_links = 0
        self.external_links = 0
        self.has_guest_post_signals = False
        self.text_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        amap = {k.lower(): (v or "") for k, v in attrs}
        if t in {"script", "style", "noscript"}:
            if t == "script" and "ld+json" in amap.get("type", "").lower():
                self.has_schema = True
            self._skip += 1
            return
        if t == "title":
            self._in_title = True
        elif t == "h1":
            self.h1_count += 1
        elif t == "h2":
            self.h2_count += 1
        elif t == "meta":
            name = amap.get("name", "").lower()
            prop = amap.get("property", "").lower()
            if name == "description" and amap.get("content", "").strip():
                self.meta_description = amap["content"].strip()
            if prop.startswith("og:"):
                self.has_og = True
        elif t == "link" and amap.get("rel", "").lower() == "canonical":
            self.has_canonical = True
        elif t == "a":
            href = amap.get("href", "").strip()
            low_href = href.lower()
            if any(
                k in low_href
                for k in ("write-for-us", "guest-post", "contribute", "editorial", "submit-article", "blog")
            ):
                self.has_guest_post_signals = True
            if href and not href.startswith("#"):
                lp = urlparse(href)
                if not lp.netloc or self.base_host in lp.netloc.lower():
                    self.internal_links += 1
                elif lp.scheme in {"http", "https"}:
                    self.external_links += 1

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in {"script", "style", "noscript"} and self._skip > 0:
            self._skip -= 1
            return
        if t == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._skip > 0:
            return
        if self._in_title:
            self.title_parts.append(data)
        cleaned = data.strip()
        if cleaned:
            self.text_chunks.append(cleaned)
            low = cleaned.lower()
            if any(k in low for k in ("write for us", "guest post", "editorial guidelines", "contributors")):
                self.has_guest_post_signals = True


def normalize_website_url(raw_input: str) -> tuple[str, str, str]:
    """Return (full_url, hostname, root_domain)."""
    cleaned = raw_input.strip()
    if not cleaned:
        raise ValueError("Website URL or domain is required.")
    if not re.match(r"^https?://", cleaned, re.IGNORECASE):
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or "." not in parsed.netloc:
        raise ValueError("Please enter a valid website domain or URL (e.g. hubspot.com).")
    host = parsed.netloc.lower().split(":")[0]
    root_domain = host[4:] if host.startswith("www.") else host
    return cleaned, host, root_domain


def _fetch_text(url: str, timeout: int = 5) -> tuple[int, str, float]:
    started = time.perf_counter()
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", 200) or 200
        charset = resp.headers.get_content_charset() or "utf-8"
        raw = resp.read(350_000).decode(charset, errors="replace")
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    return status, raw, elapsed_ms


def _fetch_rdap_age_years(root_domain: str) -> float | None:
    """Query public IANA/RDAP registry for real domain registration age."""
    try:
        _, raw, _ = _fetch_text(f"https://rdap.org/domain/{root_domain}", timeout=4)
        data = json.loads(raw)
        for ev in data.get("events", []):
            if ev.get("eventAction") in {"registration", "created"} and ev.get("eventDate"):
                dt_str = ev["eventDate"].replace("Z", "+00:00")
                created = datetime.fromisoformat(dt_str)
                days = (datetime.now(timezone.utc) - created).days
                return round(max(0.0, days / 365.25), 1)
    except Exception:
        return None
    return None


def _fetch_openpagerank(root_domain: str) -> float | None:
    """Query OpenPageRank API if OPENPAGERANK_API_KEY env var is configured."""
    api_key = os.getenv("OPENPAGERANK_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        req = Request(
            f"https://openpagerank.com/api/v1.0/getPageRank?domains%5B0%5D={root_domain}",
            headers={"API-OPR": api_key, **HEADERS},
        )
        with urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        rows = data.get("response", [])
        if rows and rows[0].get("page_rank_decimal") is not None:
            return float(rows[0]["page_rank_decimal"])
    except Exception:
        return None
    return None


def _fetch_sitemap_pages(base_origin: str) -> tuple[bool, bool, int]:
    """Check robots.txt and estimate sitemap page count."""
    has_robots = False
    has_sitemap = False
    sitemap_urls: list[str] = []
    try:
        status, robots_txt, _ = _fetch_text(f"{base_origin}/robots.txt", timeout=3)
        if status < 400 and len(robots_txt) > 5:
            has_robots = True
            for line in robots_txt.splitlines():
                if line.lower().startswith("sitemap:"):
                    sm = line.split(":", 1)[1].strip()
                    if sm.startswith("http"):
                        sitemap_urls.append(sm)
    except Exception:
        pass

    if not sitemap_urls:
        sitemap_urls.append(f"{base_origin}/sitemap.xml")

    page_count = 0
    for sm_url in sitemap_urls[:2]:
        try:
            status, xml_txt, _ = _fetch_text(sm_url, timeout=4)
            if status < 400 and ("<urlset" in xml_txt.lower() or "<sitemapindex" in xml_txt.lower()):
                has_sitemap = True
                loc_count = len(re.findall(r"<loc>", xml_txt, re.IGNORECASE))
                if "<sitemapindex" in xml_txt.lower():
                    # A sitemap index lists child sitemaps; approximate total indexed pages
                    page_count = max(page_count, loc_count * 250)
                else:
                    page_count = max(page_count, loc_count)
                break
        except Exception:
            continue

    return has_robots, has_sitemap, page_count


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


def _format_compact_number(num: int) -> str:
    if num >= 1_000_000:
        return f"{num / 1_000_000:.1f}M"
    if num >= 1_000:
        return f"{num / 1_000:.1f}K"
    return str(num)


def evaluate_website(raw_url: str) -> dict[str, Any]:
    """Fetch live domain signals and evaluate DA/DR, backlinks, traffic & publisher rules."""
    full_url, host, root_domain = normalize_website_url(raw_url)
    parsed = urlparse(full_url)
    base_origin = f"{parsed.scheme}://{host}"
    is_https = parsed.scheme == "https"

    # 1. Fetch homepage / target page
    try:
        status_code, html, ttfb_ms = _fetch_text(full_url, timeout=6)
        reachable = status_code < 400
    except Exception as exc:
        raise ValueError(f"Could not reach '{host}': {exc}") from exc

    parser = _SiteHTMLParser(base_host=root_domain)
    parser.feed(html)

    site_title = re.sub(r"\s+", " ", "".join(parser.title_parts)).strip()[:160] or host
    body_text = " ".join(parser.text_chunks)
    page_words = len(re.findall(r"[a-zA-Z0-9']+", body_text))
    detected_niche = _detect_niche(f"{site_title} {parser.meta_description} {body_text[:4000]}")

    # 2. Fetch RDAP domain age, robots/sitemap, and optional OpenPageRank
    domain_age = _fetch_rdap_age_years(root_domain)
    has_robots, has_sitemap, indexed_pages = _fetch_sitemap_pages(base_origin)
    opr_score = _fetch_openpagerank(root_domain)

    # 3. Compute DA / DR / Traffic / Backlink estimates transparently from observed signals
    signal_source = "Live Crawl + RDAP"
    age_score = min(28.0, (domain_age or 2.0) * 2.2)
    tech_score = (
        (8.0 if is_https else 0.0)
        + (6.0 if has_robots else 0.0)
        + (8.0 if has_sitemap else 0.0)
        + (6.0 if parser.has_schema else 0.0)
        + (5.0 if parser.meta_description else 0.0)
        + (4.0 if parser.has_og else 0.0)
        + (3.0 if parser.has_canonical else 0.0)
    )
    depth_score = min(14.0, math.log1p(max(10, indexed_pages or (parser.internal_links * 4))) * 1.65)
    link_balance_score = min(12.0, math.log1p(parser.internal_links) * 2.4)
    speed_bonus = 6.0 if ttfb_ms < 700 else (3.0 if ttfb_ms < 1500 else 0.0)

    if opr_score is not None:
        signal_source = "OpenPageRank API + Live Crawl + RDAP"
        da_raw = min(98.0, max(12.0, opr_score * 9.6 + tech_score * 0.25))
    else:
        da_raw = min(92.0, max(14.0, 12.0 + age_score + tech_score * 0.85 + depth_score + link_balance_score * 0.5 + speed_bonus))

    domain_authority = int(round(da_raw))
    domain_rating = int(round(min(98.0, max(10.0, da_raw * 0.94 + (4.0 if parser.has_schema else -2.0)))))

    # Estimate backlinks & monthly traffic using standard logarithmic authority scaling
    est_backlinks = int(round(120 * (1.13 ** max(1, domain_authority - 10))))
    est_traffic = int(round(180 * (1.135 ** max(1, domain_authority - 12)) * (1.15 if has_sitemap else 0.85)))

    # Spam score (0-100%)
    out_in_ratio = parser.external_links / max(1, parser.internal_links)
    spam_score = 4
    if not is_https:
        spam_score += 22
    if not parser.meta_description:
        spam_score += 10
    if not has_robots:
        spam_score += 8
    if out_in_ratio > 1.8:
        spam_score += 20
    if page_words < 120:
        spam_score += 14
    spam_score = int(min(95, max(2, spam_score)))

    # Traffic tier & guest-post suitability
    if domain_authority >= 55 and spam_score <= 25:
        traffic_tier = "Authority"
        fit_verdict = "Strong Publisher Target"
    elif domain_authority >= 32 and spam_score <= 40:
        traffic_tier = "Growing"
        fit_verdict = "Viable Guest-Post Target"
    else:
        traffic_tier = "Emerging"
        fit_verdict = "Caution — Inspect Carefully"

    # Derive target publisher requirements based on site authority
    if domain_authority >= 60:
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
    elif domain_authority >= 38:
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

    checks = [
        {
            "check": "HTTPS & Reachability",
            "value": f"HTTP {status_code} · {int(round(ttfb_ms))} ms" if is_https else "Not HTTPS",
            "status": "pass" if (reachable and is_https) else "fail",
            "detail": "Secure TLS endpoint responded cleanly." if is_https else "Site lacks HTTPS; major SEO trust penalty.",
        },
        {
            "check": "Domain Age (RDAP)",
            "value": f"{domain_age} yrs" if domain_age is not None else "Protected / Unlisted",
            "status": "pass" if (domain_age or 0) >= 2.0 else "warning",
            "detail": "Verified via public RDAP registration record." if domain_age is not None else "Registrar redacts creation date.",
        },
        {
            "check": "Crawl & Sitemap Index",
            "value": f"{_format_compact_number(indexed_pages)} URLs" if has_sitemap else ("robots.txt only" if has_robots else "Missing"),
            "status": "pass" if has_sitemap else ("warning" if has_robots else "fail"),
            "detail": "Active XML sitemap enables fast indexing of published guest posts." if has_sitemap else "No public sitemap.xml found at root.",
        },
        {
            "check": "On-Page SEO & Schema",
            "value": "JSON-LD + Meta" if (parser.has_schema and parser.meta_description) else ("Partial" if parser.meta_description else "Minimal"),
            "status": "pass" if (parser.has_schema and parser.meta_description) else "warning",
            "detail": "Structured data & meta tags present on landing page.",
        },
        {
            "check": "Link Hygiene & Spam Risk",
            "value": f"{spam_score}% risk ({parser.internal_links} int / {parser.external_links} ext)",
            "status": "pass" if spam_score <= 22 else ("warning" if spam_score <= 45 else "fail"),
            "detail": "Clean internal link architecture." if spam_score <= 22 else "Elevated outbound ratio or missing technical signals.",
        },
        {
            "check": "Editorial / Guest-Post Signals",
            "value": "Detected" if parser.has_guest_post_signals else "Not explicit",
            "status": "pass" if parser.has_guest_post_signals else "warning",
            "detail": "Found editorial / blog / contributor navigation signals." if parser.has_guest_post_signals else "Check publisher contact page for guest pitch guidelines.",
        },
    ]

    # 7-point estimated traffic/authority index curve for clean UI visualization
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    factors = [0.76, 0.84, 0.92, 0.81, 1.05, 0.96, 0.89]
    base_k = max(0.5, round(est_traffic / 30000.0, 1))
    traffic_trend = [
        {"label": d, "value": round(base_k * f, 1)} for d, f in zip(days, factors)
    ]

    return {
        "url": full_url,
        "domain": root_domain,
        "site_title": site_title,
        "detected_niche": detected_niche,
        "signal_source": signal_source,
        "domain_authority": domain_authority,
        "domain_rating": domain_rating,
        "estimated_backlinks": est_backlinks,
        "estimated_backlinks_label": _format_compact_number(est_backlinks),
        "estimated_monthly_traffic": est_traffic,
        "estimated_traffic_label": f"{_format_compact_number(est_traffic)}/mo",
        "traffic_tier": traffic_tier,
        "spam_score_pct": spam_score,
        "domain_age_years": domain_age,
        "indexed_pages_est": indexed_pages,
        "response_time_ms": int(round(ttfb_ms)),
        "fit_verdict": fit_verdict,
        "publisher_requirements": reqs,
        "website_checks": checks,
        "traffic_trend": traffic_trend,
    }
