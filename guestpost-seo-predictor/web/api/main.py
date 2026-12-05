"""FastAPI serverless inference, logging, feedback, and PSI drift service."""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session

API_DIR = Path(__file__).resolve().parent
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import models  # noqa: E402
from database import Base, SessionLocal, engine, get_db  # noqa: E402
from diagnostics import (  # noqa: E402
    build_seo_diagnostics,
    compute_drift_report,
    evaluate_website_requirements,
)
from feature_extractor import (  # noqa: E402
    CATEGORICAL_FEATURE_COLUMNS,
    NICHES,
    NUMERIC_FEATURE_COLUMNS,
    extract_article_features,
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

MODEL_DIR = Path(os.getenv("MODEL_DIR", str(API_DIR / "model_files")))
TIER_NAMES = {0: "Low", 1: "Medium", 2: "High"}

acceptance_model: Any = None
engagement_model: Any = None
model_metadata: dict[str, Any] = {}
baseline_stats: dict[str, Any] = {}


def load_artifacts() -> None:
    """Load persisted .joblib pipelines, metadata, and PSI baseline once."""
    global acceptance_model, engagement_model, model_metadata, baseline_stats
    if acceptance_model is not None and engagement_model is not None:
        return

    acc_path = MODEL_DIR / "acceptance_pipeline.joblib"
    tier_path = MODEL_DIR / "engagement_pipeline.joblib"
    meta_path = MODEL_DIR / "model_metadata.json"
    base_path = MODEL_DIR / "baseline_stats.json"

    acceptance_model = joblib.load(acc_path)
    engagement_model = joblib.load(tier_path)
    with open(meta_path, encoding="utf-8") as f:
        model_metadata = json.load(f)
    with open(base_path, encoding="utf-8") as f:
        baseline_stats = json.load(f)

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        version_str = model_metadata.get("model_version", "gpq-1.0.0")
        existing = db.get(models.ModelVersion, version_str)
        if not existing:
            acc_m = model_metadata.get("acceptance_metrics", {})
            db.add(
                models.ModelVersion(
                    version=version_str,
                    test_accuracy=acc_m.get("test_accuracy"),
                    test_f1_macro=acc_m.get("test_f1_macro"),
                    test_roc_auc=acc_m.get("test_roc_auc"),
                    notes="Scikit-learn Pipelines (LogisticRegression + RandomForest) on Vercel Serverless",
                )
            )
            db.commit()
    finally:
        db.close()
    logger.info("Loaded GuestPostIQ model artifacts (%s)", model_metadata.get("model_version"))


def _ensure_loaded() -> None:
    if acceptance_model is None or engagement_model is None:
        load_artifacts()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    load_artifacts()
    yield


app = FastAPI(
    title="GuestPostIQ Prediction & SEO Quality API",
    version="1.0.0",
    description="Vercel Python Serverless FastAPI service for guest-post acceptance & engagement tier prediction.",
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
        "status": "ok" if acceptance_model is not None else "degraded",
        "service": "GuestPostIQ FastAPI Serverless",
        "model_loaded": acceptance_model is not None and engagement_model is not None,
        "model_version": model_metadata.get("model_version", "unknown"),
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
        "subgroup_fairness_audit": model_metadata.get("subgroup_fairness_audit", []),
    }


@router.get("/version")
def version() -> dict[str, Any]:
    _ensure_loaded()
    return {
        "model_version": model_metadata.get("model_version", "gpq-1.0.0"),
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
def evaluate_website_endpoint(req: WebsiteEvalRequest) -> WebsiteEvalResponse:
    try:
        report = evaluate_website(req.url)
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

    cols = ["combined_text", *NUMERIC_FEATURE_COLUMNS, *CATEGORICAL_FEATURE_COLUMNS]
    input_df = pd.DataFrame([{c: feats[c] for c in cols}])

    acc_proba_vec = acceptance_model.predict_proba(input_df)[0]
    acc_prob = float(acc_proba_vec[1])
    acc_label = int(acc_prob >= 0.5)
    acc_status = "ACCEPTED" if acc_label == 1 else "REVISION_NEEDED"
    confidence = acc_prob if acc_label == 1 else (1.0 - acc_prob)
    is_close_call = confidence < 0.65
    confidence_label = (
        "Close call — manual editorial review advised"
        if is_close_call
        else ("High confidence" if confidence >= 0.85 else "Fairly confident")
    )

    tier_proba_vec = engagement_model.predict_proba(input_df)[0]
    tier_label = int(np.argmax(tier_proba_vec))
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

    public_features = {k: v for k, v in feats.items() if k != "combined_text"}

    return PredictResponse(
        prediction_id=row.id,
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
    exists = db.get(models.Prediction, req.prediction_id)
    if not exists:
        raise HTTPException(status_code=404, detail="Unknown prediction_id")

    fb = models.Feedback(**req.model_dump())
    db.add(fb)
    db.commit()
    return {"status": "recorded", "prediction_id": req.prediction_id}


@router.get("/stats")
def stats(db: Session = Depends(get_db)) -> dict[str, Any]:
    _ensure_loaded()
    total = db.query(func.count(models.Prediction.id)).scalar() or 0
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
        r[0]
        for r in db.query(models.Prediction.latency_ms)
        .filter(models.Prediction.latency_ms.isnot(None))
        .all()
    ]
    p95_lat = float(np.percentile(latencies, 95)) if latencies else None

    return {
        "total_predictions": int(total),
        "acceptance_rate": round(float(accept_rate), 4) if accept_rate is not None else None,
        "mean_latency_ms": round(float(mean_lat), 2) if mean_lat is not None else None,
        "p95_latency_ms": round(p95_lat, 2) if p95_lat is not None else None,
        "feedback_count": int(rated),
        "helpful_rate": round(helpful / rated, 4) if rated else None,
        "tier_distribution": tier_distribution,
    }


@router.get("/drift")
def drift(db: Session = Depends(get_db)) -> dict[str, Any]:
    _ensure_loaded()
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
    return compute_drift_report(baseline_stats, live_records)


# Register both /api/* (for Vercel Python Serverless routing) and /* (for direct local calls)
app.include_router(router, prefix="/api")
app.include_router(router)
