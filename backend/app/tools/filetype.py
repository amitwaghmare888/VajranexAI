"""File type detection from content (magic bytes), never from the file name or client MIME type.

Only the evidence allow-list is recognised (security-hardening skill): txt, pdf, png, jpg, webp,
wav, mp3, ogg, opus and m4a. Everything else is rejected by the caller.
"""

import codecs
from dataclasses import dataclass

from app.core.schemas import EvidenceKind

# How much of the file the detector reads (enough for every signature below).
HEAD_BYTES = 64
# A text upload must decode cleanly and be at least this share printable.
MIN_PRINTABLE_RATIO = 0.95
_TEXT_SAMPLE_BYTES = 64 * 1024


@dataclass(frozen=True, slots=True)
class DetectedType:
    ext: str
    mime: str
    kind: EvidenceKind


PDF = DetectedType("pdf", "application/pdf", "pdf")
PNG = DetectedType("png", "image/png", "image")
JPG = DetectedType("jpg", "image/jpeg", "image")
WEBP = DetectedType("webp", "image/webp", "image")
WAV = DetectedType("wav", "audio/wav", "audio")
MP3 = DetectedType("mp3", "audio/mpeg", "audio")
OGG = DetectedType("ogg", "audio/ogg", "audio")
OPUS = DetectedType("opus", "audio/opus", "audio")
M4A = DetectedType("m4a", "audio/mp4", "audio")
TXT = DetectedType("txt", "text/plain", "text")

ALLOWED_EXTENSIONS = ("txt", "pdf", "png", "jpg", "webp", "wav", "mp3", "ogg", "opus", "m4a")


def detect(head: bytes, sample: bytes) -> DetectedType | None:
    """Type of a file from its first bytes (`head`) and a text sample (`sample`, the start of
    the file); None when it is not on the allow-list."""
    if head.startswith(b"%PDF-"):
        return PDF
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if head.startswith(b"\xff\xd8\xff"):
        return JPG
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return WEBP
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return WAV
    if head.startswith(b"OggS"):
        return OPUS if b"OpusHead" in head else OGG
    if head[4:8] == b"ftyp" and head[8:12] in (b"M4A ", b"M4B "):
        return M4A
    if head.startswith(b"ID3") or _is_mp3_frame(head):
        return MP3
    return TXT if is_text(sample) else None


def _is_mp3_frame(head: bytes) -> bool:
    """MPEG audio frame sync (11 set bits) with a valid layer and bitrate."""
    if len(head) < 3 or head[0] != 0xFF or head[1] & 0xE0 != 0xE0:
        return False
    layer = (head[1] >> 1) & 0x3
    bitrate = head[2] >> 4
    return layer != 0 and bitrate not in (0, 0xF)


def decode_text(data: bytes) -> str | None:
    """Decode UTF-8 (optional BOM) or BOM-marked UTF-16; None when neither fits."""
    for bom, codec in ((codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16")):
        if data.startswith(bom):
            try:
                return data.decode(codec)
            except UnicodeDecodeError:
                return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def is_text(sample: bytes) -> bool:
    """True for readable text: decodes, has no NUL, and is mostly printable characters."""
    text = decode_text(_trim_partial_utf8(sample[:_TEXT_SAMPLE_BYTES]))
    if not text or "\x00" in text:
        return False
    printable = sum(ch.isprintable() or ch in "\r\n\t" for ch in text)
    return printable / len(text) >= MIN_PRINTABLE_RATIO


def _trim_partial_utf8(sample: bytes) -> bytes:
    """Drop a UTF-8 sequence cut off at the end of a sample."""
    for back in range(1, 4):
        if len(sample) >= back and sample[-back] & 0xC0 == 0xC0:
            return sample[:-back]
        if len(sample) >= back and sample[-back] & 0x80 == 0:
            return sample
    return sample
