"use client";

import { useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  Copy,
  FileSearch,
  ThumbsDown,
  ThumbsUp,
  XCircle,
} from "lucide-react";
import { sendFeedback } from "@/lib/api";
import type { PredictRequest, PredictResponse } from "@/lib/types";
import CircularRing from "./circular-ring";

interface PredictionResultProps {
  result: PredictResponse | null;
  error: string | null;
  loading: boolean;
  submittedInput: PredictRequest | null;
  onRetry: () => void;
  onFeedbackSent?: () => void;
}

export default function PredictionResult({
  result,
  error,
  loading,
  submittedInput,
  onRetry,
  onFeedbackSent,
}: PredictionResultProps) {
  const [copied, setCopied] = useState(false);
  const [fbState, setFbState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [showCorrection, setShowCorrection] = useState(false);
  const [correctAccept, setCorrectAccept] = useState<string>("");
  const [comment, setComment] = useState("");
  const [lastResultId, setLastResultId] = useState<number | null>(null);

  if (result && result.prediction_id !== lastResultId) {
    setLastResultId(result.prediction_id);
    setFbState("idle");
    setShowCorrection(false);
    setCorrectAccept("");
    setComment("");
  }

  // 2. LOADING STATE — Skeleton matching answer layout
  if (loading) {
    return (
      <div
        className="space-y-4 rounded-2xl bg-[#F5F5F7] p-6"
        aria-busy="true"
      >
        <div className="h-7 w-2/5 animate-pulse rounded-lg bg-zinc-200" />
        <div className="h-3 w-full animate-pulse rounded bg-zinc-200" />
        <div className="grid grid-cols-3 gap-3 pt-2">
          <div className="h-16 animate-pulse rounded-xl bg-white" />
          <div className="h-16 animate-pulse rounded-xl bg-white" />
          <div className="h-16 animate-pulse rounded-xl bg-white" />
        </div>
        <div className="space-y-2 pt-2">
          <div className="h-12 w-full animate-pulse rounded-xl bg-white" />
          <div className="h-12 w-full animate-pulse rounded-xl bg-white" />
          <div className="h-12 w-5/6 animate-pulse rounded-xl bg-white" />
        </div>
      </div>
    );
  }

  // 5. ERROR STATE — Actionable message + retry preserving inputs
  if (error) {
    return (
      <div
        role="alert"
        className="rounded-2xl border border-rose-200 bg-rose-50 p-5 text-rose-900"
      >
        <div className="flex items-start gap-3">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
          <div className="space-y-2">
            <h3 className="text-sm font-bold">Article Evaluation Failed</h3>
            <p className="text-xs text-rose-800">
              {error}. Your article draft has been preserved.
            </p>
            <button
              type="button"
              onClick={onRetry}
              className="rounded-xl bg-[#0D0D10] px-4 py-1.5 text-xs font-semibold text-white transition hover:bg-zinc-800"
            >
              Retry Evaluation
            </button>
          </div>
        </div>
      </div>
    );
  }

  // 1. EMPTY STATE — Crisp monochrome explainer
  if (!result) {
    return (
      <div className="rounded-2xl border border-dashed border-zinc-300 bg-[#FAFAFB] p-7 text-center">
        <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-[#F5F5F7] text-[#0D0D10]">
          <FileSearch className="h-5 w-5" />
        </div>
        <h3 className="text-sm font-bold text-[#0D0D10]">
          Verify If Your Article Meets Website Requirements
        </h3>
        <p className="mx-auto mt-1.5 max-w-md text-xs text-zinc-500">
          Paste your draft or fetch an article URL above. GuestPostIQ checks
          whether your article is perfect for the target site, estimates
          acceptance probability &amp; traffic tier, and lists any unmet rules.
        </p>
      </div>
    );
  }

  // 3. SUCCESS & 4. LOW-CONFIDENCE STATES
  const isAccepted = result.acceptance_status === "ACCEPTED";
  const confPct = Math.round(result.confidence * 100);
  const acceptPct = Math.round(result.acceptance_probability * 100);

  const handleCopySummary = async () => {
    const failedReqs = result.requirement_checks
      .filter((r) => !r.met)
      .map((r) => r.requirement)
      .join(", ");
    const summary = [
      `Title: ${submittedInput?.title ?? "Draft"}`,
      `Target Site: ${submittedInput?.target_website_domain ?? "Standard"}`,
      `Readiness: ${result.readiness_score}% (${result.readiness_verdict})`,
      `ML Verdict: ${result.acceptance_status} (${acceptPct}%) | Tier: ${result.engagement_tier}`,
      failedReqs ? `Unmet Rules: ${failedReqs}` : "All website requirements met",
    ].join(" | ");
    await navigator.clipboard.writeText(summary);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleFeedback = async (helpful: boolean) => {
    if (!helpful && !showCorrection) {
      setShowCorrection(true);
      return;
    }
    setFbState("sending");
    try {
      await sendFeedback({
        prediction_id: result.prediction_id,
        is_helpful: helpful,
        correct_acceptance_label:
          correctAccept === "" ? null : Number(correctAccept),
        comment: comment.trim() || null,
      });
      setFbState("sent");
      setShowCorrection(false);
      onFeedbackSent?.();
    } catch {
      setFbState("error");
    }
  };

  return (
    <section aria-live="polite" className="space-y-4">
      {/* Main Readiness & Verdict Card */}
      <div className="rounded-2xl bg-[#F5F5F7] p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <CircularRing value={result.readiness_score} size={58} strokeWidth={5} />
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
                Article Readiness Verdict
              </div>
              <h2 className="mt-0.5 text-lg font-extrabold text-[#0D0D10]">
                {result.readiness_verdict}
              </h2>
              <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                    isAccepted
                      ? "bg-[#0D0D10] text-white"
                      : "bg-white text-rose-700"
                  }`}
                >
                  {isAccepted ? "ML: Accepted" : "ML: Needs Revision"} ({acceptPct}%)
                </span>
                <span className="rounded-full bg-white px-2.5 py-0.5 text-[11px] font-semibold text-zinc-700">
                  {result.engagement_tier} Traffic Tier
                </span>
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={handleCopySummary}
            className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3.5 py-2 text-xs font-semibold text-[#0D0D10] shadow-sm transition hover:bg-zinc-100"
          >
            {copied ? (
              <>
                <ClipboardCheck className="h-3.5 w-3.5 text-emerald-600" />
                Copied
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" />
                Copy Report
              </>
            )}
          </button>
        </div>

        {/* Confidence Bar */}
        <div className="mt-5 space-y-1.5">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-600">
            <span>{result.confidence_label}</span>
            <span className="font-bold text-[#0D0D10]">{confPct}% confidence</span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-200">
            <div
              className="h-full rounded-full bg-[#0D0D10] transition-all duration-500"
              style={{ width: `${confPct}%` }}
            />
          </div>
        </div>

        {/* Low-Confidence Close Call Warning */}
        {result.is_close_call && (
          <div className="mt-4 flex items-start gap-2.5 rounded-xl bg-white p-3.5 text-xs text-zinc-800 shadow-sm">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
            <div>
              <strong>Close Call Warning:</strong> Model confidence is{" "}
              {confPct}% (near decision boundary). Route this draft for quick
              manual editorial triage.
            </div>
          </div>
        )}
      </div>

      {/* Website Requirements Compliance Matrix (Horizontal Card Rows matching screenshot) */}
      <div className="space-y-2.5">
        <div className="flex items-center justify-between px-1">
          <h3 className="text-xs font-bold uppercase tracking-wide text-zinc-500">
            Website Requirements Compliance
          </h3>
          <span className="text-[11px] font-semibold text-zinc-600">
            {result.requirement_checks.filter((c) => c.met).length}/
            {result.requirement_checks.length} rules met
          </span>
        </div>

        {result.requirement_checks.map((item) => (
          <div
            key={item.requirement}
            className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#F5F5F7] px-4 py-3"
          >
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white shadow-sm">
                {item.met ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                ) : (
                  <XCircle className="h-4 w-4 text-rose-600" />
                )}
              </div>
              <div>
                <div className="text-xs font-bold text-[#0D0D10]">
                  {item.requirement}
                </div>
                <div className="text-[11px] text-zinc-500">{item.detail}</div>
              </div>
            </div>

            <div className="flex items-center gap-2 text-xs">
              <span className="rounded-lg bg-white px-2.5 py-1 font-mono text-[11px] text-zinc-700">
                {item.actual} / {item.target}
              </span>
              <span
                className={`rounded-xl px-3 py-1 text-[11px] font-semibold ${
                  item.met
                    ? "bg-[#0D0D10] text-white"
                    : "bg-rose-600 text-white"
                }`}
              >
                {item.met ? "Met" : "Fix"}
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* 7-Point SEO Diagnostics */}
      <div className="rounded-2xl border border-zinc-200 bg-white p-5">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-xs font-bold uppercase tracking-wide text-[#0D0D10]">
            Detailed SEO &amp; Readability Audit
          </h3>
          <span className="text-[11px] text-zinc-500">
            {result.model_version} · {result.latency_ms} ms
          </span>
        </div>
        <div className="divide-y divide-zinc-100">
          {result.seo_diagnostics.map((item) => (
            <div
              key={item.metric}
              className="flex items-start justify-between gap-3 py-2.5 text-xs"
            >
              <div className="flex items-start gap-2.5">
                {item.status === "pass" ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                ) : item.status === "warning" ? (
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
                ) : (
                  <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                )}
                <div>
                  <div className="font-bold text-[#0D0D10]">{item.metric}</div>
                  <div className="text-zinc-500">{item.recommendation}</div>
                </div>
              </div>
              <span className="shrink-0 rounded-lg bg-[#F5F5F7] px-2.5 py-1 font-mono text-[11px] font-semibold text-[#0D0D10]">
                {item.value}
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Editor Feedback Loop */}
      <div className="rounded-2xl bg-[#F5F5F7] p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-xs font-bold text-[#0D0D10]">
              Was this screening verdict accurate?
            </h3>
            <p className="text-[11px] text-zinc-500">
              Recorded for model drift &amp; retraining feedback.
            </p>
          </div>
          {fbState === "sent" ? (
            <span className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3 py-1.5 text-xs font-semibold text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Saved
            </span>
          ) : (
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={fbState === "sending"}
                onClick={() => handleFeedback(true)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3 py-1.5 text-xs font-semibold text-[#0D0D10] shadow-sm transition hover:bg-zinc-100 disabled:opacity-50"
              >
                <ThumbsUp className="h-3.5 w-3.5" />
                Helpful
              </button>
              <button
                type="button"
                disabled={fbState === "sending"}
                onClick={() => handleFeedback(false)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3 py-1.5 text-xs font-semibold text-[#0D0D10] shadow-sm transition hover:bg-zinc-100 disabled:opacity-50"
              >
                <ThumbsDown className="h-3.5 w-3.5" />
                Needs Correction
              </button>
            </div>
          )}
        </div>

        {showCorrection && fbState !== "sent" && (
          <div className="mt-3 space-y-2.5 border-t border-zinc-200 pt-3">
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              <select
                aria-label="True Editorial Outcome"
                value={correctAccept}
                onChange={(e) => setCorrectAccept(e.target.value)}
                className="rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs"
              >
                <option value="">Select actual outcome...</option>
                <option value="1">Accepted</option>
                <option value="0">Revision Needed / Rejected</option>
              </select>
              <input
                aria-label="Optional Editor Note"
                type="text"
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                placeholder="Optional note..."
                className="rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs"
              />
            </div>
            <button
              type="button"
              onClick={() => handleFeedback(false)}
              disabled={fbState === "sending"}
              className="rounded-xl bg-[#0D0D10] px-4 py-1.5 text-xs font-semibold text-white hover:bg-zinc-800 disabled:opacity-50"
            >
              Submit Correction
            </button>
          </div>
        )}
        {fbState === "error" && (
          <p className="mt-2 text-xs text-rose-600">
            Could not record feedback right now.
          </p>
        )}
      </div>
    </section>
  );
}
