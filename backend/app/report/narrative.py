"""LLM narrative for the case report, fact-checked, with the template as the fallback.

The LLM (`vx-narrate`) sees only the structured report. Every phone, URL, email, UPI ID,
account or amount in its text must appear in the report's identifiers or its own text (a bare
domain may match a reported Domain or the host of a reported URL), and the text must stay
within the word limit; otherwise it is regenerated once, then the template is used.
"""

import json
from urllib.parse import urlsplit

import structlog
from pydantic import BaseModel, Field

from app.core.schemas import CaseReport
from app.infra.llm import LlmClient
from app.tools.identifiers import Identifier, extract_identifiers

logger = structlog.get_logger(__name__)

MAX_WORDS = 180
_WORD_SLACK = 20  # the model counts words loosely; far beyond this is rejected
TASK = (
    f"Write a formal summary of at most {MAX_WORDS} words for a cyber-fraud investigator, "
    "using only the facts in this case report. Do not add facts, identifiers or amounts that "
    "are not in the report. Describe predicted stages as assessments, not certainties. "
    "Recommend only the report's recommended_actions; at low risk do not advise freezing "
    "accounts or reporting the case."
)
MAX_CLAIMS = 8
MAX_ACTIONS = 3
# Models often write typographic hyphens and spaces inside domains and amounts
# ("bitprofit<U+2011>india.xyz"); read and stored as ASCII so identifiers match and copy cleanly.
_HYPHENS = (0x2010, 0x2011, 0x2012, 0x2013, 0x2212)
_NO_BREAK_SPACES = (0x00A0, 0x202F)
_ASCII_PUNCT = dict.fromkeys(_HYPHENS, "-") | dict.fromkeys(_NO_BREAK_SPACES, " ")
RETRY_NOTE = " A previous draft added details that are not in the report: use only the report."


class Narrative(BaseModel):
    summary: str = Field(max_length=2000)


def report_facts(report: CaseReport) -> str:
    """A compact fact sheet of the structured report for the LLM (well under the prompt limit;
    support excerpts and artifact ids are left out)."""
    stage = report.current_stage
    facts = {
        "risk_level": report.risk_level,
        "risk_rationale": report.risk_rationale,
        "current_stage": f"{stage.name} (confidence {stage.confidence:.2f})" if stage else None,
        "predicted_next": [
            f"{p.name} ({p.probability:.2f}): {'; '.join(p.because)}" for p in report.predicted_next
        ],
        "claims": [
            f"{c.status} {c.confidence:.2f}: {c.statement}" for c in report.claims[:MAX_CLAIMS]
        ],
        "identifiers": [f"{i.type}: {i.label}" for i in report.identifiers],
        "recommended_actions": report.recommended_actions[:MAX_ACTIONS],
        "limitations": report.limitations,
    }
    return json.dumps(facts, ensure_ascii=False, separators=(",", ":"))


def fact_check(text: str, report: CaseReport) -> bool:
    """True when every identifier in `text` is one of the report's, and the length is fine.

    A rejection is logged with its reason only (never the text).
    """
    words = len(text.split())
    if words > MAX_WORDS + _WORD_SLACK:
        logger.warning("narrative_rejected", reason="too_long", words=words)
        return False
    known = {i.value for i in report.identifiers}
    # Identifiers written in the report's own text (e.g. cybercrime.gov.in in an action).
    known |= {item.value for item in extract_identifiers(report_facts(report))}
    # A bare domain in prose ("bitprofit-india.xyz") is read as the URL "http://<domain>/";
    # it is a known fact when the report names that host as a Domain or as a URL's host.
    hosts = {i.value for i in report.identifiers if i.type == "Domain"}
    hosts |= {_host(i.value) for i in report.identifiers if i.type == "URL"}
    unknown = [
        item.type
        for item in extract_identifiers(text)
        if item.value not in known and not (_is_bare_host(item) and _host(item.value) in hosts)
    ]
    if unknown:
        logger.warning("narrative_rejected", reason="unknown_identifier", types=unknown)
        return False
    return True


def _is_bare_host(item: Identifier) -> bool:
    return item.type == "URL" and "/" not in item.raw and "@" not in item.raw


def _host(url: str) -> str:
    return urlsplit(url).hostname or ""


async def write_narrative(llm: LlmClient, report: CaseReport) -> CaseReport:
    """Return the report with an LLM narrative, or unchanged (template) when that fails."""
    facts = report_facts(report)
    for task in (TASK, TASK + RETRY_NOTE):
        result = await llm.structured(task, facts, Narrative, combo=llm.narrate_combo)
        if result.value is None:
            return report
        text = result.value.summary.strip().translate(_ASCII_PUNCT)
        if text and fact_check(text, report):
            return report.model_copy(
                update={
                    "narrative": text,
                    "narrative_source": "llm",
                    "narrative_model": result.meta.model,
                }
            )
    return report
