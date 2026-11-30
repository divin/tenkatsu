"""Tests for environment settings loading."""

import os

from tenkatsu.settings import load_env_file


def test_load_env_file_reads_variables_from_a_dotenv_file(tmp_path) -> None:
    """Verify variables from a .env file land in the environment."""
    env_file = tmp_path / ".env"
    env_file.write_text("TENKATSU_TEST_LLM_URL=http://localhost:8080/v1\n")
    loaded = load_env_file(env_file)
    assert loaded
    assert os.environ["TENKATSU_TEST_LLM_URL"] == "http://localhost:8080/v1"


def test_load_env_file_does_not_override_existing_variables(tmp_path) -> None:
    """Verify already-set environment variables win over the .env file."""
    env_file = tmp_path / ".env"
    env_file.write_text("TENKATSU_TEST_OTHER=value-from-file\n")
    os.environ["TENKATSU_TEST_OTHER"] = "value-from-environment"
    try:
        load_env_file(env_file)
        assert os.environ["TENKATSU_TEST_OTHER"] == "value-from-environment"
    finally:
        del os.environ["TENKATSU_TEST_OTHER"]


def test_load_env_file_reports_missing_file(tmp_path) -> None:
    """Verify a missing .env file is reported instead of silently passing."""
    loaded = load_env_file(tmp_path / "does-not-exist.env")
    assert not loaded
