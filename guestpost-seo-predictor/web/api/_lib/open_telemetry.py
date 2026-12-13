"""Real, free open-web telemetry fetcher for GuestPostIQ ($0, zero API keys required).

Queries verifiable public telemetry sources in parallel under a strict total
deadline so Vercel Serverless Functions never hit execution timeouts:
  1. Live HTTP/HTML + HTTPS/HSTS headers + Canonical + JSON-LD + Links
  2. robots.txt + exact XML Sitemap URL counts (fetching child sitemaps, no multipliers)
  3. Common Crawl CDX Index API (collinfo.json + captures, unique URLs, subdomains)
  4. Wayback Machine CDX API (first-seen historical age + 180-day capture velocity)
  5. Direct Registry RDAP (Verisign .com/.net + rdap.org fallback)
  6. Tranco Top-1M Domain Rank public API
  7. English Wikipedia citation count (en.wikipedia.org MediaWiki API)
  8. DNS-over-HTTPS TXT/SPF infrastructure check (cloudflare-dns.com)
"""

from __future__ import annotations

import json
import math
import os
import re
import ssl
import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

try:
    import certifi

    _SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    _SSL_CTX = ssl.create_default_context()

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

API_HEADERS = {
    "User-Agent": "GuestPostIQ/2.1 (Open Telemetry Research; +https://vercel.app)"
}

FALLBACK_CC_INDEXES = ["CC-MAIN-2026-47", "CC-MAIN-2026-43"]
_CACHED_CC_INDEXES: tuple[float, list[str]] | None = None

DOMAIN_FEATURE_COLUMNS: list[str] = [
    "cc_captures",
    "cc_unique_urls",
    "cc_subdomains",
    "cc_200_ratio",
    "cc_available",
    "wayback_age_years",
    "wb_180d_captures",
    "rdap_age_years",
    "effective_age_years",
    "is_reregistered",
    "sitemap_url_count_log",
    "has_sitemap",
    "has_robots",
    "has_https",
    "has_hsts",
    "has_schema_jsonld",
    "has_canonical",
    "has_meta_desc",
    "has_og_tags",
    "internal_links",
    "external_links",
    "outbound_link_ratio",
    "ttfb_ms",
    "wiki_mentions_log",
    "has_spf_dns",
]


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
                for k in (
                    "write-for-us",
                    "guest-post",
                    "contribute",
                    "editorial",
                    "submit-article",
                )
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
            if any(
                k in low
                for k in (
                    "write for us",
                    "guest post",
                    "editorial guidelines",
                    "contributors",
                )
            ):
                self.has_guest_post_signals = True


def normalize_website_url(raw_input: str) -> tuple[str, str, str]:
    """Return (full_url, hostname, root_domain)."""
    cleaned = raw_input.strip()
    if not cleaned:
        raise ValueError("Website URL or domain is required.")
    if not re.match(r"^https?://", cleaned, re.IGNORECASE):
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or "." not in parsed.netloc
    ):
        raise ValueError(
            "Please enter a valid website domain or URL (e.g. techradar.com)."
        )
    host = parsed.netloc.lower().split(":")[0]
    root_domain = host[4:] if host.startswith("www.") else host
    return cleaned, host, root_domain


def _http_get(
    url: str,
    timeout: float = 3.2,
    max_bytes: int = 350_000,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], str, float]:
    started = time.perf_counter()
    hdrs = headers or BROWSER_HEADERS
    req = Request(url, headers=hdrs)
    with urlopen(req, timeout=timeout, context=_SSL_CTX) as resp:
        status = getattr(resp, "status", 200) or 200
        resp_headers = {k.lower(): v for k, v in resp.headers.items()}
        charset = resp.headers.get_content_charset() or "utf-8"
        raw = resp.read(max_bytes).decode(charset, errors="replace")
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    return status, resp_headers, raw, elapsed_ms


