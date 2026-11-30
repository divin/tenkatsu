"""Tests for the tenkatsu data models."""

import pytest
from pydantic import ValidationError

from tenkatsu.models import (
    MAX_INPUT_CHARS,
    CorrectedText,
    Correction,
    CorrectionCategory,
    CorrectionExplanation,
    ProofreadRequest,
    ProofreadResult,
)


def test_proofread_request_accepts_a_valid_minimal_request() -> None:
    """Verify a request with only text fills the defaults."""
    request = ProofreadRequest(text="Hello world")
    assert request.text == "Hello world"
    assert request.language == "auto"
    assert request.speech_register == "auto"
    assert request.explanation_language == "auto"


def test_proofread_request_accepts_explicit_settings() -> None:
    """Verify explicit language, register, and explanation choices are kept."""
    request = ProofreadRequest(
        text="Hallo Welt",
        language="German",
        speech_register="formal",
        explanation_language="English",
    )
    assert request.language == "German"
    assert request.speech_register == "formal"
    assert request.explanation_language == "English"


def test_proofread_request_rejects_empty_text() -> None:
    """Verify empty text fails validation."""
    try:
        ProofreadRequest(text="")
    except ValidationError:
        pass
    else:
        raise AssertionError("empty text should be rejected")


def test_proofread_request_rejects_text_over_the_cap() -> None:
    """Verify text past the character cap fails validation."""
    try:
        ProofreadRequest(text="a" * (MAX_INPUT_CHARS + 1))
    except ValidationError:
        pass
    else:
        raise AssertionError("over-cap text should be rejected")


def test_proofread_request_accepts_text_at_the_cap() -> None:
    """Verify text at exactly the cap is accepted."""
    request = ProofreadRequest(text="a" * MAX_INPUT_CHARS)
    assert len(request.text) == MAX_INPUT_CHARS


def test_proofread_request_rejects_unknown_register() -> None:
    """Verify an unknown register value fails validation."""
    try:
        ProofreadRequest(text="Hallo", speech_register="shouting")
    except ValidationError:
        pass
    else:
        raise AssertionError("unknown register should be rejected")


def test_correction_category_members() -> None:
    """Verify the fixed correction category set."""
    assert CorrectionCategory.SPELLING == "spelling"
    assert CorrectionCategory.GRAMMAR == "grammar"
    assert CorrectionCategory.PUNCTUATION == "punctuation"
    assert CorrectionCategory.STYLE == "style"
    assert CorrectionCategory.REGISTER == "register"


def test_correction_holds_snippets_and_explanation() -> None:
    """Verify a correction carries original, corrected, category, and explanation."""
    correction = Correction(
        original="kannst du",
        corrected="könnten Sie",
        category=CorrectionCategory.REGISTER,
        explanation="Formal address requires Sie.",
    )
    assert correction.original == "kannst du"
    assert correction.corrected == "könnten Sie"


def test_proofread_result_roundtrip() -> None:
    """Verify a result survives a JSON roundtrip unchanged."""
    result = ProofreadResult(
        detected_language="German",
        register_used="formal",
        corrected_text="Guten Tag, könnten Sie mir helfen?",
        corrections=[
            Correction(
                original="kannst du",
                corrected="könnten Sie",
                category=CorrectionCategory.REGISTER,
                explanation="Formal address requires Sie.",
            )
        ],
    )
    dumped = result.model_dump(mode="json")
    assert ProofreadResult.model_validate(dumped) == result


def test_corrected_text_carries_language_and_register() -> None:
    """Verify the first agent phase reports language and register."""
    corrected = CorrectedText(
        detected_language="German",
        register_used="informal",
        corrected_text="Hallo, wie geht's?",
    )
    assert corrected.corrected_text == "Hallo, wie geht's?"


def test_correction_explanation_requires_category_and_text() -> None:
    """Verify an explanation without category or text fails validation."""
    with pytest.raises(ValidationError):
        CorrectionExplanation(category=CorrectionCategory.STYLE, explanation="")
