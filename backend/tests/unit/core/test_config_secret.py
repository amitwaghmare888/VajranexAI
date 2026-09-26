"""JWT_SECRET resolution: required in production, persisted once in development."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings, load_or_create_secret


def _settings(tmp_path: Path, **values: object) -> Settings:
    return Settings(_env_file=None, secret_key_file=tmp_path / "var" / ".secret_key", **values)  # type: ignore[arg-type]


def test_development_key_is_generated_once_and_reused(tmp_path: Path) -> None:
    first = _settings(tmp_path, app_env="development").jwt_secret.get_secret_value()
    second = _settings(tmp_path, app_env="development").jwt_secret.get_secret_value()

    assert len(first) >= 32
    assert first == second
    assert (tmp_path / "var" / ".secret_key").read_text(encoding="utf-8") == first


def test_explicit_secret_wins_and_writes_no_file(tmp_path: Path) -> None:
    settings = _settings(tmp_path, app_env="development", jwt_secret="s" * 40)

    assert settings.jwt_secret.get_secret_value() == "s" * 40
    assert not (tmp_path / "var" / ".secret_key").exists()


def test_production_refuses_to_start_without_a_secret(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET must be set in production"):
        _settings(tmp_path, app_env="production")
    assert not (tmp_path / "var" / ".secret_key").exists()


def test_short_secret_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="at least 32"):
        _settings(tmp_path, app_env="production", jwt_secret="too-short")


def test_corrupt_key_file_is_reported_not_overwritten(tmp_path: Path) -> None:
    path = tmp_path / ".secret_key"
    path.write_text("short", encoding="utf-8")

    with pytest.raises(ValueError, match="delete it"):
        load_or_create_secret(path)
    assert path.read_text(encoding="utf-8") == "short"


def test_production_sets_secure_cookies(tmp_path: Path) -> None:
    assert _settings(tmp_path, app_env="production", jwt_secret="s" * 40).cookie_secure
    assert not _settings(tmp_path, app_env="development", jwt_secret="s" * 40).cookie_secure