def get_latest_cc_indexes() -> list[str]:
    """Resolve newest Common Crawl index IDs from collinfo.json (cached 24h)."""
    global _CACHED_CC_INDEXES
    now = time.time()
    if _CACHED_CC_INDEXES and (now - _CACHED_CC_INDEXES[0]) < 86400:
        return _CACHED_CC_INDEXES[1]
    try:
        _, _, raw, _ = _http_get(
            "https://index.commoncrawl.org/collinfo.json",
            timeout=2.2,
            max_bytes=40_000,
            headers=API_HEADERS,
        )
        data = json.loads(raw)
        ids = [str(row["id"]) for row in data[:2] if isinstance(row, dict) and row.get("id")]
        if ids:
            _CACHED_CC_INDEXES = (now, ids)
            return ids
    except Exception:
        pass
    return FALLBACK_CC_INDEXES


def fetch_common_crawl_signal(root_domain: str) -> dict[str, Any]:
    """Query Common Crawl CDX Index API across latest 2 monthly crawls cleanly."""
    cc_indexes = get_latest_cc_indexes()
    last_idx = cc_indexes[0]
    saw_404_index: str | None = None

    for cc_index in cc_indexes:
        cdx_url = (
            f"https://index.commoncrawl.org/{cc_index}-index"
            f"?url=*.{root_domain}/*&output=json&limit=50"
        )
        # Fallback pattern without trailing /* handles root/path matching cleanly
        patterns = [
            f"https://index.commoncrawl.org/{cc_index}-index?url={root_domain}/*&output=json&limit=50",
            cdx_url,
        ]
        for idx, query_url in enumerate(patterns):
            try:
                _, _, raw, _ = _http_get(
                    query_url, timeout=2.2, max_bytes=160_000, headers=API_HEADERS
                )
                records = [
                    json.loads(ln)
                    for ln in raw.splitlines()
                    if ln.strip().startswith("{")
                ]
                captures = len(records)
                if captures > 0:
                    unique_urls = len({r.get("url", "") for r in records if r.get("url")})
                    subdomains = len(
                        {
                            r.get("urlkey", "").split(")")[0]
                            for r in records
                            if r.get("urlkey")
                        }
                    )
                    ok_200 = sum(1 for r in records if str(r.get("status", "")) == "200")
                    ok_ratio = round(ok_200 / max(1, captures), 3)
                    return {
                        "available": True,
                        "index_id": cc_index,
                        "captures": captures,
                        "unique_urls": unique_urls,
                        "subdomains": subdomains,
                        "ok_200_ratio": ok_ratio,
                        "note": f"Captured in {cc_index}",
                    }
            except HTTPError as he:
                if he.code == 404:
                    saw_404_index = cc_index
                    if idx == 0:
                        continue
                    break
                return {
                    "available": False,
                    "index_id": cc_index,
                    "captures": 0,
                    "unique_urls": 0,
                    "subdomains": 0,
                    "ok_200_ratio": 0.0,
                    "note": f"Common Crawl HTTP {he.code}",
                }
            except Exception as exc:
                return {
                    "available": False,
                    "index_id": last_idx,
                    "captures": 0,
                    "unique_urls": 0,
                    "subdomains": 0,
                    "ok_200_ratio": 0.0,
                    "note": f"Common Crawl timeout ({type(exc).__name__})",
                }

    if saw_404_index is not None:
        return {
            "available": True,
            "index_id": saw_404_index,
            "captures": 0,
            "unique_urls": 0,
            "subdomains": 0,
            "ok_200_ratio": 0.0,
            "note": "0 captures in recent Common Crawl indexes",
        }

    return {
        "available": False,
        "index_id": last_idx,
        "captures": 0,
        "unique_urls": 0,
        "subdomains": 0,
        "ok_200_ratio": 0.0,
        "note": "Common Crawl unavailable",
    }


