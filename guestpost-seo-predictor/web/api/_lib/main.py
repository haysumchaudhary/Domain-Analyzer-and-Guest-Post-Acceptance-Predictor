"""FastAPI serverless inference, open-telemetry domain evaluator, & PSI drift service."""

from __future__ import annotations

import json
import logging
import math
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session

LIB_DIR = Path(__file__).resolve().parent
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

import models  # noqa: E402
from database import Base, SessionLocal, engine, get_db  # noqa: E402
from diagnostics import (  # noqa: E402
    build_seo_diagnostics,
    compute_drift_report,
    evaluate_website_requirements,
)
from feature_extractor import NICHES, extract_article_features  # noqa: E402
from pure_inference import (  # noqa: E402
    PureAcceptanceModel,
    PureDomainAuthorityModel,
    PureEngagementModel,
)
from schemas import (  # noqa: E402
    FeedbackRequest,
    PredictRequest,
    PredictResponse,
    ScrapePreviewRequest,
    ScrapePreviewResponse,
    TargetWebsiteRequirements,
    WebsiteEvalRequest,
    WebsiteEvalResponse,
)
from scrape_corpus import scrape_article_url  # noqa: E402
from website_analyzer import evaluate_website  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("guestpostiq.api")

MODEL_DIR = Path(os.getenv("MODEL_DIR", str(LIB_DIR / "model_files")))
TIER_NAMES = {0: "Low", 1: "Medium", 2: "High"}

acceptance_model: PureAcceptanceModel | None = None
engagement_model: PureEngagementModel | None = None
domain_model: PureDomainAuthorityModel | None = None
model_metadata: dict[str, Any] = {}
baseline_stats: dict[str, Any] = {}
domain_model_metadata: dict[str, Any] = {}
domain_baseline_stats: dict[str, Any] = {}
_db_initialized = False
_load_errors: list[str] = []


def _init_db_safe() -> None:
    global _db_initialized
    if _db_initialized:
        return
    try:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            version_str = model_metadata.get("model_version", "gpq-1.0.0")
            if not db.get(models.ModelVersion, version_str):
                acc_m = model_metadata.get("acceptance_metrics", {})
                db.add(
                    models.ModelVersion(
                        version=version_str,
                        test_accuracy=acc_m.get("test_accuracy"),
                        test_f1_macro=acc_m.get("test_f1_macro"),
                        test_roc_auc=acc_m.get("test_roc_auc"),
                        notes="Zero-dep Pure JSON Models + Open-Telemetry Domain Evaluator",
                    )
                )
                db.commit()
        finally:
            db.close()
        _db_initialized = True
    except Exception as exc:
        logger.warning("Database initialization warning: %s", exc)


def load_artifacts() -> None:
    """Load persisted compact JSON models, metadata, and PSI baselines safely."""
    global acceptance_model, engagement_model, domain_model
    global model_metadata, baseline_stats, domain_model_metadata, domain_baseline_stats

    _load_errors.clear()

    if acceptance_model is None:
        p = MODEL_DIR / "acceptance_model.json"
        if p.exists():
            try:
                acceptance_model = PureAcceptanceModel.from_json(p)
            except Exception as exc:
                _load_errors.append(f"acceptance_model: {exc}")

    if engagement_model is None:
        p = MODEL_DIR / "engagement_model.json"
        if p.exists():
            try:
                engagement_model = PureEngagementModel.from_json(p)
            except Exception as exc:
                _load_errors.append(f"engagement_model: {exc}")

    if domain_model is None:
        p = MODEL_DIR / "domain_authority_model.json"
        if p.exists():
            try:
                domain_model = PureDomainAuthorityModel.from_json(p)
            except Exception as exc:
                _load_errors.append(f"domain_authority_model: {exc}")

    if not model_metadata:
        p = MODEL_DIR / "model_metadata.json"
        if p.exists():
            try:
                model_metadata = json.loads(p.read_text(encoding="utf-8"))
            except Exception as exc:
                _load_errors.append(f"model_metadata: {exc}")

    if not baseline_stats:
        p = MODEL_DIR / "baseline_stats.json"
        if p.exists():
            try:
                baseline_stats = json.loads(p.read_text(encoding="utf-8"))
            except Exception as exc:
                _load_errors.append(f"baseline_stats: {exc}")

    if not domain_model_metadata:
        p = MODEL_DIR / "domain_model_metadata.json"
        if p.exists():
            try:
                domain_model_metadata = json.loads(p.read_text(encoding="utf-8"))
            except Exception as exc:
                _load_errors.append(f"domain_model_metadata: {exc}")

    if not domain_baseline_stats:
        p = MODEL_DIR / "domain_baseline_stats.json"
        if p.exists():
            try:
                domain_baseline_stats = json.loads(p.read_text(encoding="utf-8"))
            except Exception as exc:
                _load_errors.append(f"domain_baseline_stats: {exc}")

    _init_db_safe()


