"use client";

import type React from "react";
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  FileCheck2,
  Globe,
  Search,
  Sparkles,
} from "lucide-react";
import { evaluateWebsite, fetchMetadata, predictPitch } from "@/lib/api";
import { NICHES } from "@/lib/feature-extractor";
import type {
  MetadataResponse,
  PredictRequest,
  PredictResponse,
  TargetWebsiteRequirements,
  TrafficPoint,
  WebsiteEvalResponse,
} from "@/lib/types";
import CircularRing from "./circular-ring";
import MonitoringPanel from "./monitoring-panel";
import PitchForm from "./pitch-form";
import PredictionResult from "./prediction-result";
import SidebarNav, { type NavSection } from "./sidebar-nav";
import StatsSplineChart from "./stats-spline-chart";
import WebsiteEvaluator from "./website-evaluator";

interface HistoryEntry {
  id: number;
  title: string;
  niche: string;
  readinessScore: number;
  acceptanceStatus: string;
  engagementTier: string;
  input: PredictRequest;
  response: PredictResponse;
}

const DEFAULT_REQUIREMENTS: TargetWebsiteRequirements = {
  min_word_count: 850,
  max_promo_backlinks: 2,
  min_h2_count: 3,
  min_authority_links: 2,
  min_flesch_score: 40.0,
  max_keyword_density_pct: 2.8,
  require_author_bio: true,
  require_meta_description: true,
};

const DEFAULT_FORM: PredictRequest = {
  title: "",
  body_text: "",
  niche: NICHES[0],
  target_keyword: "",
  internal_links: 2,
  external_authority_links: 3,
  promotional_backlinks: 1,
  has_author_bio: true,
  meta_description_present: true,
};

