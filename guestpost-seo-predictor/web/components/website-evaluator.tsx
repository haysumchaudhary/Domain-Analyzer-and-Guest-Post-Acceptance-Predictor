"use client";

import type React from "react";
import { useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Database,
  FileText,
  Globe,
  Link2,
  Loader2,
  ShieldAlert,
  SlidersHorizontal,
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

function formatCompact(num: number): string {
  if (num >= 1_000_000) return `${(num / 1_000_000).toFixed(1)}M`;
  if (num >= 1_000) return `${(num / 1_000).toFixed(1)}K`;
  return String(num);
}

export default function WebsiteEvaluator({
  activeWebsite,
  onEvaluated,
  onProceedToArticle,
}: WebsiteEvaluatorProps) {
  const [urlInput, setUrlInput] = useState(activeWebsite?.domain ?? "");
  const [showOverride, setShowOverride] = useState(false);
  const [manualDr, setManualDr] = useState("");
  const [manualAs, setManualAs] = useState("");
  const [manualTraffic, setManualTraffic] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleEvaluate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!urlInput.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const data = await evaluateWebsite({
        url: urlInput.trim(),
        manual_ahrefs_dr: manualDr.trim() ? Number(manualDr) : null,
        manual_semrush_as: manualAs.trim() ? Number(manualAs) : null,
        manual_organic_traffic: manualTraffic.trim()
          ? Number(manualTraffic)
          : null,
      });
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
        className="space-y-3 rounded-2xl bg-[#F5F5F7] p-4 sm:p-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <label
            htmlFor="website-domain-input"
            className="text-xs font-semibold uppercase tracking-wide text-zinc-500"
          >
            Analyze Target Publisher Website (Zero-Key Telemetry)
          </label>
          <button
            type="button"
            onClick={() => setShowOverride((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-white px-2.5 py-1 text-[11px] font-semibold text-[#0D0D10] shadow-sm transition hover:bg-zinc-100"
          >
            <SlidersHorizontal className="h-3 w-3" />
            {showOverride
              ? "Hide Override Inputs"
              : "Have verified Ahrefs/Semrush export? Override here (Optional)"}
          </button>
        </div>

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
              placeholder="Enter domain or URL (e.g. techradar.com or factamedia.com)"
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
                Querying Telemetry...
              </>
            ) : (
              "Evaluate Domain"
            )}
          </button>
        </div>

        {showOverride && (
          <div className="grid grid-cols-1 gap-3 border-t border-zinc-200 pt-3 sm:grid-cols-3">
            <div>
              <label
                htmlFor="manual_ahrefs_dr"
                className="mb-1 block text-[11px] font-medium text-zinc-600"
              >
                Verified Ahrefs DR (0–100)
              </label>
              <input
                id="manual_ahrefs_dr"
                type="number"
                min={0}
                max={100}
                value={manualDr}
                onChange={(e) => setManualDr(e.target.value)}
                placeholder="Optional"
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold"
              />
            </div>
            <div>
              <label
                htmlFor="manual_semrush_as"
                className="mb-1 block text-[11px] font-medium text-zinc-600"
              >
                Verified Semrush AS (0–100)
              </label>
              <input
                id="manual_semrush_as"
                type="number"
                min={0}
                max={100}
                value={manualAs}
                onChange={(e) => setManualAs(e.target.value)}
                placeholder="Optional"
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold"
              />
            </div>
            <div>
              <label
                htmlFor="manual_organic_traffic"
                className="mb-1 block text-[11px] font-medium text-zinc-600"
              >
                Verified Monthly Organic Traffic
              </label>
              <input
                id="manual_organic_traffic"
                type="number"
                min={0}
                value={manualTraffic}
                onChange={(e) => setManualTraffic(e.target.value)}
                placeholder="Optional (e.g. 42500)"
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold"
              />
            </div>
          </div>
        )}

        <p className="text-[11px] text-zinc-500">
          100% automatic with zero API keys: queries Tranco global rank,
          Cloudflare DoH DNS (A/NS/MX/SPF/DMARC), Public RDAP, Wayback CDX,
          Common Crawl CDX, and XML Sitemaps using a Zipf-calibrated traffic &amp;
          authority model.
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
            Enter any publisher domain above to pull live Common Crawl captures,
            Wayback archive age, RDAP registration, XML Sitemap page count,
            Tranco popularity, and a calibrated 0–100 Publisher Authority Score.
          </p>
        </div>
      )}

      {/* Results View */}
      {activeWebsite && !loading && (
        <div className="space-y-4">
          {/* Site Header & Action Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#F5F5F7] px-4 py-3.5">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="truncate text-sm font-bold text-[#0D0D10]">
                  {activeWebsite.domain}
                </span>
                <span className="rounded-full bg-white px-2.5 py-0.5 text-[11px] font-semibold text-zinc-700">
                  {activeWebsite.detected_niche}
                </span>
                <span className="rounded-full bg-[#0D0D10] px-2.5 py-0.5 text-[10px] font-semibold text-white">
                  {activeWebsite.authority_tier}
                </span>
              </div>
              <p className="mt-0.5 truncate text-[11px] text-zinc-500">
                {activeWebsite.site_title} · {activeWebsite.domain_authority_source}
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

          {/* Top 3 Core Zero-Key Metrics: Domain Authority, Domain Rating, Est. Monthly Traffic */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-2xl bg-[#F5F5F7] p-4">
              <div className="text-[11px] font-medium text-zinc-500">
                Domain Authority (DA)
              </div>
              <div className="mt-1 flex items-baseline gap-1">
                <span className="text-3xl font-black text-[#0D0D10]">
                  {activeWebsite.domain_authority}
                </span>
                <span className="text-xs font-semibold text-zinc-400">/100</span>
              </div>
              <span className="mt-2 inline-block rounded-md bg-white px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
                {activeWebsite.domain_authority_source}
              </span>
            </div>

            <div className="rounded-2xl bg-[#F5F5F7] p-4">
              <div className="text-[11px] font-medium text-zinc-500">
                Domain Rating (DR)
              </div>
              <div className="mt-1 flex items-baseline gap-1">
                <span className="text-3xl font-black text-[#0D0D10]">
                  {activeWebsite.domain_rating}
                </span>
                <span className="text-xs font-semibold text-zinc-400">/100</span>
              </div>
              <span className="mt-2 inline-block rounded-md bg-white px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
                {activeWebsite.domain_rating_source}
              </span>
            </div>

            <div className="rounded-2xl bg-[#F5F5F7] p-4">
              <div className="text-[11px] font-medium text-zinc-500">
                Est. Monthly Traffic
              </div>
              <div className="mt-1 flex items-baseline gap-1">
                <span className="text-2xl font-black text-[#0D0D10]">
                  ~{formatCompact(activeWebsite.monthly_traffic)}
                </span>
                <span className="text-xs font-semibold text-zinc-400">/mo</span>
              </div>
              <div className="mt-0.5 text-[10px] text-zinc-500">
                Range: {formatCompact(activeWebsite.traffic_low)} –{" "}
                {formatCompact(activeWebsite.traffic_high)}/mo
              </div>
              <span className="mt-1.5 inline-block rounded-md bg-white px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
                {activeWebsite.monthly_traffic_source}
              </span>
            </div>
          </div>

          {/* 4 Open Telemetry Evidence Cards */}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <div className="rounded-2xl bg-[#F5F5F7] p-4">
              <div className="text-[11px] font-medium text-zinc-500">
                Indexed Pages (Sitemap)
              </div>
              <div className="mt-1 text-2xl font-black text-[#0D0D10]">
                {activeWebsite.has_sitemap
                  ? `${formatCompact(activeWebsite.indexed_pages_sitemap)}${
                      activeWebsite.sitemap_is_partial ? "+" : ""
                    }`
                  : "None"}
              </div>
              <span className="mt-2 inline-block rounded-md bg-white px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
                Source: Sitemap XML
              </span>
            </div>

            <div className="rounded-2xl bg-[#F5F5F7] p-4">
              <div className="text-[11px] font-medium text-zinc-500">
                Common Crawl Presence
              </div>
              <div className="mt-1 text-2xl font-black text-[#0D0D10]">
                {activeWebsite.common_crawl.available
                  ? `${activeWebsite.common_crawl.captures} caps`
                  : "0 caps"}
              </div>
              <span className="mt-2 inline-block rounded-md bg-white px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
                Source: Common Crawl
              </span>
            </div>

            <div className="rounded-2xl bg-[#F5F5F7] p-4">
              <div className="text-[11px] font-medium text-zinc-500">
                RDAP Age &amp; Spam Risk
              </div>
              <div className="mt-1 text-2xl font-black text-[#0D0D10]">
                {activeWebsite.rdap.age_years !== null
                  ? `${activeWebsite.rdap.age_years}y`
                  : activeWebsite.wayback.age_years !== null
                  ? `${activeWebsite.wayback.age_years}y`
                  : "New"}
                <span className="ml-1.5 text-xs font-bold text-zinc-500">
                  · {activeWebsite.spam_risk_score}% risk
                </span>
              </div>
              <span className="mt-2 inline-block rounded-md bg-white px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
                {activeWebsite.is_reregistered
                  ? "RDAP Re-registered"
                  : "Source: RDAP / Wayback"}
              </span>
            </div>

            <div className="rounded-2xl bg-[#F5F5F7] p-4">
              <div className="text-[11px] font-medium text-zinc-500">
                DNS &amp; Security Health
              </div>
              <div className="mt-1 text-base font-extrabold text-[#0D0D10]">
                {[
                  activeWebsite.dns.has_mx ? "MX" : null,
                  activeWebsite.dns.has_spf ? "SPF" : null,
                  activeWebsite.dns.has_dmarc ? "DMARC" : null,
                  activeWebsite.has_hsts ? "HSTS" : null,
                ]
                  .filter(Boolean)
                  .join(" · ") || "Basic TLS"}
              </div>
              <span className="mt-2 inline-block rounded-md bg-white px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
                Source: Cloudflare DoH &amp; TLS
              </span>
            </div>
          </div>

          {/* Derived Target Publisher Requirements */}
          <div className="rounded-2xl border border-zinc-200 bg-white p-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-bold uppercase tracking-wide text-[#0D0D10]">
                Calibrated Publisher Requirements for Guest Articles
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

          {/* Per-Metric Telemetry List with Explicit Data-Source Badges */}
          <div className="space-y-2.5">
            {activeWebsite.website_checks.map((item) => (
              <div
                key={item.check}
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#F5F5F7] px-4 py-3"
              >
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white shadow-sm">
                    {item.check.includes("Age") || item.check.includes("Wayback") ? (
                      <Clock className="h-4 w-4 text-[#0D0D10]" />
                    ) : item.check.includes("Common Crawl") ? (
                      <Database className="h-4 w-4 text-[#0D0D10]" />
                    ) : item.check.includes("Sitemap") ? (
                      <FileText className="h-4 w-4 text-[#0D0D10]" />
                    ) : item.check.includes("Rank") ? (
                      <TrendingUp className="h-4 w-4 text-[#0D0D10]" />
                    ) : item.check.includes("Link") ? (
                      <Link2 className="h-4 w-4 text-[#0D0D10]" />
                    ) : (
                      <ShieldAlert className="h-4 w-4 text-[#0D0D10]" />
                    )}
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-bold text-[#0D0D10]">
                        {item.check}
                      </span>
                      <span className="rounded-md bg-white px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
                        {item.source}
                      </span>
                    </div>
                    <div className="mt-0.5 text-[11px] text-zinc-500">
                      {item.detail}
                    </div>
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
