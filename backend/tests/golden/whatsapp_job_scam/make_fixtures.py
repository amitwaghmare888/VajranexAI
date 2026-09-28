"""Regenerate the golden case's offer-letter PDF and payment screenshot (synthetic content).

Run from backend/: `uv run python -m tests.golden.whatsapp_job_scam.make_fixtures`. The files
are committed; the golden test reads them and fakes OCR with `screenshot_ocr.txt` (the text
drawn on the image), so it gives the same result with or without Tesseract installed.
"""

from pathlib import Path

from PIL import Image, ImageDraw

from tests.pdf_factory import build_pdf

HERE = Path(__file__).parent

OFFER_LETTER = (
    "OFFER LETTER\n"
    "TechNova Solutions Pvt Ltd\n"
    "Position: Data Entry Operator (work from home)\n"
    "Salary: Rs 45,000 per month\n"
    "To confirm your joining, pay the refundable registration fee of Rs 1999\n"
    "to UPI hr.technova@okaxis within 24 hours.\n"
    "Verify your documents at technova-careers.in/verify\n"
    "HR Department"
)
# Altered dates (modified before created) and an online converter: document anomalies.
OFFER_INFO = {
    "Title": "Offer Letter",
    "Producer": "iLovePDF",
    "CreationDate": "D:20260914111200+05'30'",
    "ModDate": "D:20260913090000+05'30'",
}
OFFER_LINKS = ["http://technova-careers.in/verify"]


def screenshot_lines() -> list[str]:
    return (HERE / "screenshot_ocr.txt").read_text(encoding="utf-8").strip().splitlines()


def make_screenshot() -> bytes:
    """A dark-mode phone screenshot (720 x 1280) with the payment request text."""
    image = Image.new("RGB", (720, 1280), (17, 20, 24))
    draw = ImageDraw.Draw(image)
    for index, line in enumerate(screenshot_lines()):
        draw.text((48, 200 + index * 72), line, fill=(235, 235, 235), font_size=36)
    path = HERE / "payment_screenshot.png"
    image.save(path, format="PNG", optimize=False)
    return path.read_bytes()


def main() -> None:
    (HERE / "offer_letter.pdf").write_bytes(build_pdf([OFFER_LETTER], OFFER_INFO, OFFER_LINKS))
    make_screenshot()


if __name__ == "__main__":
    main()