export default function GuestPostPredictor() {
  const [activeSection, setActiveSection] = useState<NavSection>("website");
  const [quickSearch, setQuickSearch] = useState("");
  const [quickSearching, setQuickSearching] = useState(false);

  const [siteHistory, setSiteHistory] = useState<WebsiteEvalResponse[]>([]);
  const [activeWebsite, setActiveWebsite] = useState<WebsiteEvalResponse | null>(
    null
  );
  const [requirements, setRequirements] =
    useState<TargetWebsiteRequirements>(DEFAULT_REQUIREMENTS);

  const [formData, setFormData] = useState<PredictRequest>(DEFAULT_FORM);
  const [metadata, setMetadata] = useState<MetadataResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PredictResponse | null>(null);
  const [submittedInput, setSubmittedInput] = useState<PredictRequest | null>(
    null
  );
  const [error, setError] = useState<string | null>(null);
  const [articleHistory, setArticleHistory] = useState<HistoryEntry[]>([]);
  const [refreshSignal, setRefreshSignal] = useState(0);

  useEffect(() => {
    fetchMetadata()
      .then((m) => setMetadata(m))
      .catch(() => {
        // fallback to default NICHES if metadata unavailable
      });
  }, []);

  const handleSiteEvaluated = (site: WebsiteEvalResponse) => {
    setActiveWebsite(site);
    setRequirements(site.publisher_requirements);
    setFormData((prev) => ({
      ...prev,
      niche: site.detected_niche || prev.niche,
      target_website_domain: site.domain,
    }));
    setSiteHistory((prev) => {
      const filtered = prev.filter((s) => s.domain !== site.domain);
      return [site, ...filtered].slice(0, 5);
    });
  };

  const handleQuickDomainSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickSearch.trim()) return;
    setQuickSearching(true);
    try {
      const site = await evaluateWebsite(quickSearch.trim());
      handleSiteEvaluated(site);
      setActiveSection("website");
    } catch {
      setActiveSection("website");
    } finally {
      setQuickSearching(false);
    }
  };

  const handlePredict = async (payload: PredictRequest) => {
    setLoading(true);
    setError(null);
    setResult(null);
    setSubmittedInput(payload);

    try {
      const data = await predictPitch(payload);
      setResult(data);
      setRefreshSignal((s) => s + 1);
      setArticleHistory((prev) =>
        [
          {
            id: data.prediction_id,
            title: payload.title,
            niche: payload.niche,
            readinessScore: data.readiness_score,
            acceptanceStatus: data.acceptance_status,
            engagementTier: data.engagement_tier,
            input: payload,
            response: data,
          },
          ...prev,
        ].slice(0, 5)
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to connect to prediction API"
      );
    } finally {
      setLoading(false);
    }
  };

  const handleResetAll = () => {
    setActiveWebsite(null);
    setRequirements(DEFAULT_REQUIREMENTS);
    setFormData(DEFAULT_FORM);
    setResult(null);
    setError(null);
    setQuickSearch("");
  };

  const nicheOptions = metadata?.niches?.length
    ? metadata.niches
    : [...NICHES];

  // Spline chart points: live evaluated website traffic curve or screened readiness trend
  const chartPoints: TrafficPoint[] = activeWebsite?.traffic_trend?.length
    ? activeWebsite.traffic_trend
    : articleHistory.length >= 2
    ? [...articleHistory]
        .reverse()
        .map((h, i) => ({ label: `P${i + 1}`, value: h.readinessScore }))
    : [
        { label: "Mon", value: 1.4 },
        { label: "Tue", value: 2.2 },
        { label: "Wed", value: 3.1 },
        { label: "Thu", value: 1.9 },
        { label: "Fri", value: 4.3 },
        { label: "Sat", value: 3.5 },
        { label: "Sun", value: 2.8 },
      ];

  const chartUnit =
    !activeWebsite && articleHistory.length >= 2 ? "%" : "K";

  return (
    <div className="min-h-screen bg-[#EFEFEF] p-3 sm:p-6 lg:p-8">
      {/* Main Rounded White Dashboard Shell */}
      <div className="mx-auto flex max-w-[1360px] flex-col gap-6 rounded-[30px] bg-white p-4 shadow-[0_24px_60px_-15px_rgba(15,23,42,0.08)] sm:p-7 lg:flex-row">
        {/* Left Floating Matte-Black Dock */}
        <SidebarNav
          activeSection={activeSection}
          onSelect={setActiveSection}
          onResetAll={handleResetAll}
        />

        {/* Workspace + Right Insights Grid */}
        <div className="min-w-0 flex-1 space-y-6">
          {/* Top Row: Welcome Card + Search & 2 KPI Cards */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
            {/* Left Top: Welcome Greeting + Active Target Strip */}
            <div className="space-y-4 xl:col-span-7">
              <div className="relative flex items-center justify-between overflow-hidden rounded-2xl bg-[#F5F5F7] px-6 py-5">
                <div>
                  <h1 className="text-2xl font-extrabold tracking-tight text-[#0D0D10] sm:text-[26px]">
                    Hello Editor!
                  </h1>
                  <p className="mt-1 text-xs text-zinc-600 sm:text-sm">
                    Evaluate publisher authority &amp; verify if your article
                    meets site requirements.
                  </p>
                </div>

                {/* Minimal Monochrome Line-Art Editorial Avatar SVG */}
                <svg
                  viewBox="0 0 110 88"
                  className="hidden h-20 w-24 shrink-0 sm:block"
                  aria-hidden="true"
                >
                  <circle
                    cx="68"
                    cy="30"
                    r="16"
                    fill="#FFFFFF"
                    stroke="#0D0D10"
                    strokeWidth="2.5"
                  />
                  <path
                    d="M52 24 C54 12, 82 12, 84 24"
                    fill="#0D0D10"
                  />
                  <circle cx="62" cy="30" r="2" fill="#0D0D10" />
                  <circle cx="74" cy="30" r="2" fill="#0D0D10" />
                  <path
                    d="M63 37 Q68 41 73 37"
                    fill="none"
                    stroke="#0D0D10"
                    strokeWidth="2"
                    strokeLinecap="round"
                  />
                  <path
                    d="M44 86 C46 60, 90 60, 92 86"
                    fill="#0D0D10"
                  />
                  <path
                    d="M36 62 L24 44 M24 44 L20 50 M24 44 L31 45"
                    fill="none"
                    stroke="#0D0D10"
                    strokeWidth="2.5"
                    strokeLinecap="round"
                  />
                </svg>
              </div>

              {/* Active Target / Quick Switch Bar (mirrors "Spanish B2 | 83% | Continue") */}
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#F5F5F7] px-4 py-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white shadow-sm">
                    {activeWebsite ? (
                      <Globe className="h-4 w-4 text-[#0D0D10]" />
                    ) : (
                      <FileCheck2 className="h-4 w-4 text-[#0D0D10]" />
                    )}
                  </div>
                  <div>
                    <div className="text-xs font-bold text-[#0D0D10]">
                      {activeWebsite
                        ? activeWebsite.domain
                        : "Target: Standard SEO Rules"}
                    </div>
                    <div className="text-[11px] text-zinc-500">
                      {activeWebsite
                        ? `DA ${activeWebsite.domain_authority} · DR ${activeWebsite.domain_rating} · ${activeWebsite.estimated_traffic_label}`
                        : "Evaluate a website or test an article directly"}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <CircularRing
                    value={
                      result
                        ? result.readiness_score
                        : activeWebsite
                        ? activeWebsite.domain_authority
                        : 0
                    }
                    size={42}
                    strokeWidth={3.5}
                  />
                  <button
                    type="button"
                    onClick={() =>
                      setActiveSection(
                        activeSection === "website" ? "article" : "website"
                      )
                    }
                    className="rounded-xl bg-[#0D0D10] px-4 py-2 text-xs font-semibold text-white transition hover:bg-zinc-800"
                  >
                    {activeSection === "website"
                      ? "Check Article"
                      : "Scan Website"}
                  </button>
                  <div className="hidden items-center gap-1.5 sm:flex">
                    <button
                      type="button"
                      aria-label="Previous tool"
                      onClick={() => setActiveSection("website")}
                      className="flex h-8 w-8 items-center justify-center rounded-full border border-zinc-300 bg-white text-[#0D0D10] hover:bg-zinc-100"
                    >
                      <ArrowLeft className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      aria-label="Next tool"
                      onClick={() => setActiveSection("article")}
                      className="flex h-8 w-8 items-center justify-center rounded-full border border-zinc-300 bg-white text-[#0D0D10] hover:bg-zinc-100"
                    >
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Right Top: Quick Domain Search + 2 Bold KPI Cards */}
            <div className="space-y-4 xl:col-span-5">
              <form
                onSubmit={handleQuickDomainSearch}
                className="flex items-center gap-3"
              >
                <div className="relative flex-1">
                  <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
                  <input
                    type="text"
                    aria-label="Quick evaluate website domain"
                    value={quickSearch}
                    onChange={(e) => setQuickSearch(e.target.value)}
                    placeholder="Quick scan domain (e.g. ahrefs.com)..."
                    className="w-full rounded-xl bg-[#F5F5F7] py-2.5 pl-10 pr-4 text-xs font-medium text-[#0D0D10] placeholder:text-zinc-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0D0D10]"
                  />
                </div>
                <button
                  type="submit"
                  disabled={quickSearching}
                  className="shrink-0 rounded-xl bg-[#0D0D10] px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-zinc-800 disabled:opacity-50"
                >
                  {quickSearching ? "..." : "Go"}
                </button>
              </form>

              <div className="grid grid-cols-2 gap-3.5">
                <div className="flex items-center gap-3 rounded-2xl bg-[#F5F5F7] px-5 py-4">
                  <span className="text-4xl font-black tracking-tight text-[#0D0D10]">
                    {siteHistory.length}
                  </span>
                  <span className="text-xs font-medium leading-tight text-zinc-600">
                    Websites
                    <br />
                    evaluated
                  </span>
                </div>
                <div className="flex items-center gap-3 rounded-2xl bg-[#F5F5F7] px-5 py-4">
                  <span className="text-4xl font-black tracking-tight text-[#0D0D10]">
                    {articleHistory.length}
                  </span>
                  <span className="text-xs font-medium leading-tight text-zinc-600">
                    Articles
                    <br />
                    screened
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Main 2-Column Body */}
          <div className="grid grid-cols-1 gap-7 xl:grid-cols-12">
            {/* Left Column (7 cols): Tool Tabs & Active Evaluator */}
            <div className="space-y-5 xl:col-span-7">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-100 pb-3">
                <div className="flex items-center gap-5">
                  {(
                    [
                      { id: "website", label: "Website Evaluation" },
                      { id: "article", label: "Article Evaluation" },
                      { id: "monitoring", label: "Monitoring & Drift" },
                    ] as const
                  ).map((tab) => {
                    const active = activeSection === tab.id;
                    return (
                      <button
                        key={tab.id}
                        type="button"
                        onClick={() => setActiveSection(tab.id)}
                        className={`text-sm font-bold transition ${
                          active
                            ? "text-[#0D0D10]"
                            : "text-zinc-400 hover:text-zinc-700"
                        }`}
                      >
                        {tab.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              {activeSection === "website" && (
                <WebsiteEvaluator
                  activeWebsite={activeWebsite}
                  onEvaluated={handleSiteEvaluated}
                  onProceedToArticle={() => setActiveSection("article")}
                />
              )}

              {activeSection === "article" && (
                <div className="space-y-6">
                  <PitchForm
                    formData={formData}
                    niches={nicheOptions}
                    loading={loading}
                    activeWebsite={activeWebsite}
                    requirements={requirements}
                    onRequirementsChange={setRequirements}
                    onChange={setFormData}
                    onSubmit={handlePredict}
                  />
                  <PredictionResult
                    result={result}
                    error={error}
                    loading={loading}
                    submittedInput={submittedInput}
                    onRetry={() =>
                      submittedInput && handlePredict(submittedInput)
                    }
                    onFeedbackSent={() => setRefreshSignal((s) => s + 1)}
                  />
                </div>
              )}

              {activeSection === "monitoring" && (
                <MonitoringPanel
                  metadata={metadata}
                  refreshSignal={refreshSignal}
                />
              )}
            </div>

            {/* Right Column (5 cols): Statistics Spline + History + Editorial Insight Card */}
            <div className="space-y-5 xl:col-span-5">
              {/* Your Statistics Spline Card */}
              <div className="rounded-2xl border border-zinc-100 bg-white p-5 shadow-sm">
                <div className="mb-2 flex items-center justify-between">
                  <div>
                    <h2 className="text-base font-extrabold text-[#0D0D10]">
                      Your statistics
                    </h2>
                    <p className="text-[11px] font-medium text-zinc-500">
                      {activeWebsite
                        ? `${activeWebsite.domain} estimated traffic index`
                        : articleHistory.length >= 2
                        ? "Article readiness score trend"
                        : "Baseline SEO traffic index"}
                    </p>
                  </div>
                  <span className="rounded-xl bg-[#F5F5F7] px-3 py-1 text-[11px] font-semibold text-[#0D0D10]">
                    Weekly
                  </span>
                </div>
                <StatsSplineChart points={chartPoints} unitSuffix={chartUnit} />
              </div>

              {/* Recent Evaluated Sites & Articles List */}
              {(siteHistory.length > 0 || articleHistory.length > 0) && (
                <div className="space-y-2.5">
                  <h3 className="text-xs font-bold uppercase tracking-wide text-zinc-500">
                    Recent Evaluations
                  </h3>
                  {siteHistory.slice(0, 3).map((site) => (
                    <div
                      key={site.domain}
                      className="flex items-center justify-between gap-3 rounded-2xl bg-[#F5F5F7] px-4 py-3"
                    >
                      <div className="flex min-w-0 items-center gap-3">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white shadow-sm">
                          <Globe className="h-4 w-4 text-[#0D0D10]" />
                        </div>
                        <div className="min-w-0">
                          <div className="truncate text-xs font-bold text-[#0D0D10]">
                            {site.domain}
                          </div>
                          <div className="text-[11px] text-zinc-500">
                            DA {site.domain_authority} · DR {site.domain_rating}{" "}
                            · {site.estimated_traffic_label}
                          </div>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          handleSiteEvaluated(site);
                          setActiveSection("website");
                        }}
                        className="shrink-0 rounded-xl bg-[#0D0D10] px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-zinc-800"
                      >
                        Inspect
                      </button>
                    </div>
                  ))}

                  {articleHistory.slice(0, 3).map((item) => (
                    <div
                      key={item.id}
                      className="flex items-center justify-between gap-3 rounded-2xl bg-[#F5F5F7] px-4 py-3"
                    >
                      <div className="flex min-w-0 items-center gap-3">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white shadow-sm">
                          <CheckCircle2 className="h-4 w-4 text-[#0D0D10]" />
                        </div>
                        <div className="min-w-0">
                          <div className="truncate text-xs font-bold text-[#0D0D10]">
                            {item.title}
                          </div>
                          <div className="text-[11px] text-zinc-500">
                            {item.readinessScore}% Ready · {item.engagementTier}{" "}
                            Tier
                          </div>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setFormData(item.input);
                          setResult(item.response);
                          setSubmittedInput(item.input);
                          setError(null);
                          setActiveSection("article");
                        }}
                        className="shrink-0 rounded-xl bg-[#0D0D10] px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-zinc-800"
                      >
                        View
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {/* Bottom Monochrome Insight Card (mirrors "Learn even more!" card) */}
              <div className="flex items-center justify-between gap-4 rounded-2xl bg-[#F5F5F7] p-5">
                <div className="space-y-2">
                  <div className="inline-flex items-center gap-1 text-[11px] font-semibold text-zinc-500">
                    <Sparkles className="h-3.5 w-3.5 text-[#0D0D10]" />
                    Editorial Workflow
                  </div>
                  <h3 className="text-base font-extrabold text-[#0D0D10]">
                    Screen before pitching!
                  </h3>
                  <p className="text-xs text-zinc-600">
                    Scan any publisher domain first to lock DA/DR rules, then
                    verify your article meets 100% of their criteria.
                  </p>
                  <button
                    type="button"
                    onClick={() =>
                      setActiveSection(
                        activeSection === "article" ? "website" : "article"
                      )
                    }
                    className="mt-1 inline-flex rounded-xl bg-[#0D0D10] px-4 py-2 text-xs font-semibold text-white transition hover:bg-zinc-800"
                  >
                    {activeSection === "article"
                      ? "Scan Target Site"
                      : "Check Article Now"}
                  </button>
                </div>

                {/* Crisp Black-Line Open Book / SEO Insight Illustration */}
                <svg
                  viewBox="0 0 96 84"
                  className="hidden h-20 w-24 shrink-0 sm:block"
                  aria-hidden="true"
                >
                  <path
                    d="M12 66 L48 74 L84 66 L84 30 L48 38 L12 30 Z"
                    fill="#FFFFFF"
                    stroke="#0D0D10"
                    strokeWidth="2.3"
                    strokeLinejoin="round"
                  />
                  <line
                    x1="48"
                    y1="38"
                    x2="48"
                    y2="74"
                    stroke="#0D0D10"
                    strokeWidth="2.3"
                  />
                  <circle
                    cx="48"
                    cy="20"
                    r="11"
                    fill="#FFFFFF"
                    stroke="#0D0D10"
                    strokeWidth="2.3"
                  />
                  <path
                    d="M44 20 L47 23 L53 17"
                    fill="none"
                    stroke="#0D0D10"
                    strokeWidth="2.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
