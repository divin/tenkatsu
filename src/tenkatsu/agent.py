"""Two-phase Pydantic AI proofreading against a local OpenAI-compatible LLM.

Phase one rewrites the text (structured: corrected text, language, register).
Phase two classifies and explains the diff pairs computed mechanically from
the two texts, so every change is guaranteed to be reported. Each phase keeps
a small context: the full text only appears in phase one, the snippets only
in phase two.
"""

import os

from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from tenkatsu import settings  # noqa: F401  (loads .env on import)
from tenkatsu.diff import word_diff
from tenkatsu.models import (
    CorrectedText,
    Correction,
    CorrectionCategory,
    CorrectionExplanation,
    ProofreadRequest,
    ProofreadResult,
)

MAX_EXPLANATION_ATTEMPTS = 2
"""How often to re-ask the explainer when its list length does not match."""


class CorrectorPrompt(BaseModel):
    """Not used at runtime; kept for clarity of the two-phase structure."""


def build_corrector_prompt() -> str:
    """Return the phase-one system prompt for rewriting the text.

    Returns
    -------
    str
        The prompt describing output rules and register handling.
    """
    return """\
You are a careful multilanguage proofreader. Rewrite the user's text so it \
is correct and well phrased.

Most important rule: make as few changes as possible. If a sentence is \
already correct, copy it unchanged. Fixing something that was right is \
the worst mistake you can make — worse than missing a real error.

Rules:
- The input is plain text: preserve line breaks, never add markdown or markup.
- Correct only what is wrong or clearly suboptimal; keep the author's voice.
- When in doubt, leave it as written. Do not rewrite correct text into a \
variant you merely prefer (stylistic taste is not an error).
- Never change the meaning, never add or remove information.
- Spelling, grammar, punctuation, word choice, and politeness are in scope.
- Natural phrasing beats literal word-by-word correction.
- Proper nouns, product names, brand names, technical terms, loanwords, and \
unusual personal or place names are usually spelled correctly by the author. \
Only change them when you are certain they are wrong, never to make them \
look more standard.
- Do not normalize spelling variants the author may have chosen on purpose \
(e.g. regional variants, older orthography) and do not convert contractions, \
casual spellings, or intentional emphasis into formal forms.
- Output only the fields asked for; the corrected text must be complete, not \
an excerpt.

Register (formality):
- If the requested register is "auto", detect and keep the register the input \
already uses.
- If the requested register is "formal", use the language's formal address: \
German Sie (never du), Japanese keigo, French vous, Spanish usted, and so on.
- If the requested register is "informal", use the language's casual register: \
German du, Japanese plain form, and so on.
- "neutral" means polite but neither distinctly formal nor casual."""


def build_explainer_prompt() -> str:
    """Return the phase-two system prompt for explaining diff pairs.

    Returns
    -------
    str
        The prompt describing categories and explanation rules.
    """
    return """\
You explain proofreading changes. You receive numbered change pairs: the \
original snippet and the corrected snippet. For each pair, report the \
category and a short explanation.

Categories (exactly one per pair):
- spelling: misspellings and typos, including capitalization rules
- grammar: grammar and conjugation errors
- punctuation: punctuation and spacing
- style: word choice and phrasing
- register: politeness and formality (du/Sie, keigo, ...)

Explanation rules:
- Write each explanation in the requested explanation language, or in the \
language of the snippets when "auto" is requested.
- Keep explanations short (one or two sentences) and name the underlying \
rule so the user can study it.
- Return exactly one explanation per input pair, in the same order. \
Do not skip or merge pairs."""


def validate_agent_config() -> tuple[str, str]:
    """Validate and return the LLM settings for the proofreading agents.

    Returns
    -------
    tuple of str
        The OpenAI-compatible base URL and the model name.

    Raises
    ------
    RuntimeError
        If LLM_URL or LLM_MODEL_NAME is not configured.
    """
    llm_url = os.environ.get("LLM_URL", "")
    llm_model_name = os.environ.get("LLM_MODEL_NAME", "")
    missing = [
        name
        for name, value in (("LLM_URL", llm_url), ("LLM_MODEL_NAME", llm_model_name))
        if not value
    ]
    if missing:
        raise RuntimeError("Proofreader config missing: " + ", ".join(missing))
    return llm_url, llm_model_name


_corrector: Agent[None, CorrectedText] | None = None
_explainer: Agent[None, list[CorrectionExplanation]] | None = None


def _make_model(model_url: str, model_name: str) -> OpenAIChatModel:
    """Build the OpenAI-compatible chat model.

    Parameters
    ----------
    model_url : str
        The OpenAI-compatible base URL.
    model_name : str
        The model name to request.

    Returns
    -------
    OpenAIChatModel
        The configured model.
    """
    return OpenAIChatModel(
        model_name,
        provider=OpenAIProvider(base_url=model_url),
    )


def _get_corrector() -> Agent[None, CorrectedText]:
    """Create the phase-one agent on first use and return the cached instance.

    Returns
    -------
    Agent
        Agent that rewrites the text and reports language and register.

    Raises
    ------
    RuntimeError
        If the LLM URL or model name is not configured.
    """
    global _corrector

    if _corrector is not None:
        return _corrector

    model_url, model_name = validate_agent_config()
    _corrector = Agent(
        _make_model(model_url, model_name),
        output_type=CorrectedText,
        system_prompt=build_corrector_prompt(),
    )
    return _corrector


