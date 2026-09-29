"""Domain exceptions shared by every layer.

Each error carries a stable machine-readable `code` and an HTTP status hint. The api layer
maps them to RFC 9457 problem+json responses; nothing here depends on the web framework.
"""

from typing import ClassVar


class AppError(Exception):
    """Base class for expected, user-facing failures.

    Args:
        detail: Human-readable explanation specific to this occurrence. It is returned to the
            client, so it must never contain secrets or raw evidence text.
    """

    code: ClassVar[str] = "internal_error"
    status: ClassVar[int] = 500
    title: ClassVar[str] = "Internal error"

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class NotFound(AppError):  # noqa: N818 - names mirror the engineering-standards contract
    """A requested resource does not exist (or is not visible to the caller)."""

    code = "not_found"
    status = 404
    title = "Resource not found"


class ValidationFailed(AppError):  # noqa: N818
    """Input is well-formed but violates a domain rule."""

    code = "validation_failed"
    status = 422
    title = "Validation failed"


class Conflict(AppError):  # noqa: N818
    """The request clashes with an existing resource (for example a duplicate entry)."""

    code = "conflict"
    status = 409
    title = "Conflict"


class UnsupportedFileType(AppError):  # noqa: N818
    """An upload's content is not on the evidence allow-list."""

    code = "unsupported_file_type"
    status = 415
    title = "Unsupported file type"


class FileTooLarge(AppError):  # noqa: N818
    """An upload exceeds the per-file or per-case size limit."""

    code = "file_too_large"
    status = 413
    title = "File too large"


class StorageUnavailable(AppError):  # noqa: N818
    """Evidence storage could not write a file (disk full, path too long, permissions)."""

    code = "storage_unavailable"
    status = 503
    title = "Storage unavailable"


class DatabaseNotMigrated(AppError):  # noqa: N818
    """The database is behind the code's migrations; work that writes to it cannot start."""

    code = "database_not_migrated"
    status = 503
    title = "Database not migrated"


class ExternalServiceUnavailable(AppError):  # noqa: N818
    """A dependency (LLM, threat intel, graph store) could not be reached."""

    code = "external_service_unavailable"
    status = 503
    title = "External service unavailable"


class QuotaExceeded(AppError):  # noqa: N818
    """A free-tier quota or rate limit has been exhausted."""

    code = "quota_exceeded"
    status = 429
    title = "Quota exceeded"


class AuthenticationRequired(AppError):  # noqa: N818
    """No valid session: the caller must sign in (or refresh) first."""

    code = "unauthenticated"
    status = 401
    title = "Authentication required"


class PermissionDenied(AppError):  # noqa: N818
    """The caller is signed in but their role does not allow this action."""

    code = "forbidden"
    status = 403
    title = "Permission denied"


class RateLimited(AppError):  # noqa: N818
    """Too many attempts from this client; retry after `retry_after_seconds`."""

    code = "rate_limited"
    status = 429
    title = "Too many requests"

    def __init__(self, detail: str, *, retry_after_seconds: int) -> None:
        super().__init__(detail)
        self.retry_after_seconds = retry_after_seconds
