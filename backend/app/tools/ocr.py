"""Local OCR with the Tesseract command-line tool (no API key, no Python binding needed).

`find_engine` looks for the binary once (TESSERACT_CMD, then PATH, then the usual Windows
install folder) and reads its installed languages; `eng+hin` is used when Hindi data is
present. When Tesseract is missing, OCR is reported unavailable and callers record that; it
never raises.
"""

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Pillow is imported inside the parser child process only
    from PIL.Image import Image

WINDOWS_DEFAULT = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")
LIST_TIMEOUT_SECONDS = 10
# Phone screenshots are small and often dark: upscale narrow images, invert dark ones.
MIN_WIDTH = 1200
DARK_MEAN = 110
PAGE_SEGMENTATION = "6"  # a uniform block of text


@dataclass(frozen=True, slots=True)
class OcrEngine:
    cmd: str
    languages: tuple[str, ...]

    @property
    def lang(self) -> str:
        """`eng+hin` when both are installed, else whichever is."""
        wanted = [code for code in ("eng", "hin") if code in self.languages]
        return "+".join(wanted) or "eng"


def find_engine(configured: str | None = None) -> OcrEngine | None:
    """The installed Tesseract, or None when it cannot be found or run."""
    candidates = [configured, shutil.which("tesseract"), str(WINDOWS_DEFAULT)]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            languages = _languages(candidate)
            if languages is not None:
                return OcrEngine(candidate, languages)
    return None


def _languages(cmd: str) -> tuple[str, ...] | None:
    try:
        done = subprocess.run(  # noqa: S603 - fixed binary, fixed arguments
            [cmd, "--list-langs"], capture_output=True, timeout=LIST_TIMEOUT_SECONDS, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0:
        return None
    lines = done.stdout.decode("utf-8", "replace").splitlines()
    return tuple(line.strip() for line in lines[1:] if line.strip())


def prepare(image: "Image") -> "Image":
    """Greyscale, invert dark-mode screenshots, upscale narrow ones, stretch contrast."""
    from PIL import ImageOps, ImageStat

    grey = ImageOps.exif_transpose(image).convert("L")
    if ImageStat.Stat(grey).mean[0] < DARK_MEAN:
        grey = ImageOps.invert(grey)
    if grey.width < MIN_WIDTH:
        scale = MIN_WIDTH / grey.width
        grey = grey.resize((MIN_WIDTH, round(grey.height * scale)))
    return ImageOps.autocontrast(grey)


def recognise(cmd: str, image_path: Path, lang: str, timeout: float) -> str:
    """Text of one prepared image. Raises `RuntimeError` when Tesseract fails."""
    done = subprocess.run(  # noqa: S603 - fixed binary; the path is our own temp file
        [cmd, str(image_path), "stdout", "-l", lang, "--psm", PAGE_SEGMENTATION],
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if done.returncode != 0:
        raise RuntimeError(f"tesseract exited with code {done.returncode}")
    return done.stdout.decode("utf-8", "replace").strip()
