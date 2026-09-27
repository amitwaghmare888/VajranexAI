"""LLM narrative for the case report, fact-checked, with the template as the fallback.

The LLM (`vx-narrate`) sees only the structured report. Every phone, URL, email, UPI ID,
account or amount in its text must appear in the report's identifiers, and the text must stay
within the word limit; otherwise it is regenerated once, then the template is used.
"""

import json

from pydantic import BaseModel, Field

from app.core.schemas import CaseReport
from app.infra.llm import LlmClient
from app.tools.identifiers import extract_identifiers

MAX_WORDS = 180
_WORD_SLACK = 20  # the model counts words loosely; far beyond this is rejected
TASK = (
    f"Write a formal summary of at most {MAX_WORDS} words for a cyber-fraud investigator, "
    "using only the facts in this case report. Do not add facts, identifiers or amounts that "
    "are not in the report. Describe predicted stages as assessments, not certainties."
)
RETRY_NOTE = " A previous draft added details that are not in the report: use only the report."


class Narrative(BaseModel):
    summary: str = Field(max_length=2000)


def report_facts(report: CaseReport) -> str:
    """The structured fields the LLM may use (no previous narrative)."""
    data = report.model_dump(
        mode="json", exclude={"narrative", "narrative_source", "narrative_model", "generated_at"}
    )
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def fact_check(text: str, report: CaseReport) -> bool:
    """True when every identifier in `text` is one of the report's, and the length is fine."""
    if len(text.split()) > MAX_WORDS + _WORD_SLACK:
        return False
    known = {i.value for i in report.identifiers}
    return all(item.value in known for item in extract_identifiers(text))


async def write_narrative(llm: LlmClient, report: CaseReport) -> CaseReport:
    """Return the report with an LLM narrative, or unchanged (template) when that fails."""
    facts = report_facts(report)
    for task in (TASK, TASK + RETRY_NOTE):
        result = await llm.structured(task, facts, Narrative, combo=llm.narrate_combo)
        if result.value is None:
            return report
        text = result.value.summary.strip()
        if text and fact_check(text, report):
            return report.model_copy(
                update={
                    "narrative": text,
                    "narrative_source": "llm",
                    "narrative_model": result.meta.model,
                }
            )
    return report
