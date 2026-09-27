"""Optional LLM extraction for the text agent: organisations, sender roles, scam indicators.

Identifiers are never taken from the LLM (they come from `tools/identifiers.py`). Everything the
LLM proposes must quote a verbatim span of the evidence; items whose span is not in the text
are dropped (specialized-agent skill: no span, no signal).
"""

import re
from typing import Literal

from pydantic import BaseModel, Field

LlmIndicator = Literal[
    "urgency",
    "payment_request",
    "credential_request",
    "off_platform",
    "impersonation",
    "unrealistic_offer",
    "threat",
]

TASK = (
    "From the evidence text, list: (1) organisations the sender claims to be or to represent; "
    "(2) roles the sender claims (for example 'HR manager'); (3) scam indicators, each with its "
    "type. For every item copy the exact words from the text into evidence_span. Leave a list "
    "empty when the text does not support it."
)

_SPACES = re.compile(r"\s+")


class SpanItem(BaseModel):
    value: str = Field(max_length=120)
    evidence_span: str = Field(max_length=300)


class IndicatorItem(BaseModel):
    indicator: LlmIndicator
    evidence_span: str = Field(max_length=300)


class TextExtraction(BaseModel):
    organizations: list[SpanItem] = Field(default_factory=list, max_length=5)
    sender_roles: list[SpanItem] = Field(default_factory=list, max_length=5)
    scam_indicators: list[IndicatorItem] = Field(default_factory=list, max_length=10)


def _norm(text: str) -> str:
    return _SPACES.sub(" ", text).strip().casefold()


def span_in_text(span: str, text: str) -> bool:
    """True when `span` occurs in `text`, ignoring case and whitespace differences."""
    needle = _norm(span)
    return bool(needle) and needle in _norm(text)


def verified(extraction: TextExtraction, text: str) -> TextExtraction:
    """Keep only items whose evidence span really occurs in the text."""
    return TextExtraction(
        organizations=[o for o in extraction.organizations if span_in_text(o.evidence_span, text)],
        sender_roles=[r for r in extraction.sender_roles if span_in_text(r.evidence_span, text)],
        scam_indicators=[
            i for i in extraction.scam_indicators if span_in_text(i.evidence_span, text)
        ],
    )
