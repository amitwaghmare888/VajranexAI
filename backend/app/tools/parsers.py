"""File parsers that run in a child process (see `app/infra/isolated.py`).

Usage: `python -m app.tools.parsers <parser> <path>` prints one JSON object. Parsers read the
file and return plain data; they never touch the database or the network. Libraries are
imported inside each parser so a child loads only what it needs.
"""

import json
import sys
import wave
from collections.abc import Callable
from pathlib import Path
from typing import Any

MAX_IMAGE_PIXELS = 50_000_000  # decompression-bomb guard for Pillow


def probe_pdf(path: Path) -> dict[str, Any]:
    """Page count and document metadata."""
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        return {"pages": len(pdf.pages), "metadata": _clean_metadata(pdf.metadata)}


def probe_image(path: Path) -> dict[str, Any]:
    """Dimensions and format; `verify()` rejects truncated or corrupt images."""
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    with Image.open(path) as image:
        image.verify()
    with Image.open(path) as image:
        return {"width": image.width, "height": image.height, "format": image.format}


def probe_audio(path: Path) -> dict[str, Any]:
    """Duration of WAV files (stdlib); other formats are only size-checked here."""
    if path.suffix != ".wav":
        return {}
    with wave.open(str(path), "rb") as audio:
        frames, rate = audio.getnframes(), audio.getframerate()
        return {
            "channels": audio.getnchannels(),
            "sample_rate": rate,
            "duration_seconds": round(frames / rate, 2) if rate else 0.0,
        }


def _clean_metadata(raw: dict[str, Any]) -> dict[str, str]:
    """PDF info dictionary as short strings (values can be bytes or nested objects)."""
    cleaned = {}
    for key, value in raw.items():
        text = value.decode("latin-1", "replace") if isinstance(value, bytes) else str(value)
        cleaned[str(key)] = text[:500]
    return cleaned


def whatsapp(path: Path, utc_offset_minutes: str = "330") -> dict[str, Any]:
    """Messages of a WhatsApp export, or `{"messages": []}` when the text is not one."""
    from app.tools import filetype, whatsapp_parser

    text = filetype.decode_text(path.read_bytes()) or ""
    chat = whatsapp_parser.parse(text, int(utc_offset_minutes))
    if chat is None:
        return {"messages": []}
    return {
        "format": chat.format,
        "day_first": chat.day_first,
        "participants": chat.participants,
        "system_lines": chat.system_lines,
        "messages": [
            {
                "index": m.index,
                "sender": m.sender,
                "timestamp": m.timestamp.isoformat(),
                "text": m.text,
                "media": m.media,
                "line": m.line,
            }
            for m in chat.messages
        ],
    }


PARSERS: dict[str, Callable[..., dict[str, Any]]] = {
    "probe_pdf": probe_pdf,
    "probe_image": probe_image,
    "probe_audio": probe_audio,
    "whatsapp": whatsapp,
}


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in PARSERS:
        print(json.dumps({"error": "usage: parsers <parser> <path> [option]"}))
        return 2
    try:
        result = PARSERS[argv[0]](Path(argv[1]), *argv[2:])
    except Exception as exc:  # report, never crash with a traceback on stdout
        result = {"error": f"{type(exc).__name__}: could not parse the file"}
    # ASCII-only JSON: the child's stdout encoding differs by platform (cp1252 on Windows).
    sys.stdout.write(json.dumps(result, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
