"""Lightweight stdlib HTML scraper for GuestPostIQ Vercel Python Serverless."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}


class _ArticleHTMLParser(HTMLParser):
    def __init__(self, base_host: str) -> None:
        super().__init__()
        self.base_host = base_host
        self._skip_depth = 0
        self._in_title = False
        self._in_h1 = False
        self._in_p = False
        self._current_p: list[str] = []
        self.title_parts: list[str] = []
        self.h1_parts: list[str] = []
        self.paragraphs: list[str] = []
        self.h2_count = 0
        self.h3_count = 0
        self.internal_links = 0
        self.external_links = 0
        self.meta_description_present = False
        self.has_author_bio = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t in {"script", "style", "noscript"}:
            self._skip_depth += 1
            return
        if "author" in attr_map.get("class", "").lower():
            self.has_author_bio = True
        if t == "title":
            self._in_title = True
        elif t == "h1":
            self._in_h1 = True
        elif t == "h2":
            self.h2_count += 1
        elif t == "h3":
            self.h3_count += 1
        elif t == "p":
            self._in_p = True
            self._current_p = []
        elif t == "meta":
            if attr_map.get("name", "").lower() == "description" and attr_map.get("content", "").strip():
                self.meta_description_present = True
        elif t == "a":
            href = attr_map.get("href", "").strip()
            if href and not href.startswith("#"):
                link_parsed = urlparse(href)
                if not link_parsed.netloc or self.base_host in link_parsed.netloc.lower():
                    self.internal_links += 1
                elif link_parsed.scheme in {"http", "https"}:
                    self.external_links += 1

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in {"script", "style", "noscript"} and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if t == "title":
            self._in_title = False
        elif t == "h1":
            self._in_h1 = False
        elif t == "p" and self._in_p:
            self._in_p = False
            text = re.sub(r"\s+", " ", "".join(self._current_p)).strip()
            if len(text) > 20:
                self.paragraphs.append(text)

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title_parts.append(data)
        if self._in_h1:
            self.h1_parts.append(data)
        if self._in_p:
            self._current_p.append(data)


def scrape_article_url(url: str, timeout: int = 8) -> dict[str, Any]:
    """Fetch a single article URL using stdlib urllib and extract SEO signals."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL must use http:// or https:// with a valid host")

    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=timeout) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        html = resp.read().decode(charset, errors="replace")

    base_host = parsed.netloc.lower().replace("www.", "")
    parser = _ArticleHTMLParser(base_host=base_host)
    parser.feed(html)

    h1_text = re.sub(r"\s+", " ", "".join(parser.h1_parts)).strip()
    title_text = re.sub(r"\s+", " ", "".join(parser.title_parts)).strip()
    title = (h1_text or title_text or "Untitled Article")[:220]

    body_text = "\n\n".join(parser.paragraphs)[:15000]
    if len(body_text) < 80:
        plain = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<[^>]+>", " ", html, flags=re.I)
        body_text = re.sub(r"\s+", " ", plain).strip()[:12000]

    return {
        "url": url,
        "title": title,
        "body_text": body_text,
        "h2_count": parser.h2_count,
        "h3_count": parser.h3_count,
        "internal_links": parser.internal_links,
        "external_authority_links": parser.external_links,
        "meta_description_present": parser.meta_description_present,
        "has_author_bio": parser.has_author_bio,
    }