def fetch_wayback_signal(root_domain: str) -> dict[str, Any]:
    """Query Wayback CDX API for first-seen age & 180-day capture velocity in parallel."""
    first_seen: str | None = None
    age_years: float | None = None
    wb_180d = 0
    available = False

    def _first() -> tuple[str | None, float | None, bool]:
        try:
            u = (
                f"https://web.archive.org/cdx/search/cdx"
                f"?url={root_domain}&output=json&limit=1&fl=timestamp"
            )
            _, _, raw, _ = _http_get(u, timeout=2.8, max_bytes=16_000, headers=API_HEADERS)
            rows = json.loads(raw)
            if isinstance(rows, list) and len(rows) >= 2 and rows[1]:
                ts = str(rows[1][0])[:8]
                dt = datetime.strptime(ts, "%Y%m%d").replace(tzinfo=timezone.utc)
                return (
                    dt.strftime("%Y-%m-%d"),
                    round(max(0.0, (datetime.now(timezone.utc) - dt).days / 365.25), 1),
                    True,
                )
            return None, None, True
        except Exception:
            return None, None, False

    def _recent_180d() -> tuple[int, bool]:
        try:
            since = (datetime.now(timezone.utc) - timedelta(days=180)).strftime("%Y%m%d")
            u = (
                f"https://web.archive.org/cdx/search/cdx"
                f"?url={root_domain}&from={since}&output=json&limit=50&fl=timestamp"
            )
            _, _, raw, _ = _http_get(u, timeout=2.8, max_bytes=25_000, headers=API_HEADERS)
            rows = json.loads(raw)
            cnt = len(rows) - 1 if isinstance(rows, list) and len(rows) > 1 else 0
            return cnt, True
        except Exception:
            return 0, False

    with ThreadPoolExecutor(max_workers=2) as subpool:
        f1 = subpool.submit(_first)
        f2 = subpool.submit(_recent_180d)
        first_seen, age_years, ok1 = f1.result()
        wb_180d, ok2 = f2.result()
        available = ok1 or ok2

    return {
        "available": available,
        "first_seen": first_seen,
        "age_years": age_years,
        "captures_180d": wb_180d,
    }


def fetch_rdap_signal(root_domain: str) -> dict[str, Any]:
    """Query direct authoritative RDAP registry (.com/.net Verisign) with rdap.org fallback."""
    tld = root_domain.rsplit(".", 1)[-1].lower() if "." in root_domain else ""
    endpoints: list[str] = []
    if tld == "com":
        endpoints.append(f"https://rdap.verisign.com/com/v1/domain/{root_domain}")
    elif tld == "net":
        endpoints.append(f"https://rdap.verisign.com/net/v1/domain/{root_domain}")
    endpoints.append(f"https://rdap.org/domain/{root_domain}")

    for ep in endpoints:
        try:
            _, _, raw, _ = _http_get(
                ep, timeout=2.8, max_bytes=60_000, headers=API_HEADERS
            )
            data = json.loads(raw)
            for ev in data.get("events", []):
                if ev.get("eventAction") in {"registration", "created"} and ev.get("eventDate"):
                    dt_str = ev["eventDate"].replace("Z", "+00:00")
                    created = datetime.fromisoformat(dt_str)
                    years = round(
                        max(0.0, (datetime.now(timezone.utc) - created).days / 365.25), 1
                    )
                    return {
                        "available": True,
                        "registered_at": created.strftime("%Y-%m-%d"),
                        "age_years": years,
                    }
            return {"available": True, "registered_at": None, "age_years": None}
        except Exception:
            continue
    return {"available": False, "registered_at": None, "age_years": None}


def fetch_sitemap_signal(base_origin: str) -> dict[str, Any]:
    """Parse robots.txt and XML sitemaps to count EXACT published <loc> URLs (zero multipliers)."""
    has_robots = False
    has_sitemap = False
    sitemap_urls: list[str] = []
    try:
        status, _, robots_txt, _ = _http_get(
            f"{base_origin}/robots.txt", timeout=2.5, max_bytes=40_000
        )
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
        sitemap_urls = [
            f"{base_origin}/sitemap_index.xml",
            f"{base_origin}/sitemap.xml",
        ]

    url_count = 0
    is_sitemap_index = False
    sitemaps_total = 0
    sitemaps_parsed = 0
    is_partial = False

    for sm_url in sitemap_urls[:2]:
        try:
            status, _, xml_txt, _ = _http_get(sm_url, timeout=2.8, max_bytes=400_000)
            low_xml = xml_txt.lower()
            if status < 400 and ("<urlset" in low_xml or "<sitemapindex" in low_xml):
                has_sitemap = True
                if "<sitemapindex" in low_xml:
                    is_sitemap_index = True
                    child_locs = re.findall(
                        r"<loc>\s*(https?://[^<\s]+)\s*</loc>", xml_txt, re.I
                    )
                    sitemaps_total = len(child_locs)
                    sample_children = child_locs[:8]
                    is_partial = len(child_locs) > 8

                    def _count_child(u: str) -> int:
                        try:
                            stc, _, cxml, _ = _http_get(u, timeout=2.4, max_bytes=450_000)
                            if stc < 400:
                                return len(re.findall(r"<loc>", cxml, re.I))
                        except Exception:
                            pass
                        return 0

                    if sample_children:
                        with ThreadPoolExecutor(max_workers=4) as smp:
                            counts = list(smp.map(_count_child, sample_children))
                        url_count = sum(counts)
                        sitemaps_parsed = sum(1 for c in counts if c >= 0)
                else:
                    sitemaps_total = 1
                    sitemaps_parsed = 1
                    url_count = len(re.findall(r"<loc>", low_xml))
                break
        except Exception:
            continue

    return {
        "has_robots": has_robots,
        "has_sitemap": has_sitemap,
        "sitemap_url_count": int(url_count),
        "is_sitemap_index": is_sitemap_index,
        "sitemaps_total": sitemaps_total,
        "sitemaps_parsed": sitemaps_parsed,
        "is_partial": is_partial,
    }


