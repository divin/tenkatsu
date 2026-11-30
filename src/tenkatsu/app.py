"""FastAPI app exposing the proofreading agent and the Zola-built site."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from tenkatsu.agent import run_proofread
from tenkatsu.models import ProofreadRequest, ProofreadResult

DEFAULT_SITE_DIR = Path(__file__).resolve().parents[2] / "site" / "public"


async def proofread_dependency(request: ProofreadRequest) -> ProofreadResult:
    """Run the real proofreading agent for a request.

    Parameters
    ----------
    request : ProofreadRequest
        The text and the user's language, register, and explanation choices.

    Returns
    -------
    ProofreadResult
        The corrected text with every explained correction.
    """
    return await run_proofread(request)


def create_app(
    proofread_dependency=proofread_dependency,
    site_dir: Path | None = None,
) -> FastAPI:
    """Build the FastAPI application.

    Parameters
    ----------
    proofread_dependency : callable
        Dependency that turns a ProofreadRequest into a ProofreadResult;
        overridable so tests can stub the LLM.
    site_dir : Path or None
        Directory holding the built Zola site; defaults to site/public
        relative to the repository. Mounted only if it exists.

    Returns
    -------
    FastAPI
        The configured application.
    """
    app = FastAPI(title="tenkatsu", version="0.1.0")

    @app.exception_handler(RuntimeError)
    async def handle_config_error(request: Request, exc: RuntimeError) -> JSONResponse:
        """Map missing-configuration errors to an honest 503 response."""
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        """Report that the service is up."""
        return {"status": "ok"}

    @app.post("/proofread")
    async def proofread(request: ProofreadRequest) -> ProofreadResult:
        """Proofread text and return the corrected text with explanations.

        Parameters
        ----------
        request : ProofreadRequest
            Plain text (1 to MAX_INPUT_CHARS characters) plus the language,
            register, and explanation-language choices.
        """
        return await proofread_dependency(request)

    site_root = site_dir if site_dir is not None else DEFAULT_SITE_DIR
    if site_root.is_dir():
        app.mount("/", StaticFiles(directory=site_root, html=True), name="site")

    return app


app = create_app()
