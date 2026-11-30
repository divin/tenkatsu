"""Data models shared by the agent and the FastAPI app."""

from enum import StrEnum

from pydantic import BaseModel, Field

MAX_INPUT_CHARS = 2000
"""Soft cap on proofreading input; keeps local-LLM latency predictable."""


class Register(StrEnum):
    """Speech register the proofreader should use."""

    AUTO = "auto"
    INFORMAL = "informal"
    NEUTRAL = "neutral"
    FORMAL = "formal"


class CorrectionCategory(StrEnum):
    """Fixed category set used to tag every correction."""

    SPELLING = "spelling"
    GRAMMAR = "grammar"
    PUNCTUATION = "punctuation"
    STYLE = "style"
    REGISTER = "register"


class ProofreadRequest(BaseModel):
    """A proofreading request from the web UI.

    Attributes
    ----------
    text : str
        Plain text to proofread; 1 to MAX_INPUT_CHARS characters.
    language : str
        Language of the text, or "auto" to let the model detect it.
    register : Register
        Target speech register, or "auto" to keep the input's register.
    explanation_language : str
        Language for the correction explanations, or "auto" to match
        the text's language.
    """

    text: str = Field(min_length=1, max_length=MAX_INPUT_CHARS)
    language: str = "auto"
    speech_register: Register = Register.AUTO
    explanation_language: str = "auto"


class Correction(BaseModel):
    """One change made to the text, with a short explanation.

    Attributes
    ----------
    original : str
        The snippet as it appeared in the input.
    corrected : str
        The snippet as it appears in the corrected text.
    category : CorrectionCategory
        What kind of change this is.
    explanation : str
        Why the change was made, written in the requested explanation
        language.
    """

    original: str
    corrected: str
    category: CorrectionCategory
    explanation: str = Field(min_length=1)


class CorrectedText(BaseModel):
    """Output of the first agent phase: the rewritten text.

    Attributes
    ----------
    detected_language : str
        Human-readable name of the language the text was written in.
    register_used : str
        Speech register applied to the corrected text (e.g. "formal").
    corrected_text : str
        The full corrected text, ready to copy.
    """

    detected_language: str
    register_used: str
    corrected_text: str


class CorrectionExplanation(BaseModel):
    """Output of the second agent phase: one explanation per diff pair.

    Attributes
    ----------
    category : CorrectionCategory
        What kind of change this is.
    explanation : str
        Why the change was made, written in the requested explanation
        language.
    """

    category: CorrectionCategory
    explanation: str = Field(min_length=1)


class ProofreadResult(BaseModel):
    """Structured proofreading output returned to the web UI.

    Attributes
    ----------
    detected_language : str
        Human-readable name of the language the text was written in.
    register_used : str
        Speech register applied to the corrected text (e.g. "formal").
    corrected_text : str
        The full corrected text, ready to copy.
    corrections : list of Correction
        Every change, in the order it appears in the text.
    """

    detected_language: str
    register_used: str
    corrected_text: str
    corrections: list[Correction]