def _ensure_loaded() -> None:
    if acceptance_model is None or engagement_model is None or domain_model is None:
        load_artifacts()


def _percentile_sorted(vals: list[float], pct: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    if len(s) == 1:
        return float(s[0])
    k = (len(s) - 1) * (pct / 100.0)
    lo = math.floor(k)
    hi = min(len(s) - 1, math.ceil(k))
    frac = k - lo
    return float(s[lo] * (1.0 - frac) + s[hi] * frac)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        load_artifacts()
    except Exception as exc:
        logger.warning("Startup load warning: %s", exc)
    yield


app = FastAPI(
    title="GuestPostIQ Open-Telemetry & Content Quality API",
    version="2.1.0",
    description="Zero-dependency Vercel Python Serverless FastAPI service for real open-telemetry domain evaluation and guest-post readiness screening.",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

allowed_origins = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
    if o.strip()
]
allow_origin_regex = os.getenv("ALLOWED_ORIGIN_REGEX", r"https://.*\.vercel\.app")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=allow_origin_regex,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

router = APIRouter()


@router.get("/health")
def health() -> dict[str, Any]:
    _ensure_loaded()
    return {
        "status": "ok" if (acceptance_model is not None and engagement_model is not None) else "degraded",
        "service": "GuestPostIQ FastAPI Serverless",
        "model_loaded": acceptance_model is not None and engagement_model is not None,
        "domain_model_loaded": domain_model is not None,
        "db_ready": _db_initialized,
        "model_version": model_metadata.get("model_version", "unknown"),
        "errors": _load_errors,
    }


@router.get("/metadata")
def metadata() -> dict[str, Any]:
    _ensure_loaded()
    return {
        "model_version": model_metadata.get("model_version", "gpq-1.0.0"),
        "niches": NICHES,
        "tier_labels": ["Low", "Medium", "High"],
        "acceptance_metrics": model_metadata.get("acceptance_metrics", {}),
        "engagement_metrics": model_metadata.get("engagement_metrics", {}),
        "domain_model_metrics": domain_model_metadata.get("test_metrics", {}),
        "domain_benchmark_count": domain_model_metadata.get("benchmark_domains_count", 0),
        "subgroup_fairness_audit": model_metadata.get("subgroup_fairness_audit", []),
    }


@router.get("/version")
def version() -> dict[str, Any]:
    _ensure_loaded()
    return {
        "model_version": model_metadata.get("model_version", "gpq-1.0.0"),
        "domain_model_version": domain_model_metadata.get("model_version", "gpq-domain-2.1.0"),
        "trained_at": model_metadata.get("trained_at"),
        "artefact_checksums": model_metadata.get("artefact_checksums", {}),
    }


@router.post("/scrape-preview", response_model=ScrapePreviewResponse)
def scrape_preview(req: ScrapePreviewRequest) -> ScrapePreviewResponse:
    try:
        scraped = scrape_article_url(req.url)
        return ScrapePreviewResponse(**scraped)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve)) from ve
    except Exception as exc:
        logger.warning("Scrape preview failed for %s: %s", req.url, exc)
        raise HTTPException(
            status_code=400, detail=f"Could not scrape URL: {exc}"
        ) from exc


@router.post("/evaluate-website", response_model=WebsiteEvalResponse)
def evaluate_website_endpoint(
    req: WebsiteEvalRequest, db: Session = Depends(get_db)
) -> WebsiteEvalResponse:
    _ensure_loaded()
    try:
        report = evaluate_website(
            req.url,
            domain_model=domain_model,
            manual_ahrefs_dr=req.manual_ahrefs_dr,
            manual_semrush_as=req.manual_semrush_as,
            manual_organic_traffic=req.manual_organic_traffic,
        )
        feats = report.pop("_features", {})
        try:
            _init_db_safe()
            dom_row = models.DomainEvaluation(
                domain=report["domain"],
                detected_niche=report["detected_niche"],
                calibrated_authority_score=report["domain_authority"],
                spam_risk_score=report["spam_risk_score"],
                cc_captures=int(feats.get("cc_captures", 0)),
                wb_180d_captures=int(feats.get("wb_180d_captures", 0)),
                effective_age_years=float(feats.get("effective_age_years", 0.0)),
                sitemap_url_count_log=float(feats.get("sitemap_url_count_log", 0.0)),
                outbound_link_ratio=float(feats.get("outbound_link_ratio", 0.0)),
                ttfb_ms=float(feats.get("ttfb_ms", 0.0)),
                tranco_rank=report["tranco"].get("rank"),
                open_pagerank=None,
            )
            db.add(dom_row)
            db.commit()
        except Exception as db_exc:
            db.rollback()
            logger.warning("Domain telemetry DB write skipped: %s", db_exc)
        return WebsiteEvalResponse(**report)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve)) from ve
    except Exception as exc:
        logger.warning("Website evaluation failed for %s: %s", req.url, exc)
        raise HTTPException(
            status_code=400, detail=f"Could not evaluate website: {exc}"
        ) from exc


