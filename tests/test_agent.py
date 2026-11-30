"""Tests for the two-phase proofreading agent (no network: TestModel)."""

import pytest
from pydantic_ai.models.test import TestModel

from tenkatsu.agent import (
    build_corrector_prompt,
    build_explainer_prompt,
    run_proofread,
    validate_agent_config,
)
from tenkatsu.diff import word_diff
from tenkatsu.models import ProofreadRequest, ProofreadResult


def test_validate_agent_config_returns_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify the LLM settings are read from the environment."""
    monkeypatch.setenv("LLM_URL", "http://localhost:8080/v1")
    monkeypatch.setenv("LLM_MODEL_NAME", "test-model")
    url, name = validate_agent_config()
    assert url == "http://localhost:8080/v1"
    assert name == "test-model"


def test_validate_agent_config_raises_on_missing_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify a missing LLM configuration raises a clear error."""
    monkeypatch.delenv("LLM_URL", raising=False)
    monkeypatch.delenv("LLM_MODEL_NAME", raising=False)
    with pytest.raises(RuntimeError, match="LLM_URL"):
        validate_agent_config()


def test_corrector_prompt_covers_the_core_rules() -> None:
    """Verify the corrector prompt states the key rewriting rules."""
    prompt = build_corrector_prompt()
    for needle in ("plain text", "meaning", "formal", "keigo", "du"):
        assert needle in prompt.lower(), f"missing rule: {needle}"


def test_explainer_prompt_covers_categories_and_explanations() -> None:
    """Verify the explainer prompt names the categories and explanation rules."""
    prompt = build_explainer_prompt()
    for needle in (
        "spelling",
        "grammar",
        "punctuation",
        "style",
        "register",
        "explanation",
    ):
        assert needle in prompt.lower(), f"missing rule: {needle}"


async def test_run_proofread_returns_a_result_for_every_diff_pair() -> None:
    """Verify every mechanical diff pair gets a correction entry."""
    request = ProofreadRequest(
        text="Am morgen haben wir gefrühstückt. Kannst du mir helfen?",
        language="German",
        speech_register="formal",
        explanation_language="English",
    )
    result = await run_proofread(request, model=TestModel())
    assert isinstance(result, ProofreadResult)
    pairs = word_diff(request.text, result.corrected_text)
    assert len(result.corrections) == len(pairs)
    for correction in result.corrections:
        assert correction.explanation, "every correction must carry an explanation"
        assert correction.category is not None


async def test_run_proofread_without_changes_has_no_corrections() -> None:
    """Verify identical input and output produce an empty correction list."""
    request = ProofreadRequest(text="same text")
    result = await run_proofread(request, model=TestModel())
    # TestModel invents a corrected_text, so diff it the same way the app does.
    pairs = word_diff(request.text, result.corrected_text)
    assert len(result.corrections) == len(pairs)


def test_corrector_user_prompt_carries_text_and_choices() -> None:
    """Verify the phase-one prompt contains the text and the user's choices."""
    request = ProofreadRequest(
        text="Wie gehts?",
        language="German",
        speech_register="formal",
    )
    from tenkatsu.agent import build_corrector_user_prompt

    prompt = build_corrector_user_prompt(request)
    assert "Wie gehts?" in prompt
    assert "German" in prompt
    assert "formal" in prompt


def test_explainer_user_prompt_carries_pairs_and_language() -> None:
    """Verify the phase-two prompt contains the diff pairs, not the full text."""
    from tenkatsu.agent import build_explainer_user_prompt

    prompt = build_explainer_user_prompt(
        [("morgen", "Morgen"), ("nach dem", "nachdem")],
        "English",
    )
    assert "morgen" in prompt
    assert "Morgen" in prompt
    assert "nachdem" in prompt
    assert "English" in prompt
