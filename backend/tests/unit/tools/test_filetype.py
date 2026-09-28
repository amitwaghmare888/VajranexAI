"""Magic-byte detection on the evidence allow-list, and safe display names."""

import pytest

from app.services.evidence_service import safe_source_name
from app.tools import filetype


def _detect(data: bytes) -> str | None:
    found = filetype.detect(data[: filetype.HEAD_BYTES], data)
    return found.ext if found else None


@pytest.mark.parametrize(
    ("data", "ext"),
    [
        (b"%PDF-1.7\n...", "pdf"),
        (b"\x89PNG\r\n\x1a\n\x00\x00", "png"),
        (b"\xff\xd8\xff\xe0\x00\x10JFIF", "jpg"),
        (b"RIFF\x24\x00\x00\x00WEBPVP8 ", "webp"),
        (b"RIFF\x24\x00\x00\x00WAVEfmt ", "wav"),
        (b"ID3\x04\x00\x00\x00\x00\x00\x00", "mp3"),
        (b"\xff\xfb\x90\x64\x00", "mp3"),
        (b"OggS\x00\x02" + bytes(22) + b"\x01vorbis", "ogg"),
        (b"OggS\x00\x02" + bytes(22) + b"OpusHead", "opus"),
        (b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00", "m4a"),
        ("Aapka KYC pending hai. आज ही करें।\n".encode(), "txt"),
        ("\ufeff12/09/2026, 10:15 - HR: Hello".encode("utf-16"), "txt"),
    ],
)
def test_allowed_types_are_recognised_by_content(data: bytes, ext: str) -> None:
    assert _detect(data) == ext


@pytest.mark.parametrize(
    "data",
    [
        b"MZ\x90\x00" + bytes(100),  # Windows executable
        b"PK\x03\x04" + bytes(100),  # zip (case bundles are not accepted here)
        b"\x00\x00\x00\x20ftypisom\x00\x00",  # MP4 video
        b"GIF89a\x01\x00",
        bytes(range(256)),
        b"text with a NUL\x00 byte",
    ],
)
def test_everything_else_is_refused(data: bytes) -> None:
    assert _detect(data) is None


def test_a_jpeg_is_not_mistaken_for_an_mp3_frame() -> None:
    assert _detect(b"\xff\xd8\xff\xdb\x00\x43") == "jpg"


@pytest.mark.parametrize(
    ("raw", "safe"),
    [
        ("../../etc/passwd.txt", "passwd.txt"),
        ("C:\\Users\\x\\chat.txt", "chat.txt"),
        ("evil\x07name<>.txt", "evilname.txt"),
        ("", "upload.txt"),
        ("...", "upload.txt"),
        ("a" * 300 + ".txt", "a" * 255),
    ],
)
def test_source_names_are_display_only_and_safe(raw: str, safe: str) -> None:
    assert safe_source_name(raw, "txt") == safe
