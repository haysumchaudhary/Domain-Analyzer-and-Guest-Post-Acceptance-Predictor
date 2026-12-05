"""Lab 2 Web Scraping utility for GuestPostIQ.

Fetches live blog/article URLs politely using requests + BeautifulSoup + lxml
and extracts both raw text and structural SEO signals (headings, links, meta).
"""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}


def scrape_article_url(url: str, timeout: int = 10) -> dict[str, Any]:
    """Fetch a single article URL and extract editorial + structural SEO signals."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL must use http:// or https:// with a valid host")

    res = requests.get(url, headers=HEADERS, timeout=timeout)
    res.raise_for_status()
    soup = BeautifulSoup(res.content, "lxml")

    title_tag = soup.find("h1") or soup.find("h3", class_="post-title") or soup.title
    title = title_tag.get_text(" ", strip=True) if title_tag else "Untitled Article"

    meta_desc = soup.find("meta", attrs={"name": "description"})
    meta_description_present = bool(
        meta_desc and meta_desc.get("content", "").strip()
    )

    container = (
        soup.find("article")
        or soup.find("main")
        or soup.find("div", class_="post-body")
        or soup.body
        or soup
    )

    h2_count = len(container.find_all("h2"))
    h3_count = len(container.find_all("h3"))

    paragraphs = [
        p.get_text(" ", strip=True)
        for p in container.find_all("p")
        if len(p.get_text(strip=True)) > 20
    ]
    body_text = "\n\n".join(paragraphs)

    if len(body_text) < 80:
        fallback_text = container.get_text(" ", strip=True)
        body_text = fallback_text[:12000]

    base_host = parsed.netloc.lower().replace("www.", "")
    internal_links = 0
    external_links = 0
    for anchor in container.find_all("a", href=True):
        href = anchor["href"].strip()
        if not href or href.startswith("#"):
            continue
        link_parsed = urlparse(href)
        if not link_parsed.netloc or base_host in link_parsed.netloc.lower():
            internal_links += 1
        elif link_parsed.scheme in {"http", "https"}:
            external_links += 1

    has_author_bio = bool(
        soup.find(class_=lambda c: c and "author" in str(c).lower())
    )

    return {
        "url": url,
        "title": title[:220],
        "body_text": body_text,
        "h2_count": h2_count,
        "h3_count": h3_count,
        "internal_links": internal_links,
        "external_authority_links": external_links,
        "meta_description_present": meta_description_present,
        "has_author_bio": has_author_bio,
    }


def scrape_corpus(urls: list[str], delay_seconds: float = 1.0) -> list[dict[str, Any]]:
    """Politely scrape a list of article URLs with per-request throttling."""
    records: list[dict[str, Any]] = []
    for idx, url in enumerate(urls):
        try:
            record = scrape_article_url(url)
            if len(record["body_text"]) > 100:
                records.append(record)
        except Exception as exc:
            print(f"[SKIP] {url} -> {exc}")
        if idx < len(urls) - 1:
            time.sleep(delay_seconds)
    return records