def fetch_tranco_signal(root_domain: str) -> dict[str, Any]:
    """Query free public Tranco Top-1M Domain Rank API."""
    try:
        _, _, raw, _ = _http_get(
            f"https://tranco-list.eu/api/ranks/domain/{root_domain}",
            timeout=2.6,
            max_bytes=20_000,
            headers=API_HEADERS,
        )
        data = json.loads(raw)
        ranks = data.get("ranks", [])
        if ranks and ranks[0].get("rank"):
            return {
                "available": True,
                "rank": int(ranks[0]["rank"]),
                "date": ranks[0].get("date"),
            }
        return {"available": True, "rank": None, "date": None}
    except Exception:
        return {"available": False, "rank": None, "date": None}


def fetch_wikipedia_mentions(root_domain: str) -> dict[str, Any]:
    """Query English Wikipedia MediaWiki API for real editorial citations of the domain."""
    try:
        q = quote(f'"{root_domain}"')
        url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={q}&srlimit=1&format=json"
        _, _, raw, _ = _http_get(url, timeout=2.4, max_bytes=20_000, headers=API_HEADERS)
        data = json.loads(raw)
        hits = int(data.get("query", {}).get("searchinfo", {}).get("totalhits", 0))
        return {"available": True, "mentions": hits}
    except Exception:
        return {"available": False, "mentions": 0}


def fetch_dns_spf_signal(root_domain: str) -> dict[str, Any]:
    """Check Cloudflare DNS-over-HTTPS for real domain TXT/SPF authentication records."""
    try:
        url = f"https://cloudflare-dns.com/dns-query?name={quote(root_domain)}&type=TXT"
        _, _, raw, _ = _http_get(
            url,
            timeout=2.0,
            max_bytes=20_000,
            headers={**API_HEADERS, "Accept": "application/dns-json"},
        )
        data = json.loads(raw)
        answers = data.get("Answer", [])
        has_spf = any("v=spf1" in str(a.get("data", "")).lower() for a in answers)
        return {"available": True, "has_spf": has_spf}
    except Exception:
        return {"available": False, "has_spf": False}