@router.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest, db: Session = Depends(get_db)) -> PredictResponse:
    started = time.perf_counter()

    if req.niche not in NICHES:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown niche '{req.niche}'. Allowed niches: {NICHES}",
        )

    _ensure_loaded()
    if acceptance_model is None or engagement_model is None:
        raise HTTPException(
            status_code=503,
            detail="Model artifacts are still initializing or unavailable.",
        )

    feats = extract_article_features(
        title=req.title,
        body_text=req.body_text,
        niche=req.niche,
        target_keyword=req.target_keyword,
        internal_links=req.internal_links,
        external_authority_links=req.external_authority_links,
        promotional_backlinks=req.promotional_backlinks,
        has_author_bio=req.has_author_bio,
        meta_description_present=req.meta_description_present,
    )

    if feats["word_count"] < 15:
        raise HTTPException(
            status_code=400,
            detail="Article body must contain at least 15 words for reliable SEO scoring.",
        )

    _, acc_prob = acceptance_model.predict_proba_row(feats)
    acc_label = int(acc_prob >= 0.5)
    acc_status = "ACCEPTED" if acc_label == 1 else "REVISION_NEEDED"
    confidence = acc_prob if acc_label == 1 else (1.0 - acc_prob)
    is_close_call = confidence < 0.65
    confidence_label = (
        "Close call — manual editorial review advised"
        if is_close_call
        else ("High confidence" if confidence >= 0.85 else "Fairly confident")
    )

    tier_proba_vec = engagement_model.predict_proba_row(feats)
    tier_label = max(range(len(tier_proba_vec)), key=lambda i: tier_proba_vec[i])
    tier_name = TIER_NAMES[tier_label]
    tier_probs = {
        TIER_NAMES[i]: round(float(tier_proba_vec[i]), 4) for i in range(len(TIER_NAMES))
    }

    diagnostics = build_seo_diagnostics(feats)
    req_dict = (
        req.target_requirements.model_dump()
        if req.target_requirements is not None
        else TargetWebsiteRequirements().model_dump()
    )
    readiness_score, is_perfect, readiness_verdict, requirement_checks = (
        evaluate_website_requirements(feats, req_dict, acc_prob)
    )
    latency_ms = int((time.perf_counter() - started) * 1000)
    version_str = model_metadata.get("model_version", "gpq-1.0.0")

    prediction_id = 0
    try:
        _init_db_safe()
        row = models.Prediction(
            title=req.title[:250],
            niche=req.niche,
            target_keyword=req.target_keyword[:100] if req.target_keyword else "",
            word_count=int(feats["word_count"]),
            h2_count=int(feats["h2_count"]),
            h3_count=int(feats["h3_count"]),
            internal_links=int(feats["internal_links"]),
            external_authority_links=int(feats["external_authority_links"]),
            promotional_backlinks=int(feats["promotional_backlinks"]),
            keyword_density_pct=float(feats["keyword_density_pct"]),
            flesch_reading_ease=float(feats["flesch_reading_ease"]),
            sentiment_subjectivity=float(feats["sentiment_subjectivity"]),
            has_author_bio=bool(req.has_author_bio),
            meta_description_present=bool(req.meta_description_present),
            predicted_acceptance=acc_label,
            acceptance_probability=round(acc_prob, 4),
            confidence=round(confidence, 4),
            predicted_tier=tier_label,
            model_version=version_str,
            latency_ms=latency_ms,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        prediction_id = int(row.id)
    except Exception as db_exc:
        db.rollback()
        logger.warning("Prediction DB write skipped: %s", db_exc)

    public_features = {k: v for k, v in feats.items() if k != "combined_text"}

    return PredictResponse(
        prediction_id=prediction_id,
        predicted_acceptance_label=acc_label,
        acceptance_status=acc_status,
        acceptance_probability=round(acc_prob, 4),
        confidence=round(confidence, 4),
        confidence_label=confidence_label,
        is_close_call=is_close_call,
        readiness_score=readiness_score,
        is_perfect=is_perfect,
        readiness_verdict=readiness_verdict,
        requirement_checks=requirement_checks,
        engagement_tier_label=tier_label,
        engagement_tier=tier_name,
        engagement_probabilities=tier_probs,
        extracted_features=public_features,
        seo_diagnostics=diagnostics,
        model_version=version_str,
        latency_ms=latency_ms,
    )


@router.post("/feedback", status_code=201)
def submit_feedback(
    req: FeedbackRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    _ensure_loaded()
    try:
        exists = db.get(models.Prediction, req.prediction_id)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    if not exists:
        raise HTTPException(status_code=404, detail="Unknown prediction_id")

    fb = models.Feedback(**req.model_dump())
    db.add(fb)
    db.commit()
    return {"status": "recorded", "prediction_id": req.prediction_id}


@router.get("/stats")
def stats(db: Session = Depends(get_db)) -> dict[str, Any]:
    _ensure_loaded()
    try:
        total = db.query(func.count(models.Prediction.id)).scalar() or 0
        total_domains = db.query(func.count(models.DomainEvaluation.id)).scalar() or 0
        accept_rate = db.query(func.avg(models.Prediction.predicted_acceptance)).scalar()
        mean_lat = db.query(func.avg(models.Prediction.latency_ms)).scalar()
        rated = db.query(func.count(models.Feedback.id)).scalar() or 0
        helpful = (
            db.query(func.count(models.Feedback.id))
            .filter(models.Feedback.is_helpful.is_(True))
            .scalar()
            or 0
        )
        tier_rows = (
            db.query(models.Prediction.predicted_tier, func.count(models.Prediction.id))
            .group_by(models.Prediction.predicted_tier)
            .all()
        )
        tier_distribution = {TIER_NAMES.get(t, str(t)): int(c) for t, c in tier_rows}
        latencies = [
            float(r[0])
            for r in db.query(models.Prediction.latency_ms)
            .filter(models.Prediction.latency_ms.isnot(None))
            .all()
        ]
        p95_lat = _percentile_sorted(latencies, 95.0) if latencies else None
        return {
            "total_predictions": int(total),
            "total_domains_evaluated": int(total_domains),
            "acceptance_rate": round(float(accept_rate), 4) if accept_rate is not None else None,
            "mean_latency_ms": round(float(mean_lat), 2) if mean_lat is not None else None,
            "p95_latency_ms": round(p95_lat, 2) if p95_lat is not None else None,
            "feedback_count": int(rated),
            "helpful_rate": round(helpful / rated, 4) if rated else None,
            "tier_distribution": tier_distribution,
        }
    except Exception as exc:
        logger.warning("Stats query fallback: %s", exc)
        return {
            "total_predictions": 0,
            "total_domains_evaluated": 0,
            "acceptance_rate": None,
            "mean_latency_ms": None,
            "p95_latency_ms": None,
            "feedback_count": 0,
            "helpful_rate": None,
            "tier_distribution": {},
        }


@router.get("/drift")
def drift(db: Session = Depends(get_db)) -> dict[str, Any]:
    _ensure_loaded()
    live_records: list[dict[str, float]] = []
    dom_live: list[dict[str, float]] = []
    try:
        rows = (
            db.query(models.Prediction)
            .order_by(models.Prediction.created_at.desc())
            .limit(500)
            .all()
        )
        live_records = [
            {
                "word_count": r.word_count,
                "flesch_reading_ease": r.flesch_reading_ease,
                "promotional_backlinks": r.promotional_backlinks,
                "keyword_density_pct": r.keyword_density_pct,
                "sentiment_subjectivity": r.sentiment_subjectivity,
                "h2_count": r.h2_count,
            }
            for r in rows
        ]
        dom_rows = (
            db.query(models.DomainEvaluation)
            .order_by(models.DomainEvaluation.created_at.desc())
            .limit(500)
            .all()
        )
        dom_live = [
            {
                "wb_180d_captures": r.wb_180d_captures,
                "cc_captures": r.cc_captures,
                "effective_age_years": r.effective_age_years,
                "sitemap_url_count_log": r.sitemap_url_count_log,
                "outbound_link_ratio": r.outbound_link_ratio,
                "ttfb_ms": r.ttfb_ms,
            }
            for r in dom_rows
        ]
    except Exception as exc:
        logger.warning("Drift query fallback: %s", exc)

    article_drift = compute_drift_report(baseline_stats, live_records)
    dom_drift = (
        compute_drift_report(domain_baseline_stats, dom_live)
        if domain_baseline_stats
        else {
            "sample_size": len(dom_live),
            "psi": {},
            "status_by_feature": {},
            "drifted_features": [],
            "retrain_recommended": False,
        }
    )

    return {
        **article_drift,
        "domain_sample_size": dom_drift["sample_size"],
        "domain_psi": dom_drift["psi"],
        "domain_status_by_feature": dom_drift["status_by_feature"],
        "domain_drifted_features": dom_drift["drifted_features"],
        "domain_retrain_recommended": dom_drift["retrain_recommended"],
    }


app.include_router(router, prefix="/api")
app.include_router(router)