def _get_explainer() -> Agent[None, list[CorrectionExplanation]]:
    """Create the phase-two agent on first use and return the cached instance.

    Returns
    -------
    Agent
        Agent that classifies and explains diff pairs.

    Raises
    ------
    RuntimeError
        If the LLM URL or model name is not configured.
    """
    global _explainer

    if _explainer is not None:
        return _explainer

    model_url, model_name = validate_agent_config()
    _explainer = Agent(
        _make_model(model_url, model_name),
        output_type=list[CorrectionExplanation],
        system_prompt=build_explainer_prompt(),
    )
    return _explainer


def build_corrector_user_prompt(request: ProofreadRequest) -> str:
    """Render a proofreading request as the phase-one user prompt.

    Parameters
    ----------
    request : ProofreadRequest
        The request holding the text and the user's choices.

    Returns
    -------
    str
        The prompt text sent to the model.
    """
    return f"""\
Proofread the following text.

Text:
{request.text}

Language: {request.language}
Register: {request.speech_register}"""


def build_explainer_user_prompt(
    pairs: list[tuple[str, str]],
    explanation_language: str,
) -> str:
    """Render the diff pairs as the phase-two user prompt.

    Parameters
    ----------
    pairs : list of tuple of str
        ``(original_snippet, corrected_snippet)`` pairs from the diff.
    explanation_language : str
        Language the explanations should be written in, or "auto".

    Returns
    -------
    str
        The prompt text sent to the model. Contains only the snippets,
        never the full texts, so the context stays small.
    """
    lines = []
    for number, (original, corrected) in enumerate(pairs, start=1):
        lines.append(f"{number}. original: {original!r} -> corrected: {corrected!r}")
    numbered_pairs = "\n".join(lines)
    return f"""\
Explain the following proofreading changes.

Changes:
{numbered_pairs}

Explanation language: {explanation_language}"""


async def explain_pairs(
    pairs: list[tuple[str, str]],
    explanation_language: str,
    model: Model | None = None,
) -> list[CorrectionExplanation]:
    """Classify and explain diff pairs, retrying if the count mismatches.

    Parameters
    ----------
    pairs : list of tuple of str
        ``(original_snippet, corrected_snippet)`` pairs from the diff.
    explanation_language : str
        Language the explanations should be written in, or "auto".
    model : Model or None
        Override for the configured LLM model; used by tests.

    Returns
    -------
    list of CorrectionExplanation
        Exactly one explanation per pair, in order.
    """
    if not pairs:
        return []

    if model is not None:
        agent = Agent(
            model,
            output_type=list[CorrectionExplanation],
            system_prompt=build_explainer_prompt(),
        )
    else:
        agent = _get_explainer()

    prompt = build_explainer_user_prompt(pairs, explanation_language)
    explanations: list[CorrectionExplanation] = []
    for _attempt in range(MAX_EXPLANATION_ATTEMPTS):
        result = await agent.run(prompt, model=model)
        explanations = result.output
        if len(explanations) == len(pairs):
            return explanations
    # The model could not produce one explanation per pair even after
    # retrying. Pad honestly instead of dropping changes silently.
    while len(explanations) < len(pairs):
        explanations.append(
            CorrectionExplanation(
                category=CorrectionCategory.STYLE,
                explanation="(not explained by the model)",
            )
        )
    return explanations[: len(pairs)]


async def run_proofread(
    request: ProofreadRequest,
    model: Model | None = None,
) -> ProofreadResult:
    """Proofread a request and return the structured result.

    Phase one rewrites the text; the corrections list is then computed
    mechanically from the diff and explained in phase two, so no change
    can go unreported.

    Parameters
    ----------
    request : ProofreadRequest
        The text and the user's language, register, and explanation choices.
    model : Model or None
        Override for the configured LLM model; used by tests. When None the
        model from LLM_URL and LLM_MODEL_NAME is used.

    Returns
    -------
    ProofreadResult
        The corrected text with every explained correction.

    Raises
    ------
    RuntimeError
        If the LLM URL or model name is not configured (only when no model
        override is given).
    """
    if model is not None:
        corrector = Agent(
            model,
            output_type=CorrectedText,
            system_prompt=build_corrector_prompt(),
        )
    else:
        corrector = _get_corrector()

    corrected_run = await corrector.run(
        build_corrector_user_prompt(request), model=model
    )
    corrected = corrected_run.output

    pairs = word_diff(request.text, corrected.corrected_text)
    explanations = await explain_pairs(
        pairs,
        request.explanation_language,
        model=model,
    )

    corrections = [
        Correction(
            original=original,
            corrected=corrected_snippet,
            category=explanation.category,
            explanation=explanation.explanation,
        )
        for (original, corrected_snippet), explanation in zip(
            pairs, explanations, strict=False
        )
    ]
    return ProofreadResult(
        detected_language=corrected.detected_language,
        register_used=corrected.register_used,
        corrected_text=corrected.corrected_text,
        corrections=corrections,
    )