def fetch_open_pagerank(root_domain: str) -> dict[str, Any]:
    """Query $0 Open PageRank API (openpagerank.keywordseverywhere.com) when configured."""
    api_key = os.getenv("OPENPAGERANK_API_KEY", "").strip()
    if not api_key:
        return {
            "available": False,
            "configured": False,
            "page_rank": None,
            "domain_rating": None,
            "global_rank": None,
            "note": "Set free OPENPAGERANK_API_KEY ($0 at openpagerank.keywordseverywhere.com)",
        }
    try:
        _, _, raw, _ = _http_get(
            f"https://openpagerank.keywordseverywhere.com/api/v1.0/getPageRank?domains%5B0%5D={quote(root_domain)}",
            timeout=2.8,
            max_bytes=20_000,
            headers={**BROWSER_HEADERS, "Accept": "application/json", "API-OPR": api_key},
        )
        data = json.loads(raw)
        rows = data.get("response", [])
        if rows and isinstance(rows[0], dict):
            row = rows[0]
            inner_code = int(row.get("status_code") or 200)
            if inner_code == 200 and row.get("page_rank_decimal") is not None:
                pr = float(row["page_rank_decimal"])
                dr = int(round(min(100.0, max(0.0, pr * 10.0))))
                rk = row.get("rank")
                return {
                    "available": True,
                    "configured": True,
                    "page_rank": round(pr, 2),
                    "domain_rating": dr,
                    "global_rank": int(rk) if rk and str(rk).isdigit() else None,
                    "note": "Live OpenPageRank Web-Graph Rating",
                }
            if inner_code == 404:
                return {
                    "available": False,
                    "configured": True,
                    "page_rank": None,
                    "domain_rating": None,
                    "global_rank": None,
                    "note": "Domain not found in OpenPageRank graph",
                }
    except HTTPError as he:
        if he.code in {401, 403}:
            return {
                "available": False,
                "configured": True,
                "page_rank": None,
                "domain_rating": None,
                "global_rank": None,
                "note": "Invalid/legacy OPR key — mint free key at openpagerank.keywordseverywhere.com",
            }
    except Exception:
        pass
    return {
        "available": False,
        "configured": True,
        "page_rank": None,
        "domain_rating": None,
        "global_rank": None,
        "note": "OpenPageRank API unreachable",
    }


def fetch_sameapi_traffic(root_domain: str) -> dict[str, Any]:
    """Query SameAPI ($0 free tier, no credit card) for website monthly traffic when configured."""
    api_key = os.getenv("SAMEAPI_API_KEY", "").strip()
    if not api_key:
        return {
            "available": False,
            "configured": False,
            "monthly_visits": None,
            "organic_share_pct": None,
            "global_rank": None,
            "country": None,
            "note": "Set free SAMEAPI_API_KEY ($0 at sameapi.io, no credit card)",
        }
    try:
        _, _, raw, _ = _http_get(
            f"https://sameapi.io/api/v1/lookup/{quote(root_domain)}",
            timeout=3.0,
            max_bytes=50_000,
            headers={**BROWSER_HEADERS, "Accept": "application/json", "X-API-Key": api_key},
        )
        data = json.loads(raw)
        payload = data.get("data") if isinstance(data.get("data"), dict) else data
        visits_obj = payload.get("visits") if isinstance(payload.get("visits"), dict) else {}
        monthly = (
            visits_obj.get("estimated_monthly_visits")
            or payload.get("monthly_visits")
            or payload.get("estimated_monthly_visits")
        )
        if monthly is None and isinstance(visits_obj.get("monthly_breakdown"), list) and visits_obj["monthly_breakdown"]:
            monthly = visits_obj["monthly_breakdown"][0].get("visits")

        sources = payload.get("traffic_sources") if isinstance(payload.get("traffic_sources"), dict) else {}
        search_raw = sources.get("search")
        organic_share_pct: float | None = None
        if isinstance(search_raw, (int, float)):
            organic_share_pct = round(
                float(search_raw) * 100.0 if float(search_raw) <= 1.0 else float(search_raw), 1
            )

        gr = payload.get("global_rank")
        if gr is None and isinstance(payload.get("rank"), dict):
            gr = payload["rank"].get("global")

        if monthly is not None:
            return {
                "available": True,
                "configured": True,
                "monthly_visits": max(0, int(round(float(monthly)))),
                "organic_share_pct": organic_share_pct,
                "global_rank": int(gr) if isinstance(gr, (int, float)) or (isinstance(gr, str) and gr.isdigit()) else None,
                "country": payload.get("country"),
                "note": "Live SameAPI Traffic Estimate",
            }
        return {
            "available": False,
            "configured": True,
            "monthly_visits": None,
            "organic_share_pct": None,
            "global_rank": None,
            "country": None,
            "note": "Domain unindexed in SameAPI dataset",
        }
    except HTTPError as he:
        note = (
            "Invalid SameAPI key — check SAMEAPI_API_KEY"
            if he.code in {401, 403}
            else ("SameAPI quota reached" if he.code in {402, 429} else f"SameAPI HTTP {he.code}")
        )
        return {
            "available": False,
            "configured": True,
            "monthly_visits": None,
            "organic_share_pct": None,
            "global_rank": None,
            "country": None,
            "note": note,
        }
    except Exception:
        return {
            "available": False,
            "configured": True,
            "monthly_visits": None,
            "organic_share_pct": None,
            "global_rank": None,
            "country": None,
            "note": "SameAPI unavailable",
        }


