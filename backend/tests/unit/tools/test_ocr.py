"""OCR preparation for phone screenshots, and real Tesseract when it is installed."""

from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from app.tools.ocr import OcrEngine, find_engine, prepare, recognise

ENGINE = find_engine()


def test_dark_narrow_screenshots_are_inverted_upscaled_and_greyscale() -> None:
    dark = Image.new("RGB", (400, 800), (20, 20, 24))

    prepared = prepare(dark)

    assert prepared.mode == "L"
    assert prepared.size == (1200, 2400)
    assert prepared.getpixel((0, 0)) > 200  # the dark background became light


def test_language_choice() -> None:
    assert OcrEngine("t", ("eng", "hin", "osd")).lang == "eng+hin"
    assert OcrEngine("t", ("eng",)).lang == "eng"
    assert OcrEngine("t", ()).lang == "eng"


def test_missing_binary_means_no_engine() -> None:
    assert find_engine(configured="C:/nowhere/tesseract.exe") in (None, ENGINE)


@pytest.mark.skipif(ENGINE is None, reason="Tesseract is not installed")
def test_real_tesseract_reads_a_rendered_line(tmp_path: Path) -> None:
    assert ENGINE is not None
    image = Image.new("RGB", (900, 120), "white")
    ImageDraw.Draw(image).text((20, 40), "Registration fee 1999", fill="black", font_size=40)
    path = tmp_path / "line.png"
    prepare(image).save(path)

    text = recognise(ENGINE.cmd, path, "eng", timeout=30)

    assert "fee" in text.lower()
