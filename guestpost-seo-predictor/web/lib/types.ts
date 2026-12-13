export type NicheOption =
  | "Technology & AI"
  | "Digital Marketing & SEO"
  | "SaaS & Business"
  | "Finance & FinTech"
  | "Health & Lifestyle";

export interface TargetWebsiteRequirements {
  min_word_count: number;
  max_promo_backlinks: number;
  min_h2_count: number;
  min_authority_links: number;
  min_flesch_score: number;
  max_keyword_density_pct: number;
  require_author_bio: boolean;
  require_meta_description: boolean;
}

export interface PredictRequest {
  title: string;
  body_text: string;
  niche: string;
  target_keyword: string;
  internal_links: number;
  external_authority_links: number;
  promotional_backlinks: number;
  has_author_bio: boolean;
  meta_description_present: boolean;
  target_website_domain?: string | null;
  target_requirements?: TargetWebsiteRequirements | null;
}

export interface SeoDiagnosticItem {
  metric: string;
  value: string;
  status: "pass" | "warning" | "fail";
  recommendation: string;
}

export interface RequirementCheckItem {
  requirement: string;
  target: string;
  actual: string;
  met: boolean;
  detail: string;
}

export interface PredictResponse {
  prediction_id: number;
  predicted_acceptance_label: number;
  acceptance_status: "ACCEPTED" | "REVISION_NEEDED";
  acceptance_probability: number;
  confidence: number;
  confidence_label: string;
  is_close_call: boolean;
  readiness_score: number;
  is_perfect: boolean;
  readiness_verdict: string;
  requirement_checks: RequirementCheckItem[];
  engagement_tier_label: number;
  engagement_tier: "Low" | "Medium" | "High";
  engagement_probabilities: Record<string, number>;
  extracted_features: Record<string, number | string>;
  seo_diagnostics: SeoDiagnosticItem[];
  model_version: string;
  latency_ms: number;
}

export interface WebsiteEvalRequest {
  url: string;
}

export interface WebsiteCheckItem {
  check: string;
  value: string;
  status: "pass" | "warning" | "fail";
  source: string;
  detail: string;
}

export interface TelemetryPoint {
  label: string;
  value: number;
}

export interface CommonCrawlTelemetry {
  available: boolean;
  index_id: string;
  captures: number;
  unique_urls: number;
  subdomains: number;
  ok_200_ratio: number;
  note: string;
}

export interface WaybackTelemetry {
  available: boolean;
  first_seen: string | null;
  age_years: number | null;
  captures_180d: number;
}

export interface RdapTelemetry {
  available: boolean;
  registered_at: string | null;
  age_years: number | null;
}

export interface TrancoTelemetry {
  available: boolean;
  rank: number | null;
  date: string | null;
}

export interface WikipediaTelemetry {
  available: boolean;
  mentions: number;
}

export interface DnsTelemetry {
  available: boolean;
  has_spf: boolean;
}

export interface OpenPageRankTelemetry {
  available: boolean;
  configured: boolean;
  page_rank: number | null;
  domain_rating: number | null;
  global_rank: number | null;
  note?: string;
}

export interface TrafficTelemetry {
  available: boolean;
  configured: boolean;
  monthly_visits: number | null;
  organic_share_pct: number | null;
  global_rank: number | null;
  country?: string | null;
  note?: string;
}

export interface WebsiteEvalResponse {
  url: string;
  domain: string;
  site_title: string;
  detected_niche: string;
  http_status: number;
  html_reachable: boolean;
  calibrated_authority_score: number;
  authority_tier: string;
  authority_source: string;
  domain_rating: number | null;
  domain_rating_source: string;
  monthly_traffic: number | null;
  monthly_traffic_source: string;
  spam_risk_score: number;
  indexed_pages_sitemap: number;
  sitemap_is_partial: boolean;
  has_sitemap: boolean;
  has_robots: boolean;
  has_hsts: boolean;
  has_schema_jsonld: boolean;
  is_reregistered: boolean;
  response_time_ms: number;
  fit_verdict: string;
  common_crawl: CommonCrawlTelemetry;
  wayback: WaybackTelemetry;
  rdap: RdapTelemetry;
  tranco: TrancoTelemetry;
  wikipedia: WikipediaTelemetry;
  dns: DnsTelemetry;
  open_pagerank: OpenPageRankTelemetry;
  traffic: TrafficTelemetry;
  publisher_requirements: TargetWebsiteRequirements;
  website_checks: WebsiteCheckItem[];
  telemetry_series: TelemetryPoint[];
}

export interface FeedbackRequest {
  prediction_id: number;
  is_helpful: boolean;
  correct_acceptance_label?: number | null;
  correct_tier_label?: number | null;
  comment?: string | null;
}

export interface StatsResponse {
  total_predictions: number;
  total_domains_evaluated?: number;
  acceptance_rate: number | null;
  mean_latency_ms: number | null;
  p95_latency_ms: number | null;
  feedback_count: number;
  helpful_rate: number | null;
  tier_distribution: Record<string, number>;
}

export interface DriftResponse {
  sample_size: number;
  psi: Record<string, number>;
  status_by_feature: Record<string, string>;
  drifted_features: string[];
  retrain_recommended: boolean;
  domain_sample_size?: number;
  domain_psi?: Record<string, number>;
  domain_status_by_feature?: Record<string, string>;
  domain_drifted_features?: string[];
  domain_retrain_recommended?: boolean;
}

export interface MetadataResponse {
  model_version: string;
  niches: string[];
  tier_labels: string[];
  acceptance_metrics: {
    test_accuracy?: number;
    test_f1_macro?: number;
    test_roc_auc?: number;
  };
  engagement_metrics: {
    test_accuracy?: number;
    test_f1_macro?: number;
    test_roc_auc?: number;
  };
  domain_model_metrics?: {
    mae?: number;
    rmse?: number;
    r2?: number;
    spearman_rho?: number;
  };
  domain_benchmark_count?: number;
  subgroup_fairness_audit: Array<{
    niche: string;
    support: number;
    accuracy: number;
    f1_macro: number;
    roc_auc: number | null;
  }>;
}

export interface ScrapePreviewResponse {
  url: string;
  title: string;
  body_text: string;
  h2_count: number;
  h3_count: number;
  internal_links: number;
  external_authority_links: number;
  meta_description_present: boolean;
  has_author_bio: boolean;
}
