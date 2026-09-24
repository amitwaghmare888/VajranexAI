"""Streaming SHA-256 matches the one-shot digest and known test vectors."""

import io
from pathlib import Path

import pytest

from app.core.hashing import sha256_bytes, sha256_file, sha256_fileobj

EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
ABC_SHA256 = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


@pytest.mark.parametrize(("data", "expected"), [(b"", EMPTY_SHA256), (b"abc", ABC_SHA256)])
def test_known_vectors(data: bytes, expected: str) -> None:
    assert sha256_bytes(data) == expected
    assert sha256_fileobj(io.BytesIO(data)) == expected


def test_file_stream_and_bytes_agree_across_chunks(tmp_path: Path) -> None:
    # Larger than one read chunk (1 MiB) and not a multiple of it.
    data = bytes(range(256)) * 5000
    path = tmp_path / "evidence.bin"
    path.write_bytes(data)

    expected = sha256_bytes(data)

    assert sha256_file(path) == expected
    with path.open("rb") as stream:
        assert sha256_fileobj(stream) == expected


def test_fileobj_hashes_from_current_position() -> None:
    stream = io.BytesIO(b"xxabc")
    stream.seek(2)

    assert sha256_fileobj(stream) == ABC_SHA256


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        sha256_file(tmp_path / "missing.bin")
