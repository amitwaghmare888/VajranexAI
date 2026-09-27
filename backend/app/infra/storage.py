"""Evidence file storage on the local disk, outside the web root.

Files are stored as `<workspace>/<case>/<sha256>.<ext>` under the upload directory (the client's
file name is never used in a path). Stored paths are relative to that directory and are
resolved again on every read, so a tampered path cannot escape it.
"""

import os
import tempfile
from pathlib import Path

import structlog

from app.core.errors import NotFound, StorageUnavailable

logger = structlog.get_logger(__name__)

# Windows refuses paths over 260 characters unless long paths are enabled; a stored file adds
# about 145 (two UUIDs, a SHA-256 and the extension) to the root.
WINDOWS_MAX_PATH = 260
STORED_SUFFIX_LENGTH = 145


class EvidenceStore:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()
        if os.name == "nt" and len(str(self._root)) + STORED_SUFFIX_LENGTH > WINDOWS_MAX_PATH:
            logger.warning("upload_dir_too_long", length=len(str(self._root)))

    @property
    def root(self) -> Path:
        return self._root

    def save(self, workspace_id: str, case_id: str, sha256: str, ext: str, data: bytes) -> str:
        """Write `data` once (same hash, same bytes) and return its relative storage path.

        Raises:
            StorageUnavailable: the file could not be written (disk full, path too long).
        """
        relative = f"{workspace_id}/{case_id}/{sha256}.{ext}"
        target = self.resolve(relative)
        if target.exists():
            return relative
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".upload-")
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(tmp, target)
        except OSError as exc:
            logger.error(
                "evidence_store_failed", error=type(exc).__name__, path_length=len(str(target))
            )
            raise StorageUnavailable("The file could not be stored on the server") from exc
        return relative

    def resolve(self, relative: str) -> Path:
        """Absolute path of a stored file.

        Raises:
            NotFound: the path points outside the upload directory.
        """
        path = (self._root / relative).resolve()
        if not path.is_relative_to(self._root):
            raise NotFound("Evidence file not found")
        return path

    def read(self, relative: str) -> bytes:
        """Bytes of a stored file. Raises `NotFound` when it is missing or outside the root."""
        path = self.resolve(relative)
        if not path.is_file():
            raise NotFound("Evidence file not found")
        return path.read_bytes()
