"""WhatsApp chat export parser (Android and iOS `.txt` exports).

Handles:
- Android: `12/09/2026, 10:15 - Sender: text` with 24-hour or 12-hour times (`10:15 am`, with
  a normal or narrow no-break space, `a.m.`, Hindi `पूर्वाह्न`/`अपराह्न`).
- iOS: `[12/09/26, 10:15:32 AM] Sender: text`, often with invisible direction marks.
- Day-first (Indian) or month-first dates: decided once per file from dates that only fit one
  order; day-first when both fit.
- Multi-line messages (continuation lines join the previous message), media placeholders
  (`<Media omitted>`, `image omitted`, `<attached: ...>`, `... (file attached)`, deleted
  messages) and system lines without a sender (encryption notices, group events).
Sender names and text are kept as written (English, Hindi, Hinglish).
"""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

# Invisible direction marks and BOMs that iOS exports put around names and times.
_MARKS = dict.fromkeys((0x200E, 0x200F, 0x202A, 0x202B, 0x202C, 0xFEFF))
# Narrow and plain no-break spaces (newer Android exports put one before "am" or "pm").
_SPACES = {0x202F: " ", 0x00A0: " "}
_AM = r"am|a\.m\.|पूर्वाह्न"
_PM = r"pm|p\.m\.|अपराह्न"
_DATE = r"(?P<a>\d{1,2})[/.\-](?P<b>\d{1,2})[/.\-](?P<y>\d{2,4})"
_TIME = r"(?P<h>\d{1,2}):(?P<m>\d{2})(?::(?P<s>\d{2}))?(?:\s?(?P<ampm>" + _AM + "|" + _PM + "))?"
ANDROID = re.compile(r"^" + _DATE + r",?\s+" + _TIME + r"\s+-\s+(?P<rest>.*)$", re.IGNORECASE)
IOS = re.compile(r"^\[" + _DATE + r",?\s+" + _TIME + r"\]\s+(?P<rest>.*)$", re.IGNORECASE)
_SENDER = re.compile(r"^(?P<sender>[^:]{1,80}?):\s(?P<text>.*)$", re.DOTALL)
_MEDIA = (
    (re.compile(r"^<media omitted>$", re.I), "media"),
    (re.compile(r"^(image|video|audio|sticker|gif|document|contact card) omitted$", re.I), None),
    (re.compile(r"^<attached: .+>$", re.I), "attachment"),
    (re.compile(r"^.+ \(file attached\)$", re.I), "attachment"),
    (re.compile(r"^(this message was deleted|you deleted this message)$", re.I), "deleted"),
)
MAX_SENDER_LENGTH = 80


@dataclass(frozen=True, slots=True)
class ChatMessage:
    index: int
    sender: str
    timestamp: datetime
    text: str
    media: str | None  # "image", "audio", "attachment", "deleted", ... when a placeholder
    line: int  # 1-based line of the header in the export


@dataclass(frozen=True, slots=True)
class ChatExport:
    format: str  # "whatsapp_android" or "whatsapp_ios"
    day_first: bool
    messages: list[ChatMessage]
    system_lines: int

    @property
    def participants(self) -> list[str]:
        return list(dict.fromkeys(m.sender for m in self.messages))


@dataclass
class _Header:
    line: int
    a: int
    b: int
    year: int
    hour: int
    minute: int
    second: int
    rest: str


def parse(text: str, utc_offset_minutes: int = 330) -> ChatExport | None:
    """Parse an export; None when fewer than two lines look like WhatsApp message headers.

    Times are wall-clock times of the exporting phone, read at `utc_offset_minutes` (IST by
    default) and returned timezone-aware.
    """
    lines = text.translate(_MARKS).translate(_SPACES).splitlines()
    fmt, pattern = _detect_format(lines)
    if pattern is None:
        return None
    entries: list[tuple[_Header, list[str]]] = []
    for number, line in enumerate(lines, start=1):
        match = pattern.match(line.strip())
        if match:
            entries.append((_header(match, number), []))
        elif entries:
            entries[-1][1].append(line)
    day_first = _day_first([header for header, _ in entries])
    zone = timezone(timedelta(minutes=utc_offset_minutes))
    messages: list[ChatMessage] = []
    system = 0
    for header, continuation in entries:
        body = "\n".join([header.rest, *continuation]).strip()
        sender = _SENDER.match(body)
        stamp = _timestamp(header, day_first, zone)
        if sender is None or stamp is None:
            system += 1
            continue
        message_text = sender["text"].strip()
        messages.append(
            ChatMessage(
                index=len(messages),
                sender=sender["sender"].strip()[:MAX_SENDER_LENGTH],
                timestamp=stamp,
                text=message_text,
                media=_media(message_text),
                line=header.line,
            )
        )
    return ChatExport(fmt, day_first, messages, system) if messages else None


def _detect_format(lines: list[str]) -> tuple[str, re.Pattern[str] | None]:
    counts = {"whatsapp_android": 0, "whatsapp_ios": 0}
    for line in lines[:200]:
        stripped = line.strip()
        if ANDROID.match(stripped):
            counts["whatsapp_android"] += 1
        elif IOS.match(stripped):
            counts["whatsapp_ios"] += 1
    fmt = max(counts, key=lambda key: counts[key])
    if counts[fmt] < 2:
        return fmt, None
    return fmt, ANDROID if fmt == "whatsapp_android" else IOS


def _header(match: re.Match[str], line: int) -> _Header:
    hour = int(match["h"])
    ampm = (match["ampm"] or "").lower()
    if ampm and re.fullmatch(_PM, ampm):
        hour = hour % 12 + 12
    elif ampm:
        hour = hour % 12
    year = int(match["y"])
    return _Header(
        line=line,
        a=int(match["a"]),
        b=int(match["b"]),
        year=year + 2000 if year < 100 else year,
        hour=hour,
        minute=int(match["m"]),
        second=int(match["s"] or 0),
        rest=match["rest"],
    )


def _day_first(headers: list[_Header]) -> bool:
    """Month-first only when some date cannot be day-first (its second number exceeds 12)."""
    if any(h.a > 12 for h in headers):
        return True
    return not any(h.b > 12 for h in headers)


def _timestamp(header: _Header, day_first: bool, zone: timezone) -> datetime | None:
    day, month = (header.a, header.b) if day_first else (header.b, header.a)
    try:
        return datetime(
            header.year, month, day, header.hour, header.minute, header.second, tzinfo=zone
        )
    except ValueError:
        return None


def _media(text: str) -> str | None:
    for pattern, label in _MEDIA:
        match = pattern.match(text)
        if match:
            return label or match.group(1).lower()
    return None
