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
MAX_PDF_PAGES = 100  # text is read from at most this many pages
MAX_OCR_PAGES = 10  # scanned PDFs: OCR at most this many pages
SCANNED_CHARS_PER_PAGE = 25  # below this average a PDF is treated as scanned
OCR_RESOLUTION = 200
OCR_PAGE_TIMEOUT_SECONDS = 20.0


def probe_pdf(path: Path) -> dict[str, Any]:
    """Page count and document metadata."""
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        return {"pages": len(pdf.pages), "metadata": _clean_metadata(pdf.metadata)}


def pdf_extract(path: Path) -> dict[str, Any]:
    """Text per page, metadata and link targets; `scanned` when there is (almost) no text."""
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        pages = pdf.pages[:MAX_PDF_PAGES]
        texts = [page.extract_text() or "" for page in pages]
        links = [str(link["uri"]) for page in pages for link in page.hyperlinks if link.get("uri")]
        chars = sum(len(text.strip()) for text in texts)
        return {
            "pages": len(pdf.pages),
            "text": texts,
            "metadata": _clean_metadata(pdf.metadata),
            "links": list(dict.fromkeys(links)),
            "scanned": chars < SCANNED_CHARS_PER_PAGE * max(1, len(pages)),
        }


def ocr_image(path: Path, cmd: str, lang: str) -> dict[str, Any]:
    """Tesseract text of one image, prepared for phone screenshots."""
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    with Image.open(path) as image:
        return {"text": _ocr(image, cmd, lang), "lang": lang}


def ocr_pdf(path: Path, cmd: str, lang: str) -> dict[str, Any]:
    """Tesseract text of the first pages of a scanned PDF, rendered at 200 dpi."""
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        texts = [
            _ocr(page.to_image(resolution=OCR_RESOLUTION).original, cmd, lang)
            for page in pdf.pages[:MAX_OCR_PAGES]
        ]
    return {"text": texts, "lang": lang, "pages_read": len(texts)}


def _ocr(image: Any, cmd: str, lang: str) -> str:
    import tempfile

    from app.tools import ocr

    with tempfile.TemporaryDirectory() as folder:
        prepared = Path(folder) / "page.png"
        ocr.prepare(image).save(prepared)
        return ocr.recognise(cmd, prepared, lang, OCR_PAGE_TIMEOUT_SECONDS)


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
    "pdf_extract": pdf_extract,
    "ocr_image": ocr_image,
    "ocr_pdf": ocr_pdf,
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
