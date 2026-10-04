"""PDF metadata: dates and anomaly rules for the document agent (signal family "document").

An anomaly explains, it does not accuse: a fake offer letter is often made in a consumer
editor or converter, edited after the fact, or stripped of metadata, but so are some genuine
documents. Confidences are therefore low to moderate and hand-set (to be calibrated).
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone

from app.core.schemas import Severity
from app.core.text import plural

_PDF_DATE = re.compile(
    r"^D:(?P<y>\d{4})(?P<mo>\d{2})?(?P<d>\d{2})?(?P<h>\d{2})?(?P<mi>\d{2})?(?P<s>\d{2})?"
    r"(?P<tz>[Zz]|[+-]\d{2}'?\d{2}'?)?"
)
# Consumer editors and online converters rarely used for company letterheads.
CONSUMER_TOOLS = (
    "ilovepdf",
    "smallpdf",
    "pdf24",
    "sejda",
    "pdfcandy",
    "canva",
    "online2pdf",
    "pdfescape",
    "docfly",
    "soda pdf",
    "camscanner",
    "wps",
)
EDITED_AFTER = timedelta(days=1)
FUTURE_SLACK = timedelta(days=1)


@dataclass(frozen=True, slots=True)
class DocumentAnomaly:
    name: str
    detail: str
    severity: Severity
    confidence: float
    field: str  # the metadata field it comes from (cited as the artifact span)


def parse_pdf_date(value: str | None) -> datetime | None:
    """`D:20260912101500+05'30'` (PDF 32000 date) as an aware datetime; None if unreadable."""
    if not value:
        return None
    match = _PDF_DATE.match(value.strip())
    if not match:
        return None
    zone = UTC
    tz = match["tz"]
    if tz and tz not in ("Z", "z"):
        digits = tz[1:].replace("'", "")
        offset = timedelta(hours=int(digits[:2]), minutes=int(digits[2:4] or 0))
        zone = timezone(offset if tz[0] == "+" else -offset)
    try:
        return datetime(
            int(match["y"]),
            int(match["mo"] or 1),
            int(match["d"] or 1),
            int(match["h"] or 0),
            int(match["mi"] or 0),
            int(match["s"] or 0),
            tzinfo=zone,
        )
    except ValueError:
        return None


def anomalies(metadata: dict[str, str], now: datetime) -> list[DocumentAnomaly]:
    """Metadata anomalies of one PDF, most telling first."""
    found: list[DocumentAnomaly] = []
    created = parse_pdf_date(metadata.get("CreationDate"))
    modified = parse_pdf_date(metadata.get("ModDate"))
    if created and modified and modified < created:
        found.append(
            DocumentAnomaly(
                "modified_before_created",
                "The modification date is earlier than the creation date (dates were altered).",
                "MEDIUM",
                0.6,
                "ModDate",
            )
        )
    elif created and modified and modified - created > EDITED_AFTER:
        days = (modified - created).days
        found.append(
            DocumentAnomaly(
                "edited_after_creation",
                f"The document was modified {plural(days, 'day')} after it was created.",
                "LOW",
                0.4,
                "ModDate",
            )
        )
    if created and created > now + FUTURE_SLACK:
        found.append(
            DocumentAnomaly(
                "future_creation_date",
                "The creation date is in the future.",
                "MEDIUM",
                0.6,
                "CreationDate",
            )
        )
    for field in ("Producer", "Creator"):
        value = metadata.get(field, "").casefold()
        tool = next((t for t in CONSUMER_TOOLS if t in value), None)
        if tool:
            found.append(
                DocumentAnomaly(
                    "consumer_tool",
                    f"Made or edited with {metadata[field]}, uncommon for company letters.",
                    "LOW",
                    0.45,
                    field,
                )
            )
            break
    if not any(metadata.get(f) for f in ("Producer", "Creator", "CreationDate")):
        found.append(
            DocumentAnomaly(
                "metadata_removed",
                "The document carries no producer, creator or creation date.",
                "LOW",
                0.35,
                "Info",
            )
        )
    return found
