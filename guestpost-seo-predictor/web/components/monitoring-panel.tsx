"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Globe,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { fetchDrift, fetchStats } from "@/lib/api";
import type { DriftResponse, MetadataResponse, StatsResponse } from "@/lib/types";

interface MonitoringPanelProps {
  metadata: MetadataResponse | null;
  refreshSignal: number;
}

export default function MonitoringPanel({
  metadata,
  refreshSignal,
}: MonitoringPanelProps) {
  const [stats, setStats] = useState<StatsResponse | null>(null);
  const [drift, setDrift] = useState<DriftResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const loadTelemetry = useCallback(async () => {
    setLoading(true);
    try {
      const [s, d] = await Promise.all([fetchStats(), fetchDrift()]);
      setStats(s);
      setDrift(d);
    } catch {
      // ignore transient network errors in telemetry view
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTelemetry();
  }, [loadTelemetry, refreshSignal]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-[#0D0D10]">
            Production Telemetry, Dual PSI Drift &amp; Model Card
          </h2>
          <p className="text-xs text-zinc-500">
            Population Stability Index comparing live articles &amp; domains
            against training baselines.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadTelemetry()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-xl bg-[#0D0D10] px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-zinc-800 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {/* Operational KPIs */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-2xl bg-[#F5F5F7] p-4">
          <span className="text-[11px] font-medium text-zinc-500">
            Domains Evaluated
          </span>
          <div className="mt-1 text-2xl font-black text-[#0D0D10]">
            {stats?.total_domains_evaluated ?? 0}
          </div>
        </div>
        <div className="rounded-2xl bg-[#F5F5F7] p-4">
          <span className="text-[11px] font-medium text-zinc-500">
            Articles Screened
          </span>
          <div className="mt-1 text-2xl font-black text-[#0D0D10]">
            {stats?.total_predictions ?? 0}
          </div>
        </div>
        <div className="rounded-2xl bg-[#F5F5F7] p-4">
          <span className="text-[11px] font-medium text-zinc-500">
            Acceptance Rate
          </span>
          <div className="mt-1 text-2xl font-black text-[#0D0D10]">
            {stats?.acceptance_rate !== null && stats?.acceptance_rate !== undefined
              ? `${Math.round(stats.acceptance_rate * 100)}%`
              : "—"}
          </div>
        </div>
        <div className="rounded-2xl bg-[#F5F5F7] p-4">
          <span className="text-[11px] font-medium text-zinc-500">
            Helpful Rate
          </span>
          <div className="mt-1 text-2xl font-black text-[#0D0D10]">
            {stats?.helpful_rate !== null && stats?.helpful_rate !== undefined
              ? `${Math.round(stats.helpful_rate * 100)}%`
              : "—"}
          </div>
          <span className="text-[10px] text-zinc-500">
            {stats?.feedback_count ?? 0} rated
          </span>
        </div>
      </div>

      {/* Domain Telemetry PSI Drift */}
      <div className="rounded-2xl border border-zinc-200 bg-white p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Globe className="h-4 w-4 text-[#0D0D10]" />
            <h3 className="text-xs font-bold uppercase tracking-wide text-[#0D0D10]">
              Domain Telemetry PSI Drift (vs. 30+ Benchmark Baseline)
            </h3>
          </div>
          {drift?.domain_retrain_recommended ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-3 py-1 text-[11px] font-semibold text-rose-800">
              <AlertTriangle className="h-3.5 w-3.5" />
              Domain Shift Detected
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full bg-[#F5F5F7] px-3 py-1 text-[11px] font-semibold text-[#0D0D10]">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
              Stable ({drift?.domain_sample_size ?? 0} domains)
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {drift?.domain_psi &&
            Object.entries(drift.domain_psi).map(([feature, score]) => {
              const st = drift.domain_status_by_feature?.[feature] ?? "stable";
              const pct = Math.min(100, Math.round((score / 0.4) * 100));
              return (
                <div key={feature} className="rounded-xl bg-[#F5F5F7] p-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-mono font-semibold text-[#0D0D10]">
                      {feature}
                    </span>
                    <span className="text-[11px] font-semibold text-zinc-600">
                      {score.toFixed(4)} ({st})
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full rounded-full bg-zinc-200">
                    <div
                      className={`h-1.5 rounded-full ${
                        score > 0.25
                          ? "bg-rose-600"
                          : score >= 0.1
                          ? "bg-amber-500"
                          : "bg-[#0D0D10]"
                      }`}
                      style={{ width: `${Math.max(5, pct)}%` }}
                    />
                  </div>
                </div>
              );
            })}
        </div>
      </div>

      {/* Article Pitch PSI Drift */}
      <div className="rounded-2xl border border-zinc-200 bg-white p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-[#0D0D10]" />
            <h3 className="text-xs font-bold uppercase tracking-wide text-[#0D0D10]">
              Article Pitch PSI Drift (vs. Training Baseline)
            </h3>
          </div>
          {drift?.retrain_recommended ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-3 py-1 text-[11px] font-semibold text-rose-800">
              <AlertTriangle className="h-3.5 w-3.5" />
              Retrain Recommended
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full bg-[#F5F5F7] px-3 py-1 text-[11px] font-semibold text-[#0D0D10]">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
              Stable ({drift?.sample_size ?? 0} articles)
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {drift &&
            Object.entries(drift.psi).map(([feature, score]) => {
              const st = drift.status_by_feature[feature];
              const pct = Math.min(100, Math.round((score / 0.4) * 100));
              return (
                <div key={feature} className="rounded-xl bg-[#F5F5F7] p-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-mono font-semibold text-[#0D0D10]">
                      {feature}
                    </span>
                    <span className="text-[11px] font-semibold text-zinc-600">
                      {score.toFixed(4)} ({st})
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full rounded-full bg-zinc-200">
                    <div
                      className={`h-1.5 rounded-full ${
                        score > 0.25
                          ? "bg-rose-600"
                          : score >= 0.1
                          ? "bg-amber-500"
                          : "bg-[#0D0D10]"
                      }`}
                      style={{ width: `${Math.max(5, pct)}%` }}
                    />
                  </div>
                </div>
              );
            })}
        </div>
      </div>

      {/* Model Card Summary */}
      {metadata && (
        <div className="rounded-2xl bg-[#F5F5F7] p-5">
          <div className="mb-3 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-[#0D0D10]" />
            <h3 className="text-xs font-bold uppercase tracking-wide text-[#0D0D10]">
              Model Card ({metadata.model_version})
            </h3>
          </div>
          <div className="grid grid-cols-1 gap-3 text-xs text-zinc-600 sm:grid-cols-3">
            <div className="rounded-xl bg-white p-3">
              <div className="font-bold text-[#0D0D10]">
                Calibrated Domain Model
              </div>
              <p className="mt-1">
                Benchmark:{" "}
                <strong>{metadata.domain_benchmark_count ?? "—"} sites</strong>
              </p>
              <p>
                MAE:{" "}
                <strong>{metadata.domain_model_metrics?.mae ?? "—"}</strong> ·{" "}
                Spearman:{" "}
                <strong>
                  {metadata.domain_model_metrics?.spearman_rho ?? "—"}
                </strong>
              </p>
            </div>
            <div className="rounded-xl bg-white p-3">
              <div className="font-bold text-[#0D0D10]">
                Article Acceptance &amp; Tier
              </div>
              <p className="mt-1">
                Accept Macro F1:{" "}
                <strong>
                  {metadata.acceptance_metrics?.test_f1_macro ?? "—"}
                </strong>
              </p>
              <p>
                ROC-AUC:{" "}
                <strong>
                  {metadata.acceptance_metrics?.test_roc_auc ?? "—"}
                </strong>
              </p>
            </div>
            <div className="rounded-xl bg-white p-3">
              <div className="font-bold text-[#0D0D10]">
                Responsible AI Guardrails
              </div>
              <p className="mt-1">
                Explicit data-source badges; no fake traffic numbers; confidence
                &lt; 65% flagged for manual review.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
