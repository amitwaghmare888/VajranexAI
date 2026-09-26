"""LLM gateway and decision-layer settings: offline by default, secrets masked."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import REPO_ROOT, Settings


def _settings(tmp_path: Path, **overrides: object) -> Settings:
    return Settings(_env_file=None, secret_key_file=tmp_path / ".secret_key", **overrides)


def test_defaults_are_offline_with_the_rules_backend(tmp_path: Path) -> None:
    settings = _settings(tmp_path)

    assert settings.llm_enabled is False
    assert settings.llm_base_url == "http://localhost:20128/v1"
    assert settings.llm_extract_combo == "vx-extract"
    assert settings.llm_narrate_combo == "vx-narrate"
    assert settings.llm_timeout_seconds == 45
    assert settings.llm_max_concurrency == 3
    assert settings.decide_backend == "rules"
    assert settings.laya_checkpoint == "convaiinnovations/laya-multilingual"
    assert len(settings.laya_revision) == 40
    assert settings.laya_device == "cpu"


def test_api_key_is_never_shown_in_repr(tmp_path: Path) -> None:
    settings = _settings(tmp_path, llm_api_key="sk-test-not-real")

    assert "sk-test-not-real" not in repr(settings)
    assert settings.llm_api_key.get_secret_value() == "sk-test-not-real"


def test_env_example_matches_the_defaults(tmp_path: Path) -> None:
    from_file = Settings(_env_file=REPO_ROOT / ".env.example", secret_key_file=tmp_path / ".s")
    defaults = _settings(tmp_path)

    for field in (
        "llm_enabled",
        "llm_base_url",
        "llm_extract_combo",
        "llm_narrate_combo",
        "llm_timeout_seconds",
        "llm_max_concurrency",
        "decide_backend",
        "laya_checkpoint",
        "laya_revision",
        "laya_device",
    ):
        assert getattr(from_file, field) == getattr(defaults, field), field


def test_unknown_decide_backend_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        _settings(tmp_path, decide_backend="typesafe")
