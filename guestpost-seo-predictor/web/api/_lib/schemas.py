"""Pydantic request and response contracts for GuestPostIQ API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class TargetWebsiteRequirements(BaseModel):
    min_word_count: int = Field(default=850, ge=200, le=5000)
    max_promo_backlinks: int = Field(default=2, ge=0, le=10)
    min_h2_count: int = Field(default=3, ge=0, le=20)
    min_authority_links: int = Field(default=2, ge=0, le=20)
    min_flesch_score: float = Field(default=40.0, ge=0.0, le=100.0)
    max_keyword_density_pct: float = Field(default=2.8, ge=0.5, le=10.0)
    require_author_bio: bool = Field(default=True)
    require_meta_description: bool = Field(default=True)


class PredictRequest(BaseModel):
    title: str = Field(..., min_length=5, max_length=250)
    body_text: str = Field(..., min_length=50, max_length=40000)
    niche: str = Field(..., description="Content niche category")
    target_keyword: str = Field(default="", max_length=100)
    internal_links: int = Field(default=2, ge=0, le=50)
    external_authority_links: int = Field(default=3, ge=0, le=50)
    promotional_backlinks: int = Field(default=1, ge=0, le=30)
    has_author_bio: bool = Field(default=True)
    meta_description_present: bool = Field(default=True)
    target_website_domain: str | None = Field(default=None, max_length=200)
    target_requirements: TargetWebsiteRequirements | None = None


class SeoDiagnosticItem(BaseModel):
    metric: str
    value: str
    status: Literal["pass", "warning", "fail"]
    recommendation: str


class RequirementCheckItem(BaseModel):
    requirement: str
    target: str
    actual: str
    met: bool
    detail: str


class PredictResponse(BaseModel):
    prediction_id: int
    predicted_acceptance_label: int
    acceptance_status: Literal["ACCEPTED", "REVISION_NEEDED"]
    acceptance_probability: float
    confidence: float
    confidence_label: str
    is_close_call: bool
    readiness_score: int
    is_perfect: bool
    readiness_verdict: str
    requirement_checks: list[RequirementCheckItem]
    engagement_tier_label: int
    engagement_tier: Literal["Low", "Medium", "High"]
    engagement_probabilities: dict[str, float]
    extracted_features: dict[str, float | int | str]
    seo_diagnostics: list[SeoDiagnosticItem]
    model_version: str
    latency_ms: int


class FeedbackRequest(BaseModel):
    prediction_id: int
    is_helpful: bool
    correct_acceptance_label: int | None = Field(default=None, ge=0, le=1)
    correct_tier_label: int | None = Field(default=None, ge=0, le=2)
    comment: str | None = Field(default=None, max_length=500)


class ScrapePreviewRequest(BaseModel):
    url: str = Field(..., min_length=10, max_length=500)


class ScrapePreviewResponse(BaseModel):
    url: str
    title: str
    body_text: str
    h2_count: int
    h3_count: int
    internal_links: int
    external_authority_links: int
    meta_description_present: bool
    has_author_bio: bool


class WebsiteEvalRequest(BaseModel):
    url: str = Field(..., min_length=3, max_length=300)
    manual_ahrefs_dr: int | None = Field(default=None, ge=0, le=100)
    manual_semrush_as: int | None = Field(default=None, ge=0, le=100)
    manual_organic_traffic: int | None = Field(default=None, ge=0, le=1_000_000_000)


class WebsiteCheckItem(BaseModel):
    check: str
    value: str
    status: Literal["pass", "warning", "fail"]
    source: str
    detail: str


class TelemetryPoint(BaseModel):
    label: str
    value: float


class CommonCrawlTelemetry(BaseModel):
    available: bool
    index_id: str
    captures: int
    unique_urls: int
    subdomains: int
    ok_200_ratio: float
    note: str


class WaybackTelemetry(BaseModel):
    available: bool
    first_seen: str | None
    age_years: float | None
    captures_180d: int


class RdapTelemetry(BaseModel):
    available: bool
    registered_at: str | None
    age_years: float | None


class TrancoTelemetry(BaseModel):
    available: bool
    rank: int | None
    date: str | None


class WikipediaTelemetry(BaseModel):
    available: bool
    mentions: int


class DnsTelemetry(BaseModel):
    available: bool
    has_a: bool = False
    has_ns: bool = False
    has_mx: bool = False
    has_spf: bool = False
    has_dmarc: bool = False


class WebsiteEvalResponse(BaseModel):
    url: str
    domain: str
    site_title: str
    detected_niche: str
    http_status: int
    html_reachable: bool
    domain_authority: int
    domain_authority_source: str
    domain_rating: int
    domain_rating_source: str
    calibrated_authority_score: int
    authority_tier: str
    monthly_traffic: int
    traffic_low: int
    traffic_high: int
    monthly_traffic_source: str
    spam_risk_score: int
    indexed_pages_sitemap: int
    sitemap_is_partial: bool
    has_sitemap: bool
    has_robots: bool
    has_hsts: bool
    has_schema_jsonld: bool
    is_reregistered: bool
    response_time_ms: int
    fit_verdict: str
    common_crawl: CommonCrawlTelemetry
    wayback: WaybackTelemetry
    rdap: RdapTelemetry
    tranco: TrancoTelemetry
    wikipedia: WikipediaTelemetry
    dns: DnsTelemetry
    manual_ahrefs_dr: int | None = None
    manual_semrush_as: int | None = None
    manual_organic_traffic: int | None = None
    publisher_requirements: TargetWebsiteRequirements
    website_checks: list[WebsiteCheckItem]
    telemetry_series: list[TelemetryPoint]
