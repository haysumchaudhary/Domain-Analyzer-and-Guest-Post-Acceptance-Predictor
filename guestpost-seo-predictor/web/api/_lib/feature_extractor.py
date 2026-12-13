"""Shared NLP, readability, and SEO feature extraction for GuestPostIQ.

Used identically during dataset generation, model training, FastAPI inference,
and unit testing so training and serving feature definitions never diverge.
"""

from __future__ import annotations

import re
from typing import Any

NICHES: list[str] = [
    "Technology & AI",
    "Digital Marketing & SEO",
    "SaaS & Business",
    "Finance & FinTech",
    "Health & Lifestyle",
]

NUMERIC_FEATURE_COLUMNS: list[str] = [
    "title_length",
    "title_word_count",
    "title_has_number",
    "title_has_power_word",
    "meta_description_present",
    "word_count",
    "num_sentences",
    "avg_sentence_length",
    "paragraph_count",
    "h2_count",
    "h3_count",
    "heading_density",
    "flesch_reading_ease",
    "lexical_diversity",
    "avg_word_length",
    "sentiment_polarity",
    "sentiment_subjectivity",
    "internal_links",
    "external_authority_links",
    "promotional_backlinks",
    "backlink_per_500w",
    "authority_to_promo_ratio",
    "keyword_density_pct",
    "has_author_bio",
    "has_data_citations",
    "spam_phrase_hits",
]

CATEGORICAL_FEATURE_COLUMNS: list[str] = ["niche"]

POWER_TITLE_TERMS = (
    "guide",
    "how to",
    "checklist",
    "benchmark",
    "framework",
    "case study",
    "complete",
    "strategy",
    "mistakes",
    "step-by-step",
    "analysis",
    "tutorial",
    "playbook",
    "architecture",
    "lessons",
    "comparison",
    "metrics",
    "study",
)

POSITIVE_WORDS = {
    "accurate",
    "actionable",
    "advantage",
    "amazing",
    "benchmark",
    "benefit",
    "best",
    "clear",
    "comprehensive",
    "concrete",
    "consistent",
    "effective",
    "efficient",
    "enhance",
    "excellent",
    "fast",
    "gain",
    "good",
    "great",
    "growth",
    "helpful",
    "improve",
    "improved",
    "insight",
    "insightful",
    "measurable",
    "modern",
    "optimal",
    "practical",
    "precise",
    "proven",
    "reliable",
    "robust",
    "scalable",
    "secure",
    "significant",
    "smart",
    "solid",
    "strong",
    "success",
    "successful",
    "valuable",
    "verified",
    "win",
}

NEGATIVE_WORDS = {
    "avoid",
    "bad",
    "broken",
    "costly",
    "crash",
    "damage",
    "decline",
    "defect",
    "difficult",
    "drop",
    "error",
    "fail",
    "failed",
    "failure",
    "flaw",
    "harm",
    "hurt",
    "inaccurate",
    "ineffective",
    "issue",
    "leak",
    "loss",
    "mistake",
    "mistakes",
    "penalty",
    "poor",
    "problem",
    "risk",
    "slow",
    "spam",
    "stagnant",
    "terrible",
    "vulnerable",
    "weak",
    "worse",
    "worst",
    "wrong",
}

SUBJECTIVE_HYPE_TERMS = (
    "amazing",
    "awesome",
    "best ever",
    "blow your mind",
    "cheap",
    "click here",
    "discount",
    "effortless",
    "exclusive offer",
    "game-changer",
    "guaranteed",
    "hack",
    "incredible",
    "instant",
    "magic",
    "miracle",
    "must-read",
    "no-brainer",
    "revolutionary",
    "secret",
    "shocking",
    "skyrocket",
    "turbocharge",
    "ultimate",
    "unbelievable",
    "urgent",
    "viral",
    "world-class",
)

SPAM_PHRASES = (
    "buy now",
    "cheap",
    "click here",
    "dofollow link",
    "guaranteed #1",
    "guaranteed rank",
    "limited time offer",
    "order today",
    "paid placement",
    "sponsored link",
    "visit our site",
    "best price",
    "casino",
    "crypto giveaway",
    "dm for backlink",
)

