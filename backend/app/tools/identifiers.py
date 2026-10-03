"""Local identifier extraction: phones, emails, URLs and domains, UPI IDs, bank accounts, amounts.

Deterministic and offline (identifiers are never extracted by the LLM). Every value is
normalised with `core.normalize`, so the same phone or domain always gets the same graph key.
Spans never overlap: an email is not also read as a URL, a UPI ID or a phone.
"""

import re
from dataclasses import dataclass

import phonenumbers

from app.core.normalize import (
    DEFAULT_PHONE_REGION,
    canonical_url,
    normalize_email,
    normalize_phone,
    registered_domain,
)
from app.core.schemas import EntityType
from app.tools.pii_mask import EMAIL_RE, IN_MOBILE_RE, UPI_RE

_URL_RE = re.compile(
    r"(?:https?://|hxxps?://|www\.)[^\s<>\"']+"
    r"|\b[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*"
    # Bare links (no scheme) only on these TLDs: common ones, Telegram (t.me), shorteners
    # (bit.ly, goo.gl, cutt.ly) and cheap TLDs scam sites favour.
    r"\.(?:com|in|co\.in|net|org|co|xyz|top|info|online|site|link|app|io|shop|live|club"
    r"|me|ly|gl|cc|biz|vip|store|website|space|icu)"
    r"(?:/[^\s<>\"']*)?(?![a-z0-9@-])",
    re.IGNORECASE,
)
_ACCOUNT_RE = re.compile(r"(?:a/c|acct|account|khata|खाता)\D{0,20}?(\d{9,18})(?!\d)", re.IGNORECASE)
_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s?(\d[\d,]*(?:\.\d{1,2})?)"
    r"|(\d[\d,]*(?:\.\d{1,2})?)\s?(?:rupees|rupaye|रुपये)",
    re.IGNORECASE,
)
_BALANCE_BEFORE = re.compile(r"\b(?:bal|balance)\b\W*$", re.IGNORECASE)
_TRAILING_PUNCT = ".,;:!?)]}'\""


@dataclass(frozen=True, slots=True)
class Identifier:
    type: EntityType
    value: str  # normalised
    raw: str  # as written
    start: int
    end: int


class _Spans:
    """Accepts a span only if it does not overlap one already taken."""

    def __init__(self) -> None:
        self._taken: list[tuple[int, int]] = []

    def take(self, start: int, end: int) -> bool:
        if any(start < e and s < end for s, e in self._taken):
            return False
        self._taken.append((start, end))
        return True


def extract_identifiers(text: str) -> list[Identifier]:
    """All identifiers in `text`, in order of appearance, one entry per occurrence."""
    spans = _Spans()
    found: list[Identifier] = []

    def add(kind: EntityType, value: str | None, start: int, end: int) -> None:
        if value and spans.take(start, end):
            found.append(Identifier(kind, value, text[start:end], start, end))

    for m in EMAIL_RE.finditer(text):
        add("Email", normalize_email(m.group(0)), m.start(), m.end())
    for m in UPI_RE.finditer(text):
        add("Account", m.group(0).lower(), m.start(), m.end())
    for m in _URL_RE.finditer(text):
        raw = m.group(0).rstrip(_TRAILING_PUNCT)
        url = canonical_url(raw)
        if url and registered_domain(url):
            add("URL", url, m.start(), m.start() + len(raw))
    for m in _ACCOUNT_RE.finditer(text):
        add("Account", m.group(1), m.start(1), m.end(1))
    for pm in phonenumbers.PhoneNumberMatcher(text, DEFAULT_PHONE_REGION):
        add("Phone", normalize_phone(pm.raw_string), pm.start, pm.end)
    for m in IN_MOBILE_RE.finditer(text):
        add("Phone", normalize_phone(m.group(0)), m.start(), m.end())
    for m in _AMOUNT_RE.finditer(text):
        if _BALANCE_BEFORE.search(text[max(0, m.start() - 16) : m.start()]):
            continue  # an account balance ("Avl Bal Rs 23,410.55") is no transaction
        digits = (m.group(1) or m.group(2)).replace(",", "")
        add("Transaction", f"INR {digits}", m.start(), m.end())
    found.sort(key=lambda item: item.start)
    return found


def domain_of(url: str) -> str | None:
    """Registered domain of a canonical URL (the `Domain` node a `URL` is HOSTED_ON)."""
    return registered_domain(url)
