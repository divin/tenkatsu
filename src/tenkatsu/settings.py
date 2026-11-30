"""Environment settings: load .env so `uv run uvicorn` picks up LLM config."""

from pathlib import Path

from dotenv import load_dotenv


def load_env_file(path: Path | str | None = None) -> bool:
    """Load environment variables from a .env file.

    Variables already set in the environment are never overridden, so
    explicit shell settings keep precedence over the file.

    Parameters
    ----------
    path : Path or str or None
        Explicit .env path, or None to search the working directory and
        its parents (dotenv's default behavior).

    Returns
    -------
    bool
        Whether a .env file was found and loaded.
    """
    return load_dotenv(dotenv_path=path, override=False)


# Executed on import so any entry point (uvicorn, scripts) gets the .env
# values without extra wiring.
load_env_file()