CITATION_PATTERNS = re.compile(
    r"(\b\d+(?:\.\d+)?%|\baccording to\b|\bresearch\b|\bstudy\b|\bbenchmark\b|\bsurvey\b|\bdata\b|\breport\b|\bpeer-reviewed\b)",
    re.IGNORECASE,
)

STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "but",
    "in",
    "on",
    "at",
    "to",
    "for",
    "of",
    "with",
    "by",
    "from",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "being",
    "this",
    "that",
    "these",
    "those",
    "it",
    "its",
    "as",
    "we",
    "you",
    "your",
    "they",
    "their",
    "our",
    "can",
    "will",
    "have",
    "has",
    "had",
    "not",
    "if",
    "when",
    "which",
    "what",
    "how",
    "all",
    "more",
    "than",
    "into",
    "about",
    "also",
}


def count_syllables(word: str) -> int:
    """Approximate English syllable count for Flesch Reading Ease."""
    clean = re.sub(r"[^a-z]", "", word.lower())
    if not clean:
        return 1
    if len(clean) <= 3:
        return 1
    clean = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", clean)
    clean = re.sub(r"^y", "", clean)
    groups = re.findall(r"[aeiouy]{1,2}", clean)
    return max(1, len(groups))


def _count_headings(body_text: str) -> tuple[int, int]:
    """Count Markdown (## / ###) or HTML (<h2> / <h3>) headings in body text."""
    md_h2 = len(re.findall(r"(?m)^\s*##\s+\S+", body_text))
    md_h3 = len(re.findall(r"(?m)^\s*###\s+\S+", body_text))
    html_h2 = len(re.findall(r"<h2\b[^>]*>", body_text, re.IGNORECASE))
    html_h3 = len(re.findall(r"<h3\b[^>]*>", body_text, re.IGNORECASE))
    return md_h2 + html_h2, md_h3 + html_h3


def _strip_markup(text: str) -> str:
    """Remove HTML tags and markdown symbols for linguistic counting."""
    no_html = re.sub(r"<[^>]+>", " ", text)
    no_urls = re.sub(r"https?://\S+", " ", no_html)
    no_md = re.sub(r"[#*`_>\[\]()]", " ", no_urls)
    return re.sub(r"\s+", " ", no_md).strip()