def collect_domain_telemetry(
    raw_url: str, include_tranco: bool = True
) -> dict[str, Any]:
    """Collect real open-web telemetry for a domain in parallel under a strict deadline."""
    full_url, host, root_domain = normalize_website_url(raw_url)
    parsed = urlparse(full_url)
    base_origin = f"{parsed.scheme}://{host}"
    is_https = parsed.scheme == "https"

    http_status = 0
    resp_headers: dict[str, str] = {}
    html = ""
    ttfb_ms = 0.0
    html_reachable = False

    candidates = [full_url]
    alt_host = root_domain if host.startswith("www.") else f"www.{root_domain}"
    candidates.append(f"{parsed.scheme}://{alt_host}{parsed.path or ''}")

    last_err: Exception | None = None
    for cand_url in candidates:
        try:
            http_status, resp_headers, html, ttfb_ms = _http_get(
                cand_url, timeout=2.8, max_bytes=300_000, headers=BROWSER_HEADERS
            )
            full_url = cand_url
            host = urlparse(cand_url).netloc.lower().split(":")[0]
            base_origin = f"{parsed.scheme}://{host}"
            html_reachable = http_status < 400
            break
        except HTTPError as he:
            http_status = he.code
            resp_headers = {k.lower(): v for k, v in he.headers.items()} if he.headers else {}
            last_err = he
            if he.code in {401, 403, 429}:
                html_reachable = False
                break
        except Exception as exc:
            last_err = exc

    if http_status == 0 and last_err is not None:
        raise ValueError(f"Could not reach '{host}': {last_err}") from last_err

    has_hsts = "strict-transport-security" in resp_headers
    parser = _SiteHTMLParser(base_host=root_domain)
    if html:
        parser.feed(html)

    site_title = (
        re.sub(r"\s+", " ", "".join(parser.title_parts)).strip()[:160]
        or host
    )
    body_text = " ".join(parser.text_chunks)
    page_words = len(re.findall(r"[a-zA-Z0-9']+", body_text))

    cc_default = {
        "available": False,
        "index_id": FALLBACK_CC_INDEXES[0],
        "captures": 0,
        "unique_urls": 0,
        "subdomains": 0,
        "ok_200_ratio": 0.0,
        "note": "Common Crawl timed out",
    }
    wb_default = {"available": False, "first_seen": None, "age_years": None, "captures_180d": 0}
    rdap_default = {"available": False, "registered_at": None, "age_years": None}
    sm_default = {
        "has_robots": False,
        "has_sitemap": False,
        "sitemap_url_count": 0,
        "is_sitemap_index": False,
        "sitemaps_total": 0,
        "sitemaps_parsed": 0,
        "is_partial": False,
    }
    tr_default = {"available": False, "rank": None, "date": None}
    wk_default = {"available": False, "mentions": 0}
    dns_default = {"available": False, "has_spf": False}
    opr_default = {
        "available": False,
        "configured": bool(os.getenv("OPENPAGERANK_API_KEY", "").strip()),
        "page_rank": None,
        "domain_rating": None,
        "global_rank": None,
        "note": "OpenPageRank timed out",
    }
    trf_default = {
        "available": False,
        "configured": bool(os.getenv("SAMEAPI_API_KEY", "").strip()),
        "monthly_visits": None,
        "organic_share_pct": None,
        "global_rank": None,
        "country": None,
        "note": "SameAPI timed out",
    }

    pool = ThreadPoolExecutor(max_workers=9)
    try:
        f_cc = pool.submit(fetch_common_crawl_signal, root_domain)
        f_wb = pool.submit(fetch_wayback_signal, root_domain)
        f_rdap = pool.submit(fetch_rdap_signal, root_domain)
        f_sm = pool.submit(fetch_sitemap_signal, base_origin)
        f_wk = pool.submit(fetch_wikipedia_mentions, root_domain)
        f_dns = pool.submit(fetch_dns_spf_signal, root_domain)
        f_opr = pool.submit(fetch_open_pagerank, root_domain)
        f_trf = pool.submit(fetch_sameapi_traffic, root_domain)
        f_tr = pool.submit(fetch_tranco_signal, root_domain) if include_tranco else None

        futs = [f_cc, f_wb, f_rdap, f_sm, f_wk, f_dns, f_opr, f_trf] + ([f_tr] if f_tr else [])
        wait(futs, timeout=3.8)

        def _safe_res(fut: Any, default: dict[str, Any]) -> dict[str, Any]:
            if fut is None or not fut.done():
                return default
            try:
                return fut.result(timeout=0.05)
            except Exception:
                return default

        cc = _safe_res(f_cc, cc_default)
        wb = _safe_res(f_wb, wb_default)
        rdap = _safe_res(f_rdap, rdap_default)
        sm = _safe_res(f_sm, sm_default)
        wiki = _safe_res(f_wk, wk_default)
        dns_spf = _safe_res(f_dns, dns_default)
        opr = _safe_res(f_opr, opr_default)
        traffic = _safe_res(f_trf, trf_default)
        tranco = _safe_res(f_tr, tr_default)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    wb_age = float(wb["age_years"]) if wb.get("age_years") is not None else 0.0
    rdap_age = float(rdap["age_years"]) if rdap.get("age_years") is not None else 0.0
    # Trust official RDAP registration age when available (avoids dropped/parked Wayback illusions)
    effective_age = rdap_age if rdap_age > 0 else wb_age
    is_reregistered = 1 if (rdap_age > 0 and (wb_age - rdap_age) >= 4.0) else 0

    out_in_ratio = round(parser.external_links / max(1, parser.internal_links), 3)
    sitemap_count = int(sm["sitemap_url_count"])
    wiki_mentions = int(wiki["mentions"])

    features = {
        "cc_captures": int(cc["captures"]),
        "cc_unique_urls": int(cc["unique_urls"]),
        "cc_subdomains": int(cc["subdomains"]),
        "cc_200_ratio": float(cc["ok_200_ratio"]),
        "cc_available": 1 if cc["available"] else 0,
        "wayback_age_years": wb_age,
        "wb_180d_captures": int(wb.get("captures_180d", 0)),
        "rdap_age_years": rdap_age,
        "effective_age_years": effective_age,
        "is_reregistered": is_reregistered,
        "sitemap_url_count_log": round(float(math.log1p(sitemap_count)), 4),
        "has_sitemap": 1 if sm["has_sitemap"] else 0,
        "has_robots": 1 if sm["has_robots"] else 0,
        "has_https": 1 if is_https else 0,
        "has_hsts": 1 if has_hsts else 0,
        "has_schema_jsonld": 1 if parser.has_schema else 0,
        "has_canonical": 1 if parser.has_canonical else 0,
        "has_meta_desc": 1 if parser.meta_description else 0,
        "has_og_tags": 1 if parser.has_og else 0,
        "internal_links": int(parser.internal_links),
        "external_links": int(parser.external_links),
        "outbound_link_ratio": out_in_ratio,
        "ttfb_ms": round(float(ttfb_ms), 1),
        "wiki_mentions_log": round(float(math.log1p(wiki_mentions)), 4),
        "has_spf_dns": 1 if dns_spf["has_spf"] else 0,
    }

    return {
        "url": full_url,
        "domain": root_domain,
        "http_status": http_status,
        "html_reachable": html_reachable,
        "site_title": site_title,
        "meta_description": parser.meta_description,
        "body_excerpt": body_text[:4000],
        "page_words": page_words,
        "has_guest_post_signals": parser.has_guest_post_signals,
        "common_crawl": cc,
        "wayback": wb,
        "rdap": rdap,
        "sitemap": sm,
        "tranco": tranco,
        "wikipedia": wiki,
        "dns": dns_spf,
        "open_pagerank": opr,
        "traffic": traffic,
        "is_reregistered": bool(is_reregistered),
        "features": features,
    }
