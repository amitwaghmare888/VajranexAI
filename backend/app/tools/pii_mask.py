"""Reversible PII masking applied to evidence text before it is sent to any LLM.

`mask` replaces identifiers with placeholders such as `<PHONE_1>` and returns the mapping;
`unmask` restores them in LLM output. Identifiers are found locally (regex + phonenumbers),
never by the LLM.

Detectors run in priority order on text already masked by earlier ones:
EMAIL, UPI, CARD, AADHAAR (grouped), PHONE, AADHAAR (contiguous), ACCOUNT.
Masking is recall-first: masking a harmless number costs little, leaking PII to a provider does not.
The same matched text always gets the same placeholder, so `unmask(*mask(t)) == t` for every `t`.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

import phonenumbers

from app.core.normalize import DEFAULT_PHONE_REGION, normalize_phone

PiiKind = Literal["PHONE", "EMAIL", "UPI", "ACCOUNT", "CARD", "AADHAAR"]

PLACEHOLDER_RE = re.compile(r"<(?:PHONE|EMAIL|UPI|ACCOUNT|CARD|AADHAAR)_\d+>")

# ASCII-only boundaries: Devanagari letters count as \w, and numbers are often glued to them.
_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"
)
# UPI virtual payment address: handle@psp, the PSP part has no dot (e.g. name@okaxis, 98..@ybl).
_UPI_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._-]{2,256}@[A-Za-z][A-Za-z0-9]{1,63}(?![A-Za-z0-9])"
)
# Card-shaped groupings: 4-4-4-4(-1..3), Amex 4-6-5, or 13 to 19 contiguous digits.
_CARD_RE = re.compile(
    r"(?<!\d)"
    r"(?:\d{4}([ -])\d{4}\1\d{4}\1\d{4}(?:\1\d{1,3})?|\d{4}([ -])\d{6}\2\d{5}|\d{13,19})"
    r"(?!\d)"
)
# Aadhaar: 12 digits, first digit 2-9, usually printed as 4-4-4.
_AADHAAR_GROUPED_RE = re.compile(r"(?<!\d)(?<!\d[ -])[2-9]\d{3}([ -])\d{4}\1\d{4}(?![ -]?\d)")
_AADHAAR_CONTIGUOUS_RE = re.compile(r"(?<!\d)[2-9]\d{11}(?!\d)")
# Indian mobile numbers glued to Latin text ("9876543210par"), which PhoneNumberMatcher skips.
_IN_MOBILE_RE = re.compile(r"(?<!\d)(?:(?:\+|00)?91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}(?!\d)")
# Indian bank account numbers are 9 to 18 digits; longer runs are masked too (recall-first).
_ACCOUNT_RE = re.compile(r"(?<!\d)\d{9,}(?!\d)")


@dataclass(frozen=True, slots=True)
class MaskResult:
    """Masked text plus the placeholder -> original text mapping needed by `unmask`."""

    text: str
    mapping: dict[str, str]


def mask(text: str) -> MaskResult:
    """Replace phones, emails, UPI IDs, card, Aadhaar and account numbers with placeholders.

    Placeholder-looking tokens already present in `text` (evidence is adversarial) are never
    reused, so `unmask` cannot confuse them with generated ones.
    """
    return _Masker(text).run()


def unmask(text: str, mapping: dict[str, str]) -> str:
    """Restore placeholders from `mapping`; unknown placeholder-like tokens are left as they are."""
    return PLACEHOLDER_RE.sub(lambda m: mapping.get(m.group(0), m.group(0)), text)


def unmask_json(node: Any, mapping: dict[str, str]) -> Any:
    """`unmask` every string inside a JSON-like tree of dicts, lists and scalars."""
    if isinstance(node, str):
        return unmask(node, mapping)
    if isinstance(node, list):
        return [unmask_json(item, mapping) for item in node]
    if isinstance(node, dict):
        return {key: unmask_json(item, mapping) for key, item in node.items()}
    return node


def _luhn_valid(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2 == 1:
            value = value * 2 - 9 if value > 4 else value * 2
        total += value
    return total % 10 == 0


class _Masker:
    """Holds the placeholder state for one `mask` call."""

    def __init__(self, text: str) -> None:
        self._text = text
        self._reserved = set(PLACEHOLDER_RE.findall(text))
        self._mapping: dict[str, str] = {}
        self._by_raw: dict[tuple[PiiKind, str], str] = {}
        self._counters: dict[PiiKind, int] = {}

    def run(self) -> MaskResult:
        text = self._text
        text = _EMAIL_RE.sub(self._fixed("EMAIL"), text)
        text = _UPI_RE.sub(self._fixed("UPI"), text)
        text = _CARD_RE.sub(self._card, text)
        text = _AADHAAR_GROUPED_RE.sub(self._fixed("AADHAAR"), text)
        text = self._phones(text)
        text = _IN_MOBILE_RE.sub(self._mobile, text)
        text = _AADHAAR_CONTIGUOUS_RE.sub(self._fixed("AADHAAR"), text)
        text = _ACCOUNT_RE.sub(self._fixed("ACCOUNT"), text)
        return MaskResult(text=text, mapping=dict(self._mapping))

    def _placeholder(self, kind: PiiKind, raw: str) -> str:
        existing = self._by_raw.get((kind, raw))
        if existing is not None:
            return existing
        index = self._counters.get(kind, 0)
        while True:
            index += 1
            placeholder = f"<{kind}_{index}>"
            if placeholder not in self._reserved:
                break
        self._counters[kind] = index
        self._by_raw[(kind, raw)] = placeholder
        self._mapping[placeholder] = raw
        return placeholder

    def _fixed(self, kind: PiiKind) -> Callable[[re.Match[str]], str]:
        return lambda match: self._placeholder(kind, match.group(0))

    def _card(self, match: re.Match[str]) -> str:
        raw = match.group(0)
        digits = re.sub(r"\D", "", raw)
        return self._placeholder("CARD" if _luhn_valid(digits) else "ACCOUNT", raw)

    def _mobile(self, match: re.Match[str]) -> str:
        raw = match.group(0)
        return self._placeholder("PHONE", raw) if normalize_phone(raw) else raw

    def _phones(self, text: str) -> str:
        """Mask numbers found by libphonenumber (valid numbers in any common Indian format)."""
        pieces: list[str] = []
        cursor = 0
        for found in phonenumbers.PhoneNumberMatcher(text, DEFAULT_PHONE_REGION):
            pieces.append(text[cursor : found.start])
            pieces.append(self._placeholder("PHONE", found.raw_string))
            cursor = found.end
        pieces.append(text[cursor:])
        return "".join(pieces)