def extract_article_features(
    *,
    title: str,
    body_text: str,
    niche: str,
    target_keyword: str = "",
    internal_links: int = 0,
    external_authority_links: int = 0,
    promotional_backlinks: int = 0,
    has_author_bio: bool = False,
    meta_description_present: bool = False,
    explicit_h2_count: int | None = None,
    explicit_h3_count: int | None = None,
) -> dict[str, Any]:
    """Extract numeric, linguistic, SEO, and combined text features for one article."""
    clean_title = title.strip()
    clean_body_plain = _strip_markup(body_text)
    lower_body = clean_body_plain.lower()
    lower_title = clean_title.lower()

    words = re.findall(r"[a-zA-Z0-9']+", lower_body)
    word_count = len(words)
    sentences = [s.strip() for s in re.split(r"[.!?]+", clean_body_plain) if s.strip()]
    num_sentences = max(1, len(sentences))
    avg_sentence_length = word_count / num_sentences

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n|</p>", body_text) if p.strip()]
    paragraph_count = max(1, len(paragraphs))

    parsed_h2, parsed_h3 = _count_headings(body_text)
    h2_count = explicit_h2_count if explicit_h2_count is not None else parsed_h2
    h3_count = explicit_h3_count if explicit_h3_count is not None else parsed_h3
    heading_density = (h2_count + h3_count) / max(1.0, word_count / 300.0)

    total_syllables = sum(count_syllables(w) for w in words) if words else 1
    syllables_per_word = total_syllables / max(1, word_count)
    flesch = 206.835 - 1.015 * avg_sentence_length - 84.6 * syllables_per_word
    flesch_reading_ease = float(max(0.0, min(100.0, flesch)))

    unique_words = set(words)
    lexical_diversity = len(unique_words) / max(1, word_count)
    avg_word_length = (
        sum(len(w) for w in words) / max(1, word_count) if words else 0.0
    )

    pos_hits = sum(1 for w in words if w in POSITIVE_WORDS)
    neg_hits = sum(1 for w in words if w in NEGATIVE_WORDS)
    sentiment_total = pos_hits + neg_hits
    sentiment_polarity = (
        (pos_hits - neg_hits) / sentiment_total if sentiment_total > 0 else 0.0
    )

    hype_hits = sum(lower_body.count(term) for term in SUBJECTIVE_HYPE_TERMS)
    title_hype_hits = sum(lower_title.count(term) for term in SUBJECTIVE_HYPE_TERMS)
    exclamations = body_text.count("!") + clean_title.count("!")
    raw_subjectivity = (
        (hype_hits + 1.5 * title_hype_hits + 0.5 * exclamations)
        / max(1.0, word_count / 120.0)
    )
    sentiment_subjectivity = float(max(0.0, min(1.0, raw_subjectivity * 0.35 + 0.15)))

    spam_phrase_hits = sum(lower_body.count(p) for p in SPAM_PHRASES) + sum(
        lower_title.count(p) for p in SPAM_PHRASES
    )

    kw = target_keyword.strip().lower()
    if kw and word_count > 0:
        kw_tokens = kw.split()
        if len(kw_tokens) == 1:
            kw_count = sum(1 for w in words if w == kw_tokens[0])
        else:
            kw_count = len(re.findall(rf"\b{re.escape(kw)}\b", lower_body))
        keyword_density_pct = min(15.0, (kw_count * max(1, len(kw_tokens)) / word_count) * 100.0)
    elif word_count > 0:
        content_words = [w for w in words if w not in STOPWORDS and len(w) > 3]
        if content_words:
            counts: dict[str, int] = {}
            for w in content_words:
                counts[w] = counts.get(w, 0) + 1
            top_count = max(counts.values())
            keyword_density_pct = min(15.0, (top_count / word_count) * 100.0)
        else:
            keyword_density_pct = 0.0
    else:
        keyword_density_pct = 0.0

    backlink_per_500w = promotional_backlinks / max(1.0, word_count / 500.0)
    authority_to_promo_ratio = (external_authority_links + 0.5) / (promotional_backlinks + 1.0)

    has_data_citations = 1 if CITATION_PATTERNS.search(body_text) else 0
    title_has_number = 1 if re.search(r"\d", clean_title) else 0
    title_has_power_word = (
        1 if any(term in lower_title for term in POWER_TITLE_TERMS) else 0
    )

    return {
        "title_length": len(clean_title),
        "title_word_count": len(clean_title.split()),
        "title_has_number": title_has_number,
        "title_has_power_word": title_has_power_word,
        "meta_description_present": 1 if meta_description_present else 0,
        "word_count": word_count,
        "num_sentences": num_sentences,
        "avg_sentence_length": round(avg_sentence_length, 3),
        "paragraph_count": paragraph_count,
        "h2_count": h2_count,
        "h3_count": h3_count,
        "heading_density": round(heading_density, 3),
        "flesch_reading_ease": round(flesch_reading_ease, 3),
        "lexical_diversity": round(lexical_diversity, 4),
        "avg_word_length": round(avg_word_length, 3),
        "sentiment_polarity": round(sentiment_polarity, 4),
        "sentiment_subjectivity": round(sentiment_subjectivity, 4),
        "internal_links": int(internal_links),
        "external_authority_links": int(external_authority_links),
        "promotional_backlinks": int(promotional_backlinks),
        "backlink_per_500w": round(backlink_per_500w, 3),
        "authority_to_promo_ratio": round(authority_to_promo_ratio, 3),
        "keyword_density_pct": round(keyword_density_pct, 3),
        "has_author_bio": 1 if has_author_bio else 0,
        "has_data_citations": has_data_citations,
        "spam_phrase_hits": spam_phrase_hits,
        "niche": niche,
        "combined_text": f"{clean_title} {clean_body_plain}".strip(),
    }
