"""Real, free open-web telemetry fetcher for GuestPostIQ ($0, zero credit card).

Queries open web telemetry sources in parallel (with strict timeouts so
Vercel Serverless Functions stay responsive):
  1. Live HTTP/HTML + HSTS/HTTPS security headers + JSON-LD + links
  2. robots.txt + XML sitemap URL count (<loc> entries)
  3. Common Crawl CDX Index API (collinfo.json + captures, unique URLs, subdomains)
  4. Wayback Machine CDX API (earliest snapshot age + 30-day capture velocity)
  5. Public RDAP registration record (domain creation date)
  6. Tranco Top-1M Domain Rank public API (when not rate-limited)
  7. Optional OpenPageRank API (when OPENPAGERANK_API_KEY env var is set)
"""

from __future__ import annotations

import json
import math
import os
import re
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlparse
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
    "User-Agent": "GuestPostIQ/2.0 (Open Telemetry Research; +https://vercel.app)"
}

FALLBACK_CC_INDEX = "CC-MAIN-2026-47"
_CACHED_CC_INDEX: tuple[float, str] | None = None

DOMAIN_FEATURE_COLUMNS: list[str] = [
    "cc_captures",
    "cc_unique_urls",
    "cc_subdomains",
    "cc_200_ratio",
    "cc_available",
    "wayback_age_years",
    "wb_30d_captures",
    "rdap_age_years",
    "effective_age_years",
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
    timeout: float = 4.5,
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


def get_latest_cc_index() -> str:
    """Resolve newest Common Crawl index ID from collinfo.json (cached 24h)."""
    global _CACHED_CC_INDEX
    now = time.time()
    if _CACHED_CC_INDEX and (now - _CACHED_CC_INDEX[0]) < 86400:
        return _CACHED_CC_INDEX[1]
    try:
        _, _, raw, _ = _http_get(
            "https://index.commoncrawl.org/collinfo.json",
            timeout=3.0,
            max_bytes=50_000,
            headers=API_HEADERS,
        )
        data = json.loads(raw)
        if isinstance(data, list) and data and data[0].get("id"):
            idx_id = str(data[0]["id"])
            _CACHED_CC_INDEX = (now, idx_id)
            return idx_id
    except Exception:
        pass
    return FALLBACK_CC_INDEX


def fetch_common_crawl_signal(root_domain: str) -> dict[str, Any]:
    """Query Common Crawl CDX Index API for real captured pages & subdomains."""
    cc_index = get_latest_cc_index()
    # Try exact apex/www prefix first (faster on huge domains), then wildcard
    queries = [
        f"https://index.commoncrawl.org/{cc_index}-index?url=*.{root_domain}&output=json&limit=50",
        f"https://index.commoncrawl.org/{cc_index}-index?url={root_domain}/*&output=json&limit=50",
    ]
    for idx, cdx_url in enumerate(queries):
        try:
            _, _, raw, _ = _http_get(
                cdx_url, timeout=4.5, max_bytes=200_000, headers=API_HEADERS
            )
            records = [
                json.loads(ln)
                for ln in raw.splitlines()
                if ln.strip().startswith("{")
            ]
            captures = len(records)
            unique_urls = len({r.get("url", "") for r in records if r.get("url")})
            subdomains = len(
                {r.get("urlkey", "").split(")")[0] for r in records if r.get("urlkey")}
            )
            ok_200 = sum(1 for r in records if str(r.get("status", "")) == "200")
            ok_ratio = round(ok_200 / max(1, captures), 3) if captures > 0 else 0.0
            return {
                "available": True,
                "index_id": cc_index,
                "captures": captures,
                "unique_urls": unique_urls,
                "subdomains": subdomains,
                "ok_200_ratio": ok_ratio,
                "note": "Captured in Common Crawl index",
            }
        except HTTPError as he:
            if he.code == 404:
                # 404 on CDX explicitly means zero captures for that pattern
                if idx == len(queries) - 1:
                    return {
                        "available": True,
                        "index_id": cc_index,
                        "captures": 0,
                        "unique_urls": 0,
                        "subdomains": 0,
                        "ok_200_ratio": 0.0,
                        "note": "0 captures in latest Common Crawl index",
                    }
                continue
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
            if idx == len(queries) - 1:
                return {
                    "available": False,
                    "index_id": cc_index,
                    "captures": 0,
                    "unique_urls": 0,
                    "subdomains": 0,
                    "ok_200_ratio": 0.0,
                    "note": f"Common Crawl unavailable ({type(exc).__name__})",
                }
    return {
        "available": False,
        "index_id": cc_index,
        "captures": 0,
        "unique_urls": 0,
        "subdomains": 0,
        "ok_200_ratio": 0.0,
        "note": "Common Crawl unavailable",
    }


def fetch_wayback_signal(root_domain: str) -> dict[str, Any]:
    """Query Wayback Machine CDX API for first-seen age and 30-day capture velocity."""
    first_seen: str | None = None
    age_years: float | None = None
    wb_30d = 0
    available = False

    try:
        wb_first = (
            f"https://web.archive.org/cdx/search/cdx"
            f"?url={root_domain}&output=json&limit=1&fl=timestamp"
        )
        _, _, raw1, _ = _http_get(wb_first, timeout=4.5, max_bytes=20_000, headers=API_HEADERS)
        rows1 = json.loads(raw1)
        available = True
        if isinstance(rows1, list) and len(rows1) >= 2 and rows1[1]:
            ts = str(rows1[1][0])[:8]
            dt = datetime.strptime(ts, "%Y%m%d").replace(tzinfo=timezone.utc)
            first_seen = dt.strftime("%Y-%m-%d")
            age_years = round(
                max(0.0, (datetime.now(timezone.utc) - dt).days / 365.25), 1
            )
    except Exception:
        pass

    try:
        since_30 = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y%m%d")
        wb_recent = (
            f"https://web.archive.org/cdx/search/cdx"
            f"?url={root_domain}&from={since_30}&output=json&limit=50&fl=timestamp"
        )
        _, _, raw2, _ = _http_get(wb_recent, timeout=4.5, max_bytes=30_000, headers=API_HEADERS)
        rows2 = json.loads(raw2)
        available = True
        if isinstance(rows2, list) and len(rows2) > 1:
            wb_30d = len(rows2) - 1
    except Exception:
        pass

    return {
        "available": available,
        "first_seen": first_seen,
        "age_years": age_years,
        "captures_30d": wb_30d,
    }


def fetch_rdap_signal(root_domain: str) -> dict[str, Any]:
    """Query public IANA/RDAP registry for domain registration creation date."""
    try:
        _, _, raw, _ = _http_get(
            f"https://rdap.org/domain/{root_domain}",
            timeout=4.0,
            max_bytes=60_000,
            headers=API_HEADERS,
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
        return {"available": False, "registered_at": None, "age_years": None}


def fetch_sitemap_signal(base_origin: str) -> dict[str, Any]:
    """Parse robots.txt and sitemap.xml / sitemap_index.xml for real published URL counts."""
    has_robots = False
    has_sitemap = False
    sitemap_urls: list[str] = []
    try:
        status, _, robots_txt, _ = _http_get(
            f"{base_origin}/robots.txt", timeout=3.5, max_bytes=40_000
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
            f"{base_origin}/sitemap.xml",
            f"{base_origin}/sitemap_index.xml",
        ]

    url_count = 0
    is_sitemap_index = False
    for sm_url in sitemap_urls[:2]:
        try:
            status, _, xml_txt, _ = _http_get(sm_url, timeout=4.0, max_bytes=350_000)
            low_xml = xml_txt.lower()
            if status < 400 and ("<urlset" in low_xml or "<sitemapindex" in low_xml):
                has_sitemap = True
                locs = len(re.findall(r"<loc>", low_xml))
                if "<sitemapindex" in low_xml:
                    is_sitemap_index = True
                    child_locs = re.findall(
                        r"<loc>\s*(https?://[^<\s]+)\s*</loc>", xml_txt, re.I
                    )
                    if child_locs:
                        try:
                            st_c, _, child_xml, _ = _http_get(
                                child_locs[0], timeout=3.5, max_bytes=350_000
                            )
                            if st_c < 400:
                                child_count = len(re.findall(r"<loc>", child_xml, re.I))
                                url_count = max(url_count, locs * max(1, child_count))
                        except Exception:
                            url_count = max(url_count, locs * 100)
                else:
                    url_count = max(url_count, locs)
                break
        except Exception:
            continue

    return {
        "has_robots": has_robots,
        "has_sitemap": has_sitemap,
        "sitemap_url_count": int(url_count),
        "is_sitemap_index": is_sitemap_index,
    }


def fetch_tranco_signal(root_domain: str) -> dict[str, Any]:
    """Query free public Tranco Top-1M Domain Rank API."""
    try:
        _, _, raw, _ = _http_get(
            f"https://tranco-list.eu/api/ranks/domain/{root_domain}",
            timeout=3.5,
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


def fetch_open_pagerank(root_domain: str) -> dict[str, Any]:
    """Query OpenPageRank API when OPENPAGERANK_API_KEY env var is configured ($0)."""
    api_key = os.getenv("OPENPAGERANK_API_KEY", "").strip()
    if not api_key:
        return {
            "available": False,
            "configured": False,
            "page_rank": None,
            "global_rank": None,
        }
    try:
        _, _, raw, _ = _http_get(
            f"https://openpagerank.com/api/v1.0/getPageRank?domains%5B0%5D={root_domain}",
            timeout=3.5,
            max_bytes=20_000,
            headers={**API_HEADERS, "API-OPR": api_key},
        )
        data = json.loads(raw)
        rows = data.get("response", [])
        if rows and rows[0].get("page_rank_decimal") is not None:
            pr = float(rows[0]["page_rank_decimal"])
            rk = rows[0].get("rank")
            return {
                "available": True,
                "configured": True,
                "page_rank": round(pr, 2),
                "global_rank": int(rk) if rk and str(rk).isdigit() else None,
            }
    except Exception:
        pass
    return {
        "available": False,
        "configured": True,
        "page_rank": None,
        "global_rank": None,
    }


def collect_domain_telemetry(
    raw_url: str, include_tranco: bool = True
) -> dict[str, Any]:
    """Collect real open-web telemetry for a domain in parallel."""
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
                cand_url, timeout=5.0, max_bytes=350_000, headers=BROWSER_HEADERS
            )
            full_url = cand_url
            host = urlparse(cand_url).netloc.lower().split(":")[0]
            base_origin = f"{parsed.scheme}://{host}"
            html_reachable = http_status < 400
            break
        except HTTPError as he:
            # 403/401 often means Cloudflare/WAF bot block on homepage, while site IS real!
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

    with ThreadPoolExecutor(max_workers=6) as pool:
        f_cc = pool.submit(fetch_common_crawl_signal, root_domain)
        f_wb = pool.submit(fetch_wayback_signal, root_domain)
        f_rdap = pool.submit(fetch_rdap_signal, root_domain)
        f_sm = pool.submit(fetch_sitemap_signal, base_origin)
        f_opr = pool.submit(fetch_open_pagerank, root_domain)
        f_tr = pool.submit(fetch_tranco_signal, root_domain) if include_tranco else None

        cc = f_cc.result()
        wb = f_wb.result()
        rdap = f_rdap.result()
        sm = f_sm.result()
        opr = f_opr.result()
        tranco = f_tr.result() if f_tr else {"available": False, "rank": None, "date": None}

    wb_age = float(wb["age_years"]) if wb.get("age_years") is not None else 0.0
    rdap_age = float(rdap["age_years"]) if rdap.get("age_years") is not None else 0.0
    effective_age = max(wb_age, rdap_age)

    out_in_ratio = round(parser.external_links / max(1, parser.internal_links), 3)
    sitemap_count = int(sm["sitemap_url_count"])

    features = {
        "cc_captures": int(cc["captures"]),
        "cc_unique_urls": int(cc["unique_urls"]),
        "cc_subdomains": int(cc["subdomains"]),
        "cc_200_ratio": float(cc["ok_200_ratio"]),
        "cc_available": 1 if cc["available"] else 0,
        "wayback_age_years": wb_age,
        "wb_30d_captures": int(wb.get("captures_30d", 0)),
        "rdap_age_years": rdap_age,
        "effective_age_years": effective_age,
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
        "open_pagerank": opr,
        "features": features,
    }
