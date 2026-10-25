"""UCI SMS Spam Collection (Almeida, Hidalgo and Yamakami, 2011; CC BY 4.0).

Downloaded once into `data/public/uci_sms_spam/` (gitignored, never committed):

    just eval-data        (uv run python -m eval.uci)

Used for binary detection only: English SMS, and spam is not the same as fraud. Split 40/60
dev/test, stratified by label, with the fixed seed.
"""

import io
import random
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from eval.dataset import SEED, file_sha256

URL = "https://archive.ics.uci.edu/static/public/228/sms+spam+collection.zip"
FOLDER = Path(__file__).resolve().parents[2] / "data" / "public" / "uci_sms_spam"
FILE = FOLDER / "SMSSpamCollection"
MEMBER = "SMSSpamCollection"
DEV_SHARE = 0.4
DOWNLOAD_TIMEOUT_SECONDS = 60
MAX_ZIP_BYTES = 5_000_000  # the archive is about 200 kB


@dataclass(frozen=True, slots=True)
class Sms:
    id: str
    text: str
    spam: bool


def download(folder: Path = FOLDER) -> Path:
    """Fetch the archive and keep only the data file (read by name, never extracted as a tree)."""
    request = urllib.request.Request(URL, headers={"User-Agent": "vajranex-eval"})
    with urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:  # noqa: S310
        payload = response.read(MAX_ZIP_BYTES + 1)
    if len(payload) > MAX_ZIP_BYTES:
        raise ValueError("unexpectedly large download")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        data = archive.read(MEMBER)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / MEMBER
    target.write_bytes(data)
    return target


def available(path: Path = FILE) -> bool:
    return path.is_file()


def load(path: Path = FILE) -> list[Sms]:
    """One `Sms` per line ("ham" or "spam", a tab, the text); ids are 1-based line numbers."""
    items = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        label, _, text = line.partition("\t")
        if label not in ("ham", "spam") or not text:
            raise ValueError(f"line {number}: not a labelled SMS")
        items.append(Sms(id=f"uci-{number:04d}", text=text, spam=label == "spam"))
    return items


def split(items: list[Sms], seed: int = SEED) -> tuple[list[Sms], list[Sms]]:
    """(dev, test), stratified by label; each part in id order."""
    rng = random.Random(seed)  # noqa: S311  # seeded for reproducibility, not security
    dev: list[Sms] = []
    test: list[Sms] = []
    for spam in (False, True):
        group = sorted((s for s in items if s.spam == spam), key=lambda s: s.id)
        rng.shuffle(group)
        n_dev = round(DEV_SHARE * len(group))
        dev += group[:n_dev]
        test += group[n_dev:]
    return sorted(dev, key=lambda s: s.id), sorted(test, key=lambda s: s.id)


def checksum(path: Path = FILE) -> str:
    return file_sha256(path)


def main() -> None:
    target = download()
    items = load(target)
    spam = sum(s.spam for s in items)
    print(f"wrote {target}: {len(items)} SMS, {spam} spam, sha256 {checksum(target)}")


if __name__ == "__main__":
    main()
