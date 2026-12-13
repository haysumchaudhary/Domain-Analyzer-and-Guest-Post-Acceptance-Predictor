"""SQLAlchemy ORM models for GuestPostIQ prediction, domain evaluation, & feedback."""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import relationship

_API_DIR = str(Path(__file__).resolve().parent)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from database import Base  # noqa: E402


class ModelVersion(Base):
    __tablename__ = "model_versions"

    version = Column(String, primary_key=True)
    trained_at = Column(DateTime(timezone=True), server_default=func.now())
    test_accuracy = Column(Float, nullable=True)
    test_f1_macro = Column(Float, nullable=True)
    test_roc_auc = Column(Float, nullable=True)
    notes = Column(String, nullable=True)


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    title = Column(String, nullable=False)
    niche = Column(String, nullable=False, index=True)
    target_keyword = Column(String, nullable=True)
    word_count = Column(Integer, nullable=False)
    h2_count = Column(Integer, nullable=False)
    h3_count = Column(Integer, nullable=False)
    internal_links = Column(Integer, nullable=False)
    external_authority_links = Column(Integer, nullable=False)
    promotional_backlinks = Column(Integer, nullable=False)
    keyword_density_pct = Column(Float, nullable=False)
    flesch_reading_ease = Column(Float, nullable=False)
    sentiment_subjectivity = Column(Float, nullable=False)
    has_author_bio = Column(Boolean, nullable=False)
    meta_description_present = Column(Boolean, nullable=False)

    predicted_acceptance = Column(Integer, nullable=False)
    acceptance_probability = Column(Float, nullable=False)
    confidence = Column(Float, nullable=False)
    predicted_tier = Column(Integer, nullable=False)
    model_version = Column(String, ForeignKey("model_versions.version"), index=True)
    latency_ms = Column(Integer, nullable=True)

    feedback = relationship(
        "Feedback", back_populates="prediction", cascade="all, delete-orphan"
    )


class Feedback(Base):
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, index=True)
    prediction_id = Column(
        Integer, ForeignKey("predictions.id"), nullable=False, index=True
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    is_helpful = Column(Boolean, nullable=False)
    correct_acceptance_label = Column(Integer, nullable=True)
    correct_tier_label = Column(Integer, nullable=True)
    comment = Column(String, nullable=True)

    prediction = relationship("Prediction", back_populates="feedback")


class DomainEvaluation(Base):
    __tablename__ = "domain_evaluations"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    domain = Column(String, nullable=False, index=True)
    detected_niche = Column(String, nullable=False)
    calibrated_authority_score = Column(Integer, nullable=False)
    spam_risk_score = Column(Integer, nullable=False)
    cc_captures = Column(Integer, nullable=False)
    wb_180d_captures = Column(Integer, nullable=False)
    effective_age_years = Column(Float, nullable=False)
    sitemap_url_count_log = Column(Float, nullable=False)
    outbound_link_ratio = Column(Float, nullable=False)
    ttfb_ms = Column(Float, nullable=False)
    tranco_rank = Column(Integer, nullable=True)
    open_pagerank = Column(Float, nullable=True)
