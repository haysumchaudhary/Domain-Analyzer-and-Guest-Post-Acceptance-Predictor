"use client";

import type React from "react";
import { useState } from "react";
import { Globe, Loader2, SlidersHorizontal } from "lucide-react";
import { scrapePreviewUrl } from "@/lib/api";
import type {
  PredictRequest,
  TargetWebsiteRequirements,
  WebsiteEvalResponse,
} from "@/lib/types";

interface PitchFormProps {
  formData: PredictRequest;
  niches: string[];
  loading: boolean;
  activeWebsite: WebsiteEvalResponse | null;
  requirements: TargetWebsiteRequirements;
  onRequirementsChange: (next: TargetWebsiteRequirements) => void;
  onChange: (next: PredictRequest) => void;
  onSubmit: (data: PredictRequest) => void;
}

export default function PitchForm({
  formData,
  niches,
  loading,
  activeWebsite,
  requirements,
  onRequirementsChange,
  onChange,
  onSubmit,
}: PitchFormProps) {
  const [importUrl, setImportUrl] = useState("");
  const [scraping, setScraping] = useState(false);
  const [scrapeError, setScrapeError] = useState<string | null>(null);
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [showRulesEditor, setShowRulesEditor] = useState(false);

  const handleFieldChange = (
    e: React.ChangeEvent<
      HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement
    >
  ) => {
    const { name, value, type } = e.target;
    setFieldError(null);
    if (type === "checkbox") {
      const checked = (e.target as HTMLInputElement).checked;
      onChange({ ...formData, [name]: checked });
    } else if (type === "number") {
      onChange({ ...formData, [name]: Math.max(0, Number(value) || 0) });
    } else {
      onChange({ ...formData, [name]: value });
    }
  };

  const handleImportUrl = async () => {
    if (!importUrl.trim()) return;
    setScraping(true);
    setScrapeError(null);
    try {
      const scraped = await scrapePreviewUrl(importUrl.trim());
      onChange({
        ...formData,
        title: scraped.title,
        body_text: scraped.body_text,
        internal_links: scraped.internal_links,
        external_authority_links: scraped.external_authority_links,
        has_author_bio: scraped.has_author_bio,
        meta_description_present: scraped.meta_description_present,
      });
    } catch (err) {
      setScrapeError(
        err instanceof Error ? err.message : "Could not import article URL"
      );
    } finally {
      setScraping(false);
    }
  };

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (formData.title.trim().length < 5) {
      setFieldError("Headline must be at least 5 characters.");
      return;
    }
    const wc = formData.body_text.trim().split(/\s+/).filter(Boolean).length;
    if (formData.body_text.trim().length < 50 || wc < 15) {
      setFieldError(
        "Article draft must contain at least 50 characters and 15 words."
      );
      return;
    }
    setFieldError(null);
    onSubmit({
      ...formData,
      target_website_domain: activeWebsite?.domain ?? null,
      target_requirements: requirements,
    });
  };

  const liveWordCount = formData.body_text
    .trim()
    .split(/\s+/)
    .filter(Boolean).length;

  return (
    <div className="space-y-4">
      {/* Target Website Requirements Header */}
      <div className="rounded-2xl bg-[#F5F5F7] p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wide text-zinc-500">
              Checking Article Against Requirements
            </div>
            <div className="mt-0.5 text-xs font-bold text-[#0D0D10]">
              {activeWebsite
                ? `${activeWebsite.domain} (DA ${activeWebsite.domain_authority} · DR ${activeWebsite.domain_rating} · ${activeWebsite.authority_tier})`
                : "Standard Editorial Guidelines (Evaluate a website first to auto-tune)"}
            </div>
          </div>
          <button
            type="button"
            onClick={() => setShowRulesEditor((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3 py-1.5 text-xs font-semibold text-[#0D0D10] shadow-sm transition hover:bg-zinc-100"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            {showRulesEditor ? "Hide Rules" : "Edit Rules"}
          </button>
        </div>

        <div className="mt-2.5 flex flex-wrap gap-2 text-[11px] text-zinc-600">
          <span className="rounded-lg bg-white px-2.5 py-1 font-medium">
            Min {requirements.min_word_count} words
          </span>
          <span className="rounded-lg bg-white px-2.5 py-1 font-medium">
            Max {requirements.max_promo_backlinks} promo links
          </span>
          <span className="rounded-lg bg-white px-2.5 py-1 font-medium">
            Min {requirements.min_h2_count} H2s
          </span>
          <span className="rounded-lg bg-white px-2.5 py-1 font-medium">
            Min {requirements.min_authority_links} citations
          </span>
        </div>

        {showRulesEditor && (
          <div className="mt-3 grid grid-cols-2 gap-3 border-t border-zinc-200 pt-3 sm:grid-cols-4">
            <div>
              <label
                htmlFor="req_min_words"
                className="mb-1 block text-[11px] font-medium text-zinc-600"
              >
                Min Words
              </label>
              <input
                id="req_min_words"
                type="number"
                min={200}
                max={5000}
                value={requirements.min_word_count}
                onChange={(e) =>
                  onRequirementsChange({
                    ...requirements,
                    min_word_count: Math.max(200, Number(e.target.value) || 600),
                  })
                }
                className="w-full rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-semibold"
              />
            </div>
            <div>
              <label
                htmlFor="req_max_promo"
                className="mb-1 block text-[11px] font-medium text-zinc-600"
              >
                Max Promo Links
              </label>
              <input
                id="req_max_promo"
                type="number"
                min={0}
                max={10}
                value={requirements.max_promo_backlinks}
                onChange={(e) =>
                  onRequirementsChange({
                    ...requirements,
                    max_promo_backlinks: Math.max(0, Number(e.target.value) || 0),
                  })
                }
                className="w-full rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-semibold"
              />
            </div>
            <div>
              <label
                htmlFor="req_min_h2"
                className="mb-1 block text-[11px] font-medium text-zinc-600"
              >
                Min H2s
              </label>
              <input
                id="req_min_h2"
                type="number"
                min={0}
                max={20}
                value={requirements.min_h2_count}
                onChange={(e) =>
                  onRequirementsChange({
                    ...requirements,
                    min_h2_count: Math.max(0, Number(e.target.value) || 0),
                  })
                }
                className="w-full rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-semibold"
              />
            </div>
            <div>
              <label
                htmlFor="req_min_auth"
                className="mb-1 block text-[11px] font-medium text-zinc-600"
              >
                Min Citations
              </label>
              <input
                id="req_min_auth"
                type="number"
                min={0}
                max={20}
                value={requirements.min_authority_links}
                onChange={(e) =>
                  onRequirementsChange({
                    ...requirements,
                    min_authority_links: Math.max(0, Number(e.target.value) || 0),
                  })
                }
                className="w-full rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-semibold"
              />
            </div>
          </div>
        )}
      </div>

      {/* Live Article URL Fetcher */}
      <div className="rounded-2xl bg-[#F5F5F7] p-4">
        <label
          htmlFor="scrape-url"
          className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-zinc-700"
        >
          <Globe className="h-3.5 w-3.5 text-[#0D0D10]" />
          Optional: Auto-Fetch Article from Live URL
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            id="scrape-url"
            type="url"
            value={importUrl}
            onChange={(e) => setImportUrl(e.target.value)}
            disabled={loading || scraping}
            placeholder="https://example.com/blog/draft-article"
            className="flex-1 rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-sm text-[#0D0D10] placeholder:text-zinc-400 focus:border-[#0D0D10] focus:outline-none disabled:opacity-50"
          />
          <button
            type="button"
            disabled={loading || scraping || !importUrl.trim()}
            onClick={handleImportUrl}
            className="inline-flex items-center justify-center rounded-xl bg-white px-4 py-2 text-xs font-semibold text-[#0D0D10] shadow-sm transition hover:bg-zinc-100 disabled:opacity-50"
          >
            {scraping ? (
              <>
                <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                Fetching...
              </>
            ) : (
              "Fetch Article"
            )}
          </button>
        </div>
        {scrapeError && (
          <p className="mt-1.5 text-xs text-rose-600" role="alert">
            {scrapeError}
          </p>
        )}
      </div>

      {/* Article Input Form */}
      <form onSubmit={handleFormSubmit} className="space-y-4">
        <div>
          <div className="mb-1 flex items-center justify-between">
            <label
              htmlFor="title"
              className="text-xs font-semibold text-zinc-800"
            >
              Article Headline / Pitch Title
            </label>
            <span className="text-[11px] text-zinc-500">
              {formData.title.length} chars (target 45–68)
            </span>
          </div>
          <input
            id="title"
            name="title"
            type="text"
            required
            value={formData.title}
            onChange={handleFieldChange}
            disabled={loading}
            placeholder="Enter the guest-post headline or article title..."
            className="w-full rounded-xl border border-zinc-200 bg-[#F9F9FB] px-3.5 py-2.5 text-sm text-[#0D0D10] focus:border-[#0D0D10] focus:bg-white focus:outline-none disabled:opacity-50"
          />
        </div>

        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
          <div>
            <label
              htmlFor="niche"
              className="mb-1 block text-xs font-semibold text-zinc-800"
            >
              Publisher Niche
            </label>
            <select
              id="niche"
              name="niche"
              value={formData.niche}
              onChange={handleFieldChange}
              disabled={loading}
              className="w-full rounded-xl border border-zinc-200 bg-[#F9F9FB] px-3.5 py-2.5 text-sm text-[#0D0D10] focus:border-[#0D0D10] focus:bg-white focus:outline-none disabled:opacity-50"
            >
              {niches.map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="target_keyword"
              className="mb-1 block text-xs font-semibold text-zinc-800"
            >
              Target SEO Keyword (optional)
            </label>
            <input
              id="target_keyword"
              name="target_keyword"
              type="text"
              value={formData.target_keyword}
              onChange={handleFieldChange}
              disabled={loading}
              placeholder="e.g. technical seo audit"
              className="w-full rounded-xl border border-zinc-200 bg-[#F9F9FB] px-3.5 py-2.5 text-sm text-[#0D0D10] focus:border-[#0D0D10] focus:bg-white focus:outline-none disabled:opacity-50"
            />
          </div>
        </div>

        <div>
          <div className="mb-1 flex items-center justify-between">
            <label
              htmlFor="body_text"
              className="text-xs font-semibold text-zinc-800"
            >
              Article Draft Body (Markdown ## headings or HTML)
            </label>
            <span className="text-[11px] font-medium text-zinc-500">
              {liveWordCount} words
            </span>
          </div>
          <textarea
            id="body_text"
            name="body_text"
            rows={7}
            required
            value={formData.body_text}
            onChange={handleFieldChange}
            disabled={loading}
            placeholder="Paste your guest-post article draft here to verify if it is ready and meets target website rules..."
            className="w-full rounded-xl border border-zinc-200 bg-[#F9F9FB] px-3.5 py-2.5 text-sm leading-relaxed text-[#0D0D10] focus:border-[#0D0D10] focus:bg-white focus:outline-none disabled:opacity-50"
          />
        </div>

        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
          <div>
            <label
              htmlFor="promotional_backlinks"
              className="mb-1 block text-[11px] font-semibold text-zinc-700"
            >
              Promotional Backlinks
            </label>
            <input
              id="promotional_backlinks"
              name="promotional_backlinks"
              type="number"
              min={0}
              max={30}
              value={formData.promotional_backlinks}
              onChange={handleFieldChange}
              disabled={loading}
              className="w-full rounded-xl border border-zinc-200 bg-[#F9F9FB] px-3 py-2 text-sm text-[#0D0D10] focus:border-[#0D0D10] focus:bg-white focus:outline-none disabled:opacity-50"
            />
          </div>

          <div>
            <label
              htmlFor="external_authority_links"
              className="mb-1 block text-[11px] font-semibold text-zinc-700"
            >
              Authority Citations
            </label>
            <input
              id="external_authority_links"
              name="external_authority_links"
              type="number"
              min={0}
              max={50}
              value={formData.external_authority_links}
              onChange={handleFieldChange}
              disabled={loading}
              className="w-full rounded-xl border border-zinc-200 bg-[#F9F9FB] px-3 py-2 text-sm text-[#0D0D10] focus:border-[#0D0D10] focus:bg-white focus:outline-none disabled:opacity-50"
            />
          </div>

          <div>
            <label
              htmlFor="internal_links"
              className="mb-1 block text-[11px] font-semibold text-zinc-700"
            >
              Internal Site Links
            </label>
            <input
              id="internal_links"
              name="internal_links"
              type="number"
              min={0}
              max={50}
              value={formData.internal_links}
              onChange={handleFieldChange}
              disabled={loading}
              className="w-full rounded-xl border border-zinc-200 bg-[#F9F9FB] px-3 py-2 text-sm text-[#0D0D10] focus:border-[#0D0D10] focus:bg-white focus:outline-none disabled:opacity-50"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-6 pt-1">
          <label
            htmlFor="has_author_bio"
            className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-zinc-700"
          >
            <input
              id="has_author_bio"
              name="has_author_bio"
              type="checkbox"
              checked={formData.has_author_bio}
              onChange={handleFieldChange}
              disabled={loading}
              className="h-4 w-4 rounded border-zinc-300 text-[#0D0D10] focus:ring-[#0D0D10]"
            />
            Includes Author Bio &amp; Credentials
          </label>

          <label
            htmlFor="meta_description_present"
            className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-zinc-700"
          >
            <input
              id="meta_description_present"
              name="meta_description_present"
              type="checkbox"
              checked={formData.meta_description_present}
              onChange={handleFieldChange}
              disabled={loading}
              className="h-4 w-4 rounded border-zinc-300 text-[#0D0D10] focus:ring-[#0D0D10]"
            />
            Meta Description Provided
          </label>
        </div>

        {fieldError && (
          <div
            role="alert"
            className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-medium text-rose-700"
          >
            {fieldError}
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="inline-flex w-full items-center justify-center rounded-xl bg-[#0D0D10] px-5 py-3 text-xs font-semibold text-white shadow-sm transition hover:bg-zinc-800 focus:outline-none focus:ring-2 focus:ring-[#0D0D10] focus:ring-offset-2 disabled:opacity-60"
        >
          {loading ? (
            <>
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              Checking Quality &amp; Website Requirements...
            </>
          ) : (
            "Evaluate Article & Check Requirements"
          )}
        </button>
      </form>
    </div>
  );
}
