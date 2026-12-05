"use client";

import type React from "react";
import { useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Globe,
  Link2,
  Loader2,
  ShieldAlert,
  TrendingUp,
  XCircle,
} from "lucide-react";
import { evaluateWebsite } from "@/lib/api";
import type { WebsiteEvalResponse } from "@/lib/types";

interface WebsiteEvaluatorProps {
  activeWebsite: WebsiteEvalResponse | null;
  onEvaluated: (site: WebsiteEvalResponse) => void;
  onProceedToArticle: (site: WebsiteEvalResponse) => void;
}

export default function WebsiteEvaluator({
  activeWebsite,
  onEvaluated,
  onProceedToArticle,
}: WebsiteEvaluatorProps) {
  const [urlInput, setUrlInput] = useState(activeWebsite?.domain ?? "");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleEvaluate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!urlInput.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const data = await evaluateWebsite(urlInput.trim());
      onEvaluated(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not evaluate website"
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Domain Input Card */}
      <form
        onSubmit={handleEvaluate}
        className="rounded-2xl bg-[#F5F5F7] p-4 sm:p-5"
      >
        <label
          htmlFor="website-domain-input"
          className="mb-2 block text-xs font-semibold uppercase tracking-wide text-zinc-500"
        >
          Analyze Target Publisher Website
        </label>
        <div className="flex flex-col gap-2.5 sm:flex-row">
          <div className="relative flex-1">
            <Globe className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
            <input
              id="website-domain-input"
              type="text"
              required
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
              disabled={loading}
              placeholder="Enter domain or URL (e.g. techcrunch.com or https://example.com)"
              className="w-full rounded-xl border border-zinc-200 bg-white py-2.5 pl-10 pr-4 text-sm text-[#0D0D10] placeholder:text-zinc-400 focus:border-[#0D0D10] focus:outline-none disabled:opacity-60"
            />
          </div>
          <button
            type="submit"
            disabled={loading || !urlInput.trim()}
            className="inline-flex items-center justify-center rounded-xl bg-[#0D0D10] px-5 py-2.5 text-xs font-semibold text-white transition hover:bg-zinc-800 disabled:opacity-50"
          >
            {loading ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Scanning Site...
              </>
            ) : (
              "Fetch Metrics"
            )}
          </button>
        </div>
        <p className="mt-2 text-[11px] text-zinc-500">
          Automatically fetches live HTTPS, TTFB, RDAP domain age, sitemap index,
          and link profile to estimate DA, DR, Backlinks, Traffic &amp; Guest-Post
          Requirements.
        </p>
      </form>

      {/* Loading Skeleton */}
      {loading && (
        <div className="space-y-3" aria-busy="true">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="h-24 animate-pulse rounded-2xl bg-[#F5F5F7]" />
            <div className="h-24 animate-pulse rounded-2xl bg-[#F5F5F7]" />
            <div className="h-24 animate-pulse rounded-2xl bg-[#F5F5F7]" />
            <div className="h-24 animate-pulse rounded-2xl bg-[#F5F5F7]" />
          </div>
          <div className="h-36 animate-pulse rounded-2xl bg-[#F5F5F7]" />
        </div>
      )}

      {/* Error State */}
      {error && !loading && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <div>
            <div className="font-semibold">Website Evaluation Failed</div>
            <p className="mt-0.5 text-rose-800">{error}</p>
          </div>
        </div>
      )}

      {/* Empty State */}
      {!activeWebsite && !loading && !error && (
        <div className="rounded-2xl border border-dashed border-zinc-300 bg-[#FAFAFB] p-8 text-center">
          <Globe className="mx-auto mb-3 h-7 w-7 text-zinc-400" />
          <h3 className="text-sm font-bold text-[#0D0D10]">
            No Website Analyzed Yet
          </h3>
          <p className="mx-auto mt-1.5 max-w-md text-xs text-zinc-500">
            Enter any publisher domain above to auto-detect Domain Authority
            (DA), Domain Rating (DR), Referring Backlinks, Estimated Traffic,
            Spam Risk, and exact Guest-Post Editorial Requirements.
          </p>
        </div>
      )}

      {/* Results View */}
      {activeWebsite && !loading && (
        <div className="space-y-4">
          {/* Site Header & Action Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#F5F5F7] px-4 py-3.5">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="truncate text-sm font-bold text-[#0D0D10]">
                  {activeWebsite.domain}
                </span>
                <span className="rounded-full bg-white px-2.5 py-0.5 text-[11px] font-semibold text-zinc-700">
                  {activeWebsite.detected_niche}
                </span>
              </div>
              <p className="truncate text-[11px] text-zinc-500">
                {activeWebsite.site_title} · {activeWebsite.signal_source}
              </p>
            </div>

            <button
              type="button"
              onClick={() => onProceedToArticle(activeWebsite)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#0D0D10] px-4 py-2 text-xs font-semibold text-white transition hover:bg-zinc-800"
            >
              Evaluate Article for Site
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* 4 Big Monochrome Stat Cards */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-2xl bg-[#F5F5F7] p-4">
              <div className="text-[11px] font-medium text-zinc-500">
                Domain Authority
              </div>
              <div className="mt-1 flex items-baseline gap-1.5">
                <span className="text-3xl font-black text-[#0D0D10]">
                  {activeWebsite.domain_authority}
                </span>
                <span className="text-xs font-semibold text-zinc-400">/100</span>
              </div>
            </div>

            <div className="rounded-2xl bg-[#F5F5F7] p-4">
              <div className="text-[11px] font-medium text-zinc-500">
                Domain Rating
              </div>
              <div className="mt-1 flex items-baseline gap-1.5">
                <span className="text-3xl font-black text-[#0D0D10]">
                  {activeWebsite.domain_rating}
                </span>
                <span className="text-xs font-semibold text-zinc-400">/100</span>
              </div>
            </div>

            <div className="rounded-2xl bg-[#F5F5F7] p-4">
              <div className="text-[11px] font-medium text-zinc-500">
                Est. Backlinks
              </div>
              <div className="mt-1 text-2xl font-black text-[#0D0D10]">
                {activeWebsite.estimated_backlinks_label}
              </div>
              <div className="text-[11px] text-zinc-500">
                Spam Risk: {activeWebsite.spam_score_pct}%
              </div>
            </div>

            <div className="rounded-2xl bg-[#F5F5F7] p-4">
              <div className="text-[11px] font-medium text-zinc-500">
                Monthly Traffic
              </div>
              <div className="mt-1 text-2xl font-black text-[#0D0D10]">
                {activeWebsite.estimated_traffic_label}
              </div>
              <div className="text-[11px] text-zinc-500">
                {activeWebsite.traffic_tier} · {activeWebsite.fit_verdict}
              </div>
            </div>
          </div>

          {/* Derived Target Website Requirements */}
          <div className="rounded-2xl border border-zinc-200 bg-white p-4">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wide text-[#0D0D10]">
                Detected Publisher Requirements for Guest Articles
              </h3>
              <span className="rounded-lg bg-[#F5F5F7] px-2.5 py-1 text-[11px] font-semibold text-zinc-700">
                {activeWebsite.fit_verdict}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2.5 text-xs sm:grid-cols-4">
              <div className="rounded-xl bg-[#F5F5F7] p-2.5">
                <span className="text-[11px] text-zinc-500">Min Length</span>
                <div className="font-bold text-[#0D0D10]">
                  {activeWebsite.publisher_requirements.min_word_count}+ words
                </div>
              </div>
              <div className="rounded-xl bg-[#F5F5F7] p-2.5">
                <span className="text-[11px] text-zinc-500">Promo Links</span>
                <div className="font-bold text-[#0D0D10]">
                  Max {activeWebsite.publisher_requirements.max_promo_backlinks}
                </div>
              </div>
              <div className="rounded-xl bg-[#F5F5F7] p-2.5">
                <span className="text-[11px] text-zinc-500">H2 Headings</span>
                <div className="font-bold text-[#0D0D10]">
                  Min {activeWebsite.publisher_requirements.min_h2_count}
                </div>
              </div>
              <div className="rounded-xl bg-[#F5F5F7] p-2.5">
                <span className="text-[11px] text-zinc-500">Citations</span>
                <div className="font-bold text-[#0D0D10]">
                  Min {activeWebsite.publisher_requirements.min_authority_links}
                </div>
              </div>
            </div>
          </div>

          {/* Reference-Style Clean List Cards for Technical Signals */}
          <div className="space-y-2.5">
            {activeWebsite.website_checks.map((item) => (
              <div
                key={item.check}
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#F5F5F7] px-4 py-3"
              >
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white shadow-sm">
                    {item.check.includes("Age") ? (
                      <Clock className="h-4 w-4 text-[#0D0D10]" />
                    ) : item.check.includes("Link") ? (
                      <Link2 className="h-4 w-4 text-[#0D0D10]" />
                    ) : item.check.includes("Crawl") ? (
                      <TrendingUp className="h-4 w-4 text-[#0D0D10]" />
                    ) : (
                      <ShieldAlert className="h-4 w-4 text-[#0D0D10]" />
                    )}
                  </div>
                  <div>
                    <div className="text-xs font-bold text-[#0D0D10]">
                      {item.check}
                    </div>
                    <div className="text-[11px] text-zinc-500">{item.detail}</div>
                  </div>
                </div>

                <div className="flex items-center gap-2.5">
                  <span className="text-xs font-semibold text-zinc-700">
                    {item.value}
                  </span>
                  {item.status === "pass" ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : item.status === "warning" ? (
                    <AlertCircle className="h-4 w-4 text-amber-500" />
                  ) : (
                    <XCircle className="h-4 w-4 text-rose-600" />
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
