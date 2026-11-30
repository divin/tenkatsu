"""Tests for the FastAPI app."""

from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from tenkatsu.app import create_app
from tenkatsu.models import Correction, CorrectionCategory, ProofreadResult


def make_result() -> ProofreadResult:
    """Return a small proofreading result for endpoint tests."""
    return ProofreadResult(
        detected_language="German",
        register_used="formal",
        corrected_text="Guten Tag, wie geht es Ihnen?",
        corrections=[
            Correction(
                original="gehts",
                corrected="geht es",
                category=CorrectionCategory.GRAMMAR,
                explanation="Written German spells out the verb form.",
            )
        ],
    )


async def fake_proofread(request: object) -> ProofreadResult:
    """Stand-in for the real proofreading dependency."""
    return make_result()


async def failing_proofread(request: object) -> ProofreadResult:
    """Stand-in that raises like an unconfigured real dependency."""
    raise RuntimeError("Proofreader config missing: LLM_URL")


def make_client(app: FastAPI) -> httpx.AsyncClient:
    """Build an async httpx client talking directly to the ASGI app."""
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


async def test_health_reports_ok() -> None:
    """Verify the health endpoint responds with ok."""
    app = create_app(proofread_dependency=fake_proofread)
    async with make_client(app) as client:
        response = await client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_proofread_returns_structured_result() -> None:
    """Verify the proofread endpoint returns the structured result."""
    app = create_app(proofread_dependency=fake_proofread)
    async with make_client(app) as client:
        response = await client.post(
            "/proofread",
            json={"text": "Hallo wie gehts", "speech_register": "formal"},
        )
    assert response.status_code == 200
    body = response.json()
    assert body["corrected_text"] == "Guten Tag, wie geht es Ihnen?"
    assert body["corrections"][0]["category"] == "grammar"


async def test_proofread_rejects_empty_text() -> None:
    """Verify the endpoint rejects empty text with a validation error."""
    app = create_app(proofread_dependency=fake_proofread)
    async with make_client(app) as client:
        response = await client.post("/proofread", json={"text": ""})
    assert response.status_code == 422


async def test_proofread_rejects_text_over_the_cap() -> None:
    """Verify the endpoint rejects text past the cap."""
    app = create_app(proofread_dependency=fake_proofread)
    async with make_client(app) as client:
        response = await client.post(
            "/proofread",
            json={"text": "a" * 2001},
        )
    assert response.status_code == 422


async def test_proofread_rejects_unknown_register() -> None:
    """Verify the endpoint rejects an unknown register."""
    app = create_app(proofread_dependency=fake_proofread)
    async with make_client(app) as client:
        response = await client.post(
            "/proofread",
            json={"text": "Hallo", "speech_register": "shouting"},
        )
    assert response.status_code == 422


async def test_proofread_maps_config_errors_to_service_unavailable() -> None:
    """Verify configuration errors surface as HTTP 503."""
    app = create_app(proofread_dependency=failing_proofread)
    async with make_client(app) as client:
        response = await client.post("/proofread", json={"text": "Hallo"})
    assert response.status_code == 503
    assert "LLM_URL" in response.json()["detail"]


async def test_static_site_is_served_from_the_build_directory(
    tmp_path: Path,
) -> None:
    """Verify the built Zola site is served at the root."""
    site_dir = tmp_path / "site"
    site_dir.mkdir()
    (site_dir / "index.html").write_text("<html><body>tenkatsu</body></html>")
    app = create_app(proofread_dependency=fake_proofread, site_dir=site_dir)
    async with make_client(app) as client:
        response = await client.get("/")
    assert response.status_code == 200
    assert "tenkatsu" in response.text


async def test_missing_static_site_reports_a_clear_error(tmp_path: Path) -> None:
    """Verify a missing site build yields 404 instead of a crash."""
    app = create_app(
        proofread_dependency=fake_proofread,
        site_dir=tmp_path / "does-not-exist",
    )
    async with make_client(app) as client:
        response = await client.get("/")
    assert response.status_code == 404


async def test_real_app_reports_unconfigured_llm_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify the real app reports a missing LLM config as HTTP 503."""
    monkeypatch.delenv("LLM_URL", raising=False)
    monkeypatch.delenv("LLM_MODEL_NAME", raising=False)
    app = create_app()
    async with make_client(app) as client:
        response = await client.post("/proofread", json={"text": "Hallo"})
    assert response.status_code == 503
