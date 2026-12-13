"""Automated FastAPI serverless test suite for web/api/index.py (zero heavy runtime deps)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

API_ROOT = Path(__file__).resolve().parent.parent
LIB_ROOT = API_ROOT / "_lib"
for p in (str(API_ROOT), str(LIB_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

TEST_DB = API_ROOT / "_tests" / "test_serverless.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["MODEL_DIR"] = str(LIB_ROOT / "model_files")

from database import engine  # noqa: E402
from index import app  # noqa: E402


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except OSError:
            pass


VALID_PITCH = {
    "title": "7 Proven Vector Database Frameworks for RAG Latency Optimization",
    "body_text": (
        "## Understanding Vector Indexing Trade-offs\n\n"
        "In our 2025 benchmark of vector database deployments, engineering teams implementing "
        "RAG latency optimization reduced P95 retrieval times by 38%. According to the Stanford AI "
        "Index 2025, production teams that pair HNSW tuning with metadata pre-filtering achieve "
        "stronger recall under strict latency budgets.\n\n"
        "## Measuring Recall vs. Memory Footprint\n\n"
        "Start by auditing baseline query latency before adjusting quantization settings. Field data "
        "shows that incremental validation prevents costly accuracy regressions while keeping cluster "
        "costs predictable across high-throughput workloads."
    ),
    "niche": "Technology & AI",
    "target_keyword": "vector database",
    "internal_links": 3,
    "external_authority_links": 4,
    "promotional_backlinks": 1,
    "has_author_bio": True,
    "meta_description_present": True,
}


def test_api_prefix_and_root_health(client: TestClient) -> None:
    for path in ["/api/health", "/health"]:
        res = client.get(path)
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["model_loaded"] is True
        assert body["domain_model_loaded"] is True


def test_api_metadata_and_version(client: TestClient) -> None:
    meta = client.get("/api/metadata")
    assert meta.status_code == 200
    data = meta.json()
    assert "Technology & AI" in data["niches"]
    assert data["tier_labels"] == ["Low", "Medium", "High"]

    ver = client.get("/api/version")
    assert ver.status_code == 200
    assert "acceptance_pipeline.joblib" in ver.json()["artefact_checksums"]


def test_api_predict_and_feedback_loop(client: TestClient) -> None:
    res = client.post("/api/predict", json=VALID_PITCH)
    assert res.status_code == 200
    body = res.json()
    assert body["acceptance_status"] in {"ACCEPTED", "REVISION_NEEDED"}
    assert 0.0 <= body["acceptance_probability"] <= 1.0
    assert 0 <= body["readiness_score"] <= 100
    assert isinstance(body["is_perfect"], bool)
    assert len(body["requirement_checks"]) == 6
    assert body["engagement_tier"] in {"Low", "Medium", "High"}
    assert len(body["seo_diagnostics"]) >= 5
    pred_id = body["prediction_id"]

    fb_res = client.post(
        "/api/feedback",
        json={
            "prediction_id": pred_id,
            "is_helpful": True,
            "correct_acceptance_label": 1,
            "comment": "Editorial team confirmed acceptance.",
        },
    )
    assert fb_res.status_code == 201
    assert fb_res.json()["status"] == "recorded"

    missing_fb = client.post(
        "/api/feedback",
        json={"prediction_id": 999999, "is_helpful": False},
    )
    assert missing_fb.status_code == 404


def test_api_evaluate_website_open_telemetry(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import open_telemetry

    sample_html = (
        "<html><head><title>SaaS Engineering & AI Blog</title>"
        '<meta name="description" content="Engineering articles and developer guides">'
        '<script type="application/ld+json">{}</script>'
        '<link rel="canonical" href="https://example.com/" />'
        "</head><body><h1>Engineering</h1><h2>Guides</h2>"
        '<a href="/write-for-us">Write for us</a><a href="/blog">Blog</a>'
        "<p>Comprehensive tutorials on cloud architecture, APIs, and AI software engineering.</p>"
        "</body></html>"
    )

    def fake_http_get(
        url: str,
        timeout: float = 3.2,
        max_bytes: int = 350_000,
        headers: dict[str, str] | None = None,
    ):
        if "robots.txt" in url:
            return 200, {}, "User-agent: *\nSitemap: https://example.com/sitemap_index.xml\n", 15.0
        if "sitemap_index.xml" in url:
            return (
                200,
                {},
                "<sitemapindex><sitemap><loc>https://example.com/post-sitemap.xml</loc></sitemap>"
                "<sitemap><loc>https://example.com/page-sitemap.xml</loc></sitemap></sitemapindex>",
                20.0,
            )
        if "post-sitemap.xml" in url:
            return (
                200,
                {},
                "<urlset><url><loc>https://example.com/a</loc></url><url><loc>https://example.com/b</loc></url></urlset>",
                18.0,
            )
        if "page-sitemap.xml" in url:
            return (
                200,
                {},
                "<urlset><url><loc>https://example.com/about</loc></url></urlset>",
                18.0,
            )
        if "collinfo.json" in url:
            return (
                200,
                {},
                '[{"id":"CC-MAIN-2026-47"}]',
                18.0,
            )
        if "commoncrawl.org" in url:
            ndjson = (
                '{"url": "https://example.com/", "status": "200"}\n'
                '{"url": "https://example.com/blog", "status": "200"}\n'
                '{"url": "https://docs.example.com/", "status": "200"}\n'
            )
            return 200, {}, ndjson, 45.0
        if "web.archive.org" in url:
            if "limit=1" in url:
                return 200, {}, '[["timestamp"],["20080115120000"]]', 30.0
            return 200, {}, '[["timestamp"],["20261201000000"],["20261205000000"]]', 28.0
        if "rdap" in url:
            return (
                200,
                {},
                '{"events":[{"eventAction":"registration","eventDate":"2008-01-10T00:00:00Z"}]}',
                20.0,
            )
        if "tranco-list.eu" in url:
            return 200, {}, '{"ranks":[{"rank":14500,"date":"2026-12-10"}]}', 18.0
        if "wikipedia.org" in url:
            return 200, {}, '{"query":{"searchinfo":{"totalhits":12}}}', 22.0
        if "cloudflare-dns.com" in url:
            if "type=MX" in url:
                return 200, {}, '{"Answer":[{"data":"10 mail.example.com."}]}', 15.0
            if "type=TXT" in url and "_dmarc." in url:
                return 200, {}, '{"Answer":[{"data":"\\"v=DMARC1; p=reject\\""}]}', 15.0
            if "type=TXT" in url:
                return 200, {}, '{"Answer":[{"data":"\\"v=spf1 include:_spf.google.com ~all\\""}]}', 15.0
            return 200, {}, '{"Answer":[{"data":"93.184.216.34"}]}', 15.0
        return 200, {"strict-transport-security": "max-age=31536000"}, sample_html, 120.0

    monkeypatch.setattr(open_telemetry, "_http_get", fake_http_get)
    res = client.post("/api/evaluate-website", json={"url": "example.com"})
    assert res.status_code == 200
    body = res.json()
    assert body["domain"] == "example.com"
    assert 0 <= body["domain_authority"] <= 100
    assert 0 <= body["domain_rating"] <= 100
    assert body["calibrated_authority_score"] == body["domain_authority"]
    assert body["monthly_traffic"] > 0
    assert body["traffic_low"] < body["monthly_traffic"] < body["traffic_high"]
    assert body["domain_authority_source"]
    assert "Tranco Rank" in body["domain_rating_source"]
    assert "Tranco Rank" in body["monthly_traffic_source"]
    # Exact sum of child sitemaps: 2 + 1 = 3 (no fake multipliers!)
    assert body["indexed_pages_sitemap"] == 3
    assert body["sitemap_is_partial"] is False
    assert body["common_crawl"]["captures"] == 3
    assert body["wayback"]["captures_180d"] == 2
    assert body["rdap"]["available"] is True
    assert body["tranco"]["rank"] == 14500
    assert body["wikipedia"]["mentions"] == 12
    assert body["dns"]["has_mx"] is True
    assert body["dns"]["has_spf"] is True
    assert body["dns"]["has_dmarc"] is True
    assert body["is_reregistered"] is False
    assert 0 <= body["spam_risk_score"] <= 100
    assert body["publisher_requirements"]["min_word_count"] >= 600
    assert len(body["website_checks"]) == 6
    assert all("source" in chk for chk in body["website_checks"])

    # Optional manual override check
    ov_res = client.post(
        "/api/evaluate-website",
        json={
            "url": "example.com",
            "manual_ahrefs_dr": 72,
            "manual_semrush_as": 68,
            "manual_organic_traffic": 185000,
        },
    )
    assert ov_res.status_code == 200
    ov_body = ov_res.json()
    assert ov_body["domain_authority"] == 68
    assert ov_body["domain_rating"] == 70
    assert ov_body["monthly_traffic"] == 185000
    assert "Editor Verified Input" in ov_body["domain_rating_source"]
    assert "Editor Verified Input" in ov_body["monthly_traffic_source"]

    bad_res = client.post("/api/evaluate-website", json={"url": "invalidhost"})
    assert bad_res.status_code == 400


def test_api_predict_validation_errors(client: TestClient) -> None:
    res_422 = client.post("/api/predict", json={"title": "Short"})
    assert res_422.status_code == 422

    res_400 = client.post(
        "/api/predict", json={**VALID_PITCH, "niche": "Unknown Niche"}
    )
    assert res_400.status_code == 400


def test_api_stats_and_drift(client: TestClient) -> None:
    stats_res = client.get("/api/stats")
    assert stats_res.status_code == 200
    assert stats_res.json()["total_predictions"] >= 1
    assert stats_res.json()["total_domains_evaluated"] >= 1

    drift_res = client.get("/api/drift")
    assert drift_res.status_code == 200
    drift = drift_res.json()
    assert "psi" in drift
    assert "domain_psi" in drift
    assert "wb_180d_captures" in drift["domain_psi"]
    assert isinstance(drift["domain_retrain_recommended"], bool)
