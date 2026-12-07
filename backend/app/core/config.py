"""Application settings loaded from environment variables and the repo-root `.env` file.

Every setting is documented in `.env.example` at the repository root.
"""

import os
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# backend/app/core/config.py -> parents[3] is the repository root.
REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = REPO_ROOT / "backend"

_SQLITE_PREFIX = "sqlite:///"
# HS256 signing keys shorter than this are refused (32 bytes of entropy, per RFC 7518 3.2).
MIN_SECRET_LENGTH = 32
# Owner read/write only. On Windows only the read-only bit is honoured; the file lives in the
# gitignored backend/var/ directory either way.
_SECRET_FILE_MODE = 0o600


def is_serverless() -> bool:
    """True when running inside Vercel serverless infrastructure."""
    return bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))


class Settings(BaseSettings):
    """Typed runtime configuration. Unknown variables in `.env` are ignored."""

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["json", "console"] = "console"

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )
    trusted_origins: Annotated[list[str], NoDecode] = Field(default_factory=list)
    cors_origin_regex: str | None = None

    database_url: str = "sqlite:///./var/vajranex.db"

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: SecretStr = SecretStr("")

    # Signs access/refresh JWTs and CSRF tokens. Required in production; in development and
    # test a random key is generated once and kept in `secret_key_file` so restarts keep sessions.
    jwt_secret: SecretStr = SecretStr("")
    secret_key_file: Path = BACKEND_ROOT / "var" / ".secret_key"
    access_token_ttl_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_ttl_days: int = Field(default=7, ge=1, le=30)
    # Two tabs refreshing at once present the same refresh token; within this window the
    # previous token gets the same successor instead of triggering reuse detection.
    refresh_reuse_grace_seconds: int = Field(default=10, ge=0, le=60)
    login_rate_limit_attempts: int = Field(default=5, ge=1)
    login_rate_limit_window_seconds: int = Field(default=60, ge=1)
    signup_enabled: bool = True

    # `just seed` creates this workspace with one admin and one investigator.
    demo_workspace_name: str = "Demo Workspace"
    demo_admin_email: str = "admin@vajranex.example"
    demo_admin_name: str = "Demo Admin"
    demo_admin_password: SecretStr = SecretStr("")
    demo_user_email: str = "investigator@vajranex.example"
    demo_user_name: str = "Demo Investigator"
    demo_user_password: SecretStr = SecretStr("")
    # Read-only account, created by `just demo` only (not by `just seed`).
    demo_viewer_email: str = "viewer@vajranex.example"
    demo_viewer_name: str = "Demo Viewer"
    demo_viewer_password: SecretStr = SecretStr("")

    # LLM gateway (OmniRoute, OpenAI-compatible). Disabled means offline mode: every LLM feature
    # falls back to rules and local models. See the free-tier-llm skill.
    llm_enabled: bool = False
    llm_base_url: str = "http://localhost:20128/v1"
    llm_api_key: SecretStr = SecretStr("")
    llm_extract_combo: str = "vx-extract"
    llm_narrate_combo: str = "vx-narrate"
    # Whole-call deadlines (every attempt included). Extraction sits on the investigation's
    # critical path; the narrative runs after the run has finished. LLM_TIMEOUT_SECONDS is the
    # older single setting, used for either one when its own setting is unset.
    llm_extract_timeout_seconds: float | None = Field(default=None, gt=0, le=300)
    llm_narrate_timeout_seconds: float | None = Field(default=None, gt=0, le=300)
    llm_timeout_seconds: float | None = Field(default=None, gt=0, le=300)
    llm_max_concurrency: int = Field(default=3, ge=1, le=16)

    # Decision layer (typed choice/score/noul answers). `rules` needs no model and is the
    # default; `laya` loads the checkpoint at startup (needs the `ml` dependency group).
    decide_backend: Literal["laya", "rules", "llm"] = "rules"
    laya_checkpoint: str = "convaiinnovations/laya-multilingual"
    # Hugging Face commit of the checkpoint; pinned so answers do not change underneath us.
    laya_revision: str = "e4e9ddf21a7b1903b7acffd8814ad4307bf63a67"
    laya_device: Literal["cpu", "cuda"] = "cpu"

    # Knowledge graph store. `sqlite` keeps nodes and edges in the provenance database (default,
    # no extra service); `neo4j` is a stub for Sprint 3. `networkx` is accepted as an alias of
    # `sqlite` (the skill's in-process fallback).
    graph_backend: Literal["sqlite", "neo4j", "networkx"] = "sqlite"

    # Background investigations (reliability-jobs skill): runs in parallel, whole-run deadline,
    # and per-node deadline (a node may make one LLM call with one retry).
    investigation_concurrency: int = Field(default=2, ge=1, le=8)
    investigation_timeout_seconds: float = Field(default=300.0, gt=0)
    investigation_node_timeout_seconds: float = Field(default=120.0, gt=0)
    # A running run with no event for this long counts as stalled: starting the case again
    # fails it and queues a new run (the case page offers Retry after the same time).
    investigation_stall_seconds: float = Field(default=60.0, gt=0)
    # Deadline for all external enrichment (threat intelligence, LLM extraction) of the agents
    # node; calls still pending then are cancelled and the run finishes with local results.
    agents_enrichment_budget_seconds: float = Field(default=14.0, gt=0, le=300)

    # Quick Check (one message or link, no case): checks per user within the window, and the
    # longest text accepted (a pasted message, not a chat export).
    quick_check_rate_limit_attempts: int = Field(default=10, ge=1)
    quick_check_rate_limit_window_seconds: int = Field(default=60, ge=1)
    quick_check_max_chars: int = Field(default=4000, ge=100, le=20000)

    # Threat intelligence (kavach-port skill). Every source is optional: a missing key reports
    # "not configured"; USE_FIXTURES answers from recorded responses (tests, offline demos).
    threat_intel_enabled: bool = False
    use_fixtures: bool = False
    # Where `just eval` writes its results; the Evaluation page reads `summary.json` from here.
    eval_results_dir: Path = BACKEND_ROOT / "eval" / "results"
    ti_fixtures_dir: Path = BACKEND_ROOT / "tests" / "fixtures" / "threat_intel"
    virustotal_api_key: SecretStr = SecretStr("")
    google_safe_browsing_api_key: SecretStr = SecretStr("")
    urlhaus_auth_key: SecretStr = SecretStr("")
    abuseipdb_api_key: SecretStr = SecretStr("")
    ipqs_api_key: SecretStr = SecretStr("")

    # Evidence uploads (security-hardening skill): stored outside the web root, content-typed by
    # magic bytes, parsed in a child process with a deadline.
    upload_dir: Path = BACKEND_ROOT / "var" / "uploads"
    max_upload_mb: int = Field(default=20, ge=1, le=200)
    max_case_upload_mb: int = Field(default=100, ge=1, le=2000)
    parser_timeout_seconds: float = Field(default=30.0, gt=0, le=300)
    # Tesseract binary for local OCR; empty means look on PATH and in the default install folder.
    tesseract_cmd: str | None = None
    # WhatsApp exports carry local times without a zone; read them at this UTC offset (IST).
    chat_utc_offset_minutes: int = Field(default=330, ge=-720, le=840)

    @property
    def llm_extract_timeout(self) -> float:
        """Extraction deadline: its own setting, else LLM_TIMEOUT_SECONDS, else 12 s."""
        return self.llm_extract_timeout_seconds or self.llm_timeout_seconds or 12.0

    @property
    def llm_narrate_timeout(self) -> float:
        """Narrative deadline: its own setting, else LLM_TIMEOUT_SECONDS, else 20 s."""
        return self.llm_narrate_timeout_seconds or self.llm_timeout_seconds or 20.0

    @property
    def cookie_secure(self) -> bool:
        """Auth cookies carry the `Secure` flag in production (HTTPS only)."""
        return self.app_env == "production"

    @model_validator(mode="after")
    def _configure_serverless_defaults(self) -> Self:
        """Route SQLite/uploads/keys to writable `/tmp` and allow `*.vercel.app` on Vercel."""
        if not is_serverless():
            return self
        default_sqlite = (
            f"{_SQLITE_PREFIX}{(BACKEND_ROOT / 'var' / 'vajranex.db').resolve().as_posix()}"
        )
        if not os.environ.get("DATABASE_URL") or self.database_url == default_sqlite:
            self.database_url = "sqlite:////tmp/vajranex.db"
        var_dir = (BACKEND_ROOT / "var").resolve()
        if not os.environ.get("UPLOAD_DIR") or self.upload_dir.resolve().is_relative_to(var_dir):
            self.upload_dir = Path("/tmp/vajranex-uploads")  # noqa: S108
        if self.secret_key_file.resolve().is_relative_to(var_dir):
            self.secret_key_file = Path("/tmp/.vajranex_secret_key")  # noqa: S108
        origins = list(self.trusted_origins)
        for env_key in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
            host = (
                os.environ.get(env_key, "").strip().removeprefix("https://").removeprefix("http://")
            )
            if host:
                origin = f"https://{host}"
                if origin not in origins:
                    origins.append(origin)
        self.trusted_origins = origins
        if self.cors_origin_regex is None:
            self.cors_origin_regex = r"^https://[a-zA-Z0-9-]+\.vercel\.app$"
        return self

    @model_validator(mode="after")
    def _resolve_jwt_secret(self) -> Self:
        """Require JWT_SECRET in production; elsewhere load or create the persisted dev key."""
        configured = self.jwt_secret.get_secret_value()
        if configured:
            if len(configured) < MIN_SECRET_LENGTH:
                raise ValueError(f"JWT_SECRET must be at least {MIN_SECRET_LENGTH} characters")
            return self
        if self.app_env == "production":
            raise ValueError("JWT_SECRET must be set in production")
        self.jwt_secret = SecretStr(load_or_create_secret(self.secret_key_file))
        return self

    @field_validator("upload_dir", mode="before")
    @classmethod
    def _default_upload_dir(cls, value: object) -> object:
        """An empty UPLOAD_DIR (as in `.env.example`) means the default directory."""
        return BACKEND_ROOT / "var" / "uploads" if value in ("", None) else value

    @field_validator("cors_origins", "trusted_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """Accept a comma-separated string (as written in `.env`) or a list."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("database_url")
    @classmethod
    def _anchor_relative_sqlite(cls, value: str) -> str:
        """Resolve relative SQLite paths against backend/ so the working directory never matters."""
        if not value.startswith(_SQLITE_PREFIX):
            return value
        path = value.removeprefix(_SQLITE_PREFIX)
        if path == ":memory:" or path.startswith("/") or Path(path).is_absolute():
            return value
        return f"{_SQLITE_PREFIX}{(BACKEND_ROOT / path).resolve().as_posix()}"


def load_or_create_secret(path: Path) -> str:
    """Return the signing key stored at `path`, creating it once if the file does not exist.

    The file is created exclusively (`O_EXCL`), so two processes starting together (uvicorn
    `--reload`) cannot overwrite each other; the loser reads the winner's key.

    Raises:
        ValueError: the file exists but holds a key shorter than `MIN_SECRET_LENGTH`.
    """
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        secret = secrets.token_urlsafe(48)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, _SECRET_FILE_MODE)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(secret)
            return secret
    stored = path.read_text(encoding="utf-8").strip()
    if len(stored) < MIN_SECRET_LENGTH:
        raise ValueError(f"{path} holds an invalid key; delete it to generate a new one")
    return stored


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance (read once, then cached)."""
    return Settings()
