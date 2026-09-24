"""SHA-256 of evidence bytes, computed at ingestion before any processing.

All functions return the lowercase hex digest. Files and streams are hashed in chunks, so large
uploads are never loaded into memory at once.
"""

import hashlib
from pathlib import Path
from typing import BinaryIO

# Read size for streaming hashes; large enough for throughput, small enough for memory.
_CHUNK_SIZE = 1024 * 1024


def sha256_bytes(data: bytes) -> str:
    """Hash an in-memory byte string."""
    return hashlib.sha256(data).hexdigest()


def sha256_fileobj(stream: BinaryIO) -> str:
    """Hash a binary stream from its current position to EOF.

    The stream is read in chunks and left at EOF; callers that need the bytes again must seek.
    Raises `OSError` if the stream cannot be read.
    """
    digest = hashlib.sha256()
    while chunk := stream.read(_CHUNK_SIZE):
        digest.update(chunk)
    return digest.hexdigest()


def sha256_file(path: Path) -> str:
    """Hash a file on disk. Raises `OSError` (e.g. `FileNotFoundError`) if it cannot be opened."""
    with path.open("rb") as stream:
        return sha256_fileobj(stream)
