import type { SeoDiagnosticItem } from "./types";

export const NICHES = [
  "Technology & AI",
  "Digital Marketing & SEO",
  "SaaS & Business",
  "Finance & FinTech",
  "Health & Lifestyle",
] as const;

const POWER_TITLE_TERMS = [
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
];

const POSITIVE_WORDS = new Set([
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
]);

const NEGATIVE_WORDS = new Set([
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
]);

const SUBJECTIVE_HYPE_TERMS = [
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
];

const SPAM_PHRASES = [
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
];

const STOPWORDS = new Set([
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
]);

function countSyllables(word: string): number {
  let clean = word.toLowerCase().replace(/[^a-z]/g, "");
  if (!clean) return 1;
  if (clean.length <= 3) return 1;
  clean = clean.replace(/(?:[^laeiouy]es|ed|[^laeiouy]e)$/, "");
  clean = clean.replace(/^y/, "");
  const groups = clean.match(/[aeiouy]{1,2}/g);
  return Math.max(1, groups ? groups.length : 1);
}

function stripMarkup(text: string): string {
  return text
    .replace(/<[^>]+>/g, " ")
    .replace(/https?:\/\/\S+/g, " ")
    .replace(/[#*`_>\[\]()]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export interface ExtractedFeatures {
  title_length: number;
  title_word_count: number;
  title_has_number: number;
  title_has_power_word: number;
  meta_description_present: number;
  word_count: number;
  num_sentences: number;
  avg_sentence_length: number;
  paragraph_count: number;
  h2_count: number;
  h3_count: number;
  heading_density: number;
  flesch_reading_ease: number;
  lexical_diversity: number;
  avg_word_length: number;
  sentiment_polarity: number;
  sentiment_subjectivity: number;
  internal_links: number;
  external_authority_links: number;
  promotional_backlinks: number;
  backlink_per_500w: number;
  authority_to_promo_ratio: number;
  keyword_density_pct: number;
  has_author_bio: number;
  has_data_citations: number;
  spam_phrase_hits: number;
  niche: string;
  combined_text: string;
}

export function extractArticleFeatures(params: {
  title: string;
  body_text: string;
  niche: string;
  target_keyword?: string;
  internal_links?: number;
  external_authority_links?: number;
  promotional_backlinks?: number;
  has_author_bio?: boolean;
  meta_description_present?: boolean;
}): ExtractedFeatures {
  const cleanTitle = params.title.trim();
  const body = params.body_text;
  const plainBody = stripMarkup(body);
  const lowerBody = plainBody.toLowerCase();
  const lowerTitle = cleanTitle.toLowerCase();

  const words = lowerBody.match(/[a-zA-Z0-9']+/g) ?? [];
  const wordCount = words.length;
  const sentences = plainBody
    .split(/[.!?]+/)
    .map((s) => s.trim())
    .filter(Boolean);
  const numSentences = Math.max(1, sentences.length);
  const avgSentenceLength = wordCount / numSentences;

  const paragraphs = body
    .split(/\n\s*\n|<\/p>/i)
    .map((p) => p.trim())
    .filter(Boolean);
  const paragraphCount = Math.max(1, paragraphs.length);

  const mdH2 = (body.match(/^\s*##\s+\S+/gm) ?? []).length;
  const mdH3 = (body.match(/^\s*###\s+\S+/gm) ?? []).length;
  const htmlH2 = (body.match(/<h2\b[^>]*>/gi) ?? []).length;
  const htmlH3 = (body.match(/<h3\b[^>]*>/gi) ?? []).length;
  const h2Count = mdH2 + htmlH2;
  const h3Count = mdH3 + htmlH3;
  const headingDensity = (h2Count + h3Count) / Math.max(1.0, wordCount / 300.0);

  const totalSyllables = words.reduce((sum, w) => sum + countSyllables(w), 0) || 1;
  const syllablesPerWord = totalSyllables / Math.max(1, wordCount);
  const fleschRaw =
    206.835 - 1.015 * avgSentenceLength - 84.6 * syllablesPerWord;
  const fleschReadingEase = Math.max(0, Math.min(100, fleschRaw));

  const uniqueWords = new Set(words);
  const lexicalDiversity = uniqueWords.size / Math.max(1, wordCount);
  const avgWordLength =
    wordCount > 0
      ? words.reduce((acc, w) => acc + w.length, 0) / wordCount
      : 0;

  let posHits = 0;
  let negHits = 0;
  for (const w of words) {
    if (POSITIVE_WORDS.has(w)) posHits += 1;
    if (NEGATIVE_WORDS.has(w)) negHits += 1;
  }
  const sentimentTotal = posHits + negHits;
  const sentimentPolarity =
    sentimentTotal > 0 ? (posHits - negHits) / sentimentTotal : 0.0;

  let hypeHits = 0;
  for (const term of SUBJECTIVE_HYPE_TERMS) {
    if (lowerBody.includes(term)) hypeHits += 1;
  }
  let titleHypeHits = 0;
  for (const term of SUBJECTIVE_HYPE_TERMS) {
    if (lowerTitle.includes(term)) titleHypeHits += 1;
  }
  const exclamations =
    (body.match(/!/g) ?? []).length + (cleanTitle.match(/!/g) ?? []).length;
  const rawSubj =
    (hypeHits + 1.5 * titleHypeHits + 0.5 * exclamations) /
    Math.max(1.0, wordCount / 120.0);
  const sentimentSubjectivity = Math.max(0.0, Math.min(1.0, rawSubj * 0.35 + 0.15));

  let spamPhraseHits = 0;
  for (const p of SPAM_PHRASES) {
    if (lowerBody.includes(p)) spamPhraseHits += 1;
    if (lowerTitle.includes(p)) spamPhraseHits += 1;
  }

  const kw = (params.target_keyword ?? "").trim().toLowerCase();
  let keywordDensityPct = 0.0;
  if (kw && wordCount > 0) {
    const kwTokens = kw.split(/\s+/);
    let kwCount = 0;
    if (kwTokens.length === 1) {
      kwCount = words.filter((w) => w === kwTokens[0]).length;
    } else {
      const escaped = kw.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      kwCount = (lowerBody.match(new RegExp(`\\b${escaped}\\b`, "g")) ?? []).length;
    }
    keywordDensityPct = Math.min(
      15.0,
      ((kwCount * Math.max(1, kwTokens.length)) / wordCount) * 100.0
    );
  } else if (wordCount > 0) {
    const counts = new Map<string, number>();
    for (const w of words) {
      if (!STOPWORDS.has(w) && w.length > 3) {
        counts.set(w, (counts.get(w) ?? 0) + 1);
      }
    }
    const maxCount = counts.size > 0 ? Math.max(...Array.from(counts.values())) : 0;
    keywordDensityPct = Math.min(15.0, (maxCount / wordCount) * 100.0);
  }

  const internalLinks = Number(params.internal_links ?? 0);
  const externalAuth = Number(params.external_authority_links ?? 0);
  const promoLinks = Number(params.promotional_backlinks ?? 0);
  const backlinkPer500w = promoLinks / Math.max(1.0, wordCount / 500.0);
  const authorityToPromoRatio = (externalAuth + 0.5) / (promoLinks + 1.0);

  const hasDataCitations =
    /(\b\d+(?:\.\d+)?%|\baccording to\b|\bresearch\b|\bstudy\b|\bbenchmark\b|\bsurvey\b|\bdata\b|\breport\b|\bpeer-reviewed\b)/i.test(
      body
    )
      ? 1
      : 0;

  return {
    title_length: cleanTitle.length,
    title_word_count: cleanTitle.split(/\s+/).filter(Boolean).length,
    title_has_number: /\d/.test(cleanTitle) ? 1 : 0,
    title_has_power_word: POWER_TITLE_TERMS.some((t) => lowerTitle.includes(t))
      ? 1
      : 0,
    meta_description_present: params.meta_description_present ? 1 : 0,
    word_count: wordCount,
    num_sentences: numSentences,
    avg_sentence_length: Number(avgSentenceLength.toFixed(3)),
    paragraph_count: paragraphCount,
    h2_count: h2Count,
    h3_count: h3Count,
    heading_density: Number(headingDensity.toFixed(3)),
    flesch_reading_ease: Number(fleschReadingEase.toFixed(3)),
    lexical_diversity: Number(lexicalDiversity.toFixed(4)),
    avg_word_length: Number(avgWordLength.toFixed(3)),
    sentiment_polarity: Number(sentimentPolarity.toFixed(4)),
    sentiment_subjectivity: Number(sentimentSubjectivity.toFixed(4)),
    internal_links: internalLinks,
    external_authority_links: externalAuth,
    promotional_backlinks: promoLinks,
    backlink_per_500w: Number(backlinkPer500w.toFixed(3)),
    authority_to_promo_ratio: Number(authorityToPromoRatio.toFixed(3)),
    keyword_density_pct: Number(keywordDensityPct.toFixed(3)),
    has_author_bio: params.has_author_bio ? 1 : 0,
    has_data_citations: hasDataCitations,
    spam_phrase_hits: spamPhraseHits,
    niche: params.niche,
    combined_text: `${cleanTitle} ${plainBody}`.trim(),
  };
}

export function buildSeoDiagnostics(f: ExtractedFeatures): SeoDiagnosticItem[] {
  const diagnostics: SeoDiagnosticItem[] = [];

  if (f.word_count >= 800) {
    diagnostics.push({
      metric: "Article Depth",
      value: `${f.word_count} words`,
      status: "pass",
      recommendation: "Strong long-form depth suitable for organic ranking.",
    });
  } else if (f.word_count >= 500) {
    diagnostics.push({
      metric: "Article Depth",
      value: `${f.word_count} words`,
      status: "warning",
      recommendation:
        "Borderline length; expanding to 800+ words improves acceptance odds.",
    });
  } else {
    diagnostics.push({
      metric: "Article Depth",
      value: `${f.word_count} words`,
      status: "fail",
      recommendation:
        "Thin draft (< 500 words). Add substantive analysis and concrete examples.",
    });
  }

  if (f.h2_count >= 3) {
    diagnostics.push({
      metric: "Heading Structure",
      value: `${f.h2_count} H2 / ${f.h3_count} H3`,
      status: "pass",
      recommendation: "Well-structured scannable hierarchy.",
    });
  } else if (f.h2_count >= 1) {
    diagnostics.push({
      metric: "Heading Structure",
      value: `${f.h2_count} H2 / ${f.h3_count} H3`,
      status: "warning",
      recommendation:
        "Add at least 3 descriptive ## H2 sections for better readability.",
    });
  } else {
    diagnostics.push({
      metric: "Heading Structure",
      value: "0 H2 headings",
      status: "fail",
      recommendation:
        "Missing ## / <h2> section headings; break up body text.",
    });
  }

  if (f.title_length >= 42 && f.title_length <= 72) {
    diagnostics.push({
      metric: "Headline SEO Length",
      value: `${f.title_length} chars`,
      status: "pass",
      recommendation: "Optimal SERP title length (42-72 characters).",
    });
  } else {
    diagnostics.push({
      metric: "Headline SEO Length",
      value: `${f.title_length} chars`,
      status: "warning",
      recommendation: "Aim for 45-68 characters to avoid SERP truncation.",
    });
  }

  if (f.flesch_reading_ease >= 40 && f.flesch_reading_ease <= 78) {
    diagnostics.push({
      metric: "Readability (Flesch)",
      value: `${f.flesch_reading_ease.toFixed(1)}`,
      status: "pass",
      recommendation: "Clear, accessible editorial readability.",
    });
  } else {
    diagnostics.push({
      metric: "Readability (Flesch)",
      value: `${f.flesch_reading_ease.toFixed(1)}`,
      status: "warning",
      recommendation:
        "Adjust sentence length so Flesch score sits between 40 and 75.",
    });
  }

  if (f.promotional_backlinks <= 2 && f.backlink_per_500w <= 1.5) {
    diagnostics.push({
      metric: "Backlink Hygiene",
      value: `${f.promotional_backlinks} promo (${f.backlink_per_500w.toFixed(2)}/500w)`,
      status: "pass",
      recommendation: "Link profile looks natural and non-promotional.",
    });
  } else if (f.promotional_backlinks <= 3 && f.backlink_per_500w <= 2.2) {
    diagnostics.push({
      metric: "Backlink Hygiene",
      value: `${f.promotional_backlinks} promo (${f.backlink_per_500w.toFixed(2)}/500w)`,
      status: "warning",
      recommendation:
        "Trim promotional backlinks or balance with external authority citations.",
    });
  } else {
    diagnostics.push({
      metric: "Backlink Hygiene",
      value: `${f.promotional_backlinks} promo (${f.backlink_per_500w.toFixed(2)}/500w)`,
      status: "fail",
      recommendation:
        "Excessive commercial backlinks; most publishers cap at 1-2.",
    });
  }

  if (f.keyword_density_pct >= 0.4 && f.keyword_density_pct <= 2.8) {
    diagnostics.push({
      metric: "Keyword Density",
      value: `${f.keyword_density_pct.toFixed(2)}%`,
      status: "pass",
      recommendation: "Natural target keyword frequency.",
    });
  } else if (f.keyword_density_pct <= 3.8) {
    diagnostics.push({
      metric: "Keyword Density",
      value: `${f.keyword_density_pct.toFixed(2)}%`,
      status: "warning",
      recommendation:
        "Slightly elevated keyword repetition; use semantic variations.",
    });
  } else {
    diagnostics.push({
      metric: "Keyword Density",
      value: `${f.keyword_density_pct.toFixed(2)}%`,
      status: "fail",
      recommendation: "Keyword stuffing risk (>3.8%). Rewrite naturally.",
    });
  }

  if (f.spam_phrase_hits === 0 && f.sentiment_subjectivity <= 0.55) {
    diagnostics.push({
      metric: "Editorial Tone & Spam",
      value: `Subj ${f.sentiment_subjectivity.toFixed(2)} | 0 flags`,
      status: "pass",
      recommendation: "Objective, evidence-led editorial voice.",
    });
  } else if (f.spam_phrase_hits === 0) {
    diagnostics.push({
      metric: "Editorial Tone & Spam",
      value: `Subj ${f.sentiment_subjectivity.toFixed(2)} | 0 flags`,
      status: "warning",
      recommendation:
        "Tone sounds promotional; replace superlatives with data/citations.",
    });
  } else {
    diagnostics.push({
      metric: "Editorial Tone & Spam",
      value: `Subj ${f.sentiment_subjectivity.toFixed(2)} | ${f.spam_phrase_hits} spam flags`,
      status: "fail",
      recommendation:
        "Contains promotional/spam trigger phrases (e.g. 'click here', 'guaranteed').",
    });
  }

  return diagnostics;
}
