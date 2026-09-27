"""Evidence file storage on the local disk, outside the web root.

Files are stored as `<workspace>/<case>/<sha256>.<ext>` under the upload directory (the client's
file name is never used in a path). Stored paths are relative to that directory and are
resolved again on every read, so a tampered path cannot escape it.
"""

import os
import tempfile
from pathlib import Path

from app.core.errors import NotFound


class EvidenceStore:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    @property
    def root(self) -> Path:
        return self._root

    def save(self, workspace_id: str, case_id: str, sha256: str, ext: str, data: bytes) -> str:
        """Write `data` once (same hash, same bytes) and return its relative storage path."""
        relative = f"{workspace_id}/{case_id}/{sha256}.{ext}"
        target = self.resolve(relative)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".upload-")
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(tmp, target)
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
