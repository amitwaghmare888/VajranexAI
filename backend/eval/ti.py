"""Threat-intelligence fixtures for the evaluation (modes C and D), without network or keys.

`data/ti_listing.json` says which links the feeds "know" (see docs/EVALUATION.md, 2.4): a seeded
half of the scam links is listed as malicious (VirusTotal, and Safe Browsing for half of those),
the other scam links have no record, and links in genuine messages are recorded as clean. Generate
the listing once and commit it:

    uv run python -m eval.ti

`write_fixtures` turns the listing into fixture files in the shape `ThreatIntelService` reads
(`USE_FIXTURES=true`, `TI_FIXTURES_DIR`).
"""

import json
import random
from pathlib import Path
from typing import Any, Literal

from app.tools.identifiers import extract_identifiers
from eval.dataset import SEED, TI_LISTING_FILE, load_messages, load_sequences

COVERAGE = 0.5  # share of scam links a feed is assumed to know
Verdict = Literal["malicious", "clean"]

_VT_MALICIOUS = {"malicious": 4, "suspicious": 1, "harmless": 60, "undetected": 10, "timeout": 0}
_VT_CLEAN = {"malicious": 0, "suspicious": 0, "harmless": 70, "undetected": 5, "timeout": 0}


def links(text: str) -> list[str]:
    """Canonical URLs the identifier extractor finds in `text` (what the URL agent checks)."""
    return [i.value for i in extract_identifiers(text) if i.type == "URL"]


def make_listing(seed: int = SEED, coverage: float = COVERAGE) -> dict[str, Any]:
    """Per canonical URL: verdict (`malicious`, `clean` or None for no record) and sources."""
    scam: set[str] = set()
    genuine: set[str] = set()
    for message in load_messages():
        (scam if message.label == "scam" else genuine).update(links(message.text))
    for sequence in load_sequences():
        for chat in sequence.messages:
            scam.update(links(chat.text))
    rng = random.Random(seed)  # noqa: S311  # seeded for reproducibility, not security
    ordered = sorted(scam - genuine)
    rng.shuffle(ordered)
    listed = set(ordered[: round(coverage * len(ordered))])
    urls: dict[str, dict[str, Any]] = {}
    for url in sorted(scam | genuine):
        if url in genuine:
            urls[url] = {"verdict": "clean", "sources": ["virustotal", "safe_browsing"]}
        elif url in listed:
            sources = ["virustotal", "safe_browsing"] if rng.random() < 0.5 else ["virustotal"]
            urls[url] = {"verdict": "malicious", "sources": sources}
        else:
            urls[url] = {"verdict": None, "sources": []}
    return {"seed": seed, "coverage": coverage, "urls": urls}


def write_fixtures(listing: dict[str, Any], folder: Path) -> Path:
    """Write `virustotal.json` and `safe_browsing.json` fixture files for the listing."""
    folder.mkdir(parents=True, exist_ok=True)
    virustotal: dict[str, Any] = {}
    safe_browsing: dict[str, Any] = {}
    for url, entry in listing["urls"].items():
        verdict: Verdict | None = entry["verdict"]
        if verdict is None:
            continue
        if "virustotal" in entry["sources"]:
            stats = _VT_MALICIOUS if verdict == "malicious" else _VT_CLEAN
            virustotal[url] = {
                "status": 200,
                "body": {"data": {"type": "url", "attributes": {"last_analysis_stats": stats}}},
            }
        if "safe_browsing" in entry["sources"]:
            matches = [{"threatType": "SOCIAL_ENGINEERING", "threat": {"url": url}}]
            body = {"matches": matches} if verdict == "malicious" else {}
            safe_browsing[url] = {"status": 200, "body": body}
    for name, data in (("virustotal", virustotal), ("safe_browsing", safe_browsing)):
        (folder / f"{name}.json").write_text(
            json.dumps(data, indent=2), encoding="utf-8", newline="\n"
        )
    return folder


def load_listing(path: Path = TI_LISTING_FILE) -> dict[str, Any]:
    listing: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return listing


def main() -> None:
    listing = make_listing()
    TI_LISTING_FILE.write_text(json.dumps(listing, indent=2) + "\n", encoding="utf-8", newline="\n")
    verdicts = [e["verdict"] for e in listing["urls"].values()]
    print(
        f"wrote {TI_LISTING_FILE.name}: {verdicts.count('malicious')} malicious, "
        f"{verdicts.count('clean')} clean, {verdicts.count(None)} without a record"
    )


if __name__ == "__main__":
    main()
