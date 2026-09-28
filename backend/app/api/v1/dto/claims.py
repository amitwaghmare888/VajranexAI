"""Request and response bodies for claims and their corroboration chains."""

from typing import Literal

from pydantic import BaseModel

from app.api.v1.dto.common import UtcDatetime
from app.repositories.models import ClaimFeedback
from app.services.claims_service import ChainLink, ClaimView


class ExcerptOut(BaseModel):
    """Evidence text around the matched span. Render it as text; highlight
    `text[highlight_start:highlight_end]`."""

    text: str
    highlight_start: int
    highlight_end: int


class ChainLinkOut(BaseModel):
    artifact_id: str
    family: str
    weight: float
    tool: str
    source: str
    verdict: str
    ran_at: UtcDatetime
    evidence_id: str | None
    evidence_name: str | None
    evidence_sha256: str | None
    excerpt: ExcerptOut | None

    @classmethod
    def of(cls, link: ChainLink) -> "ChainLinkOut":
        excerpt = link.excerpt
        return cls(
            artifact_id=link.artifact_id,
            family=link.family,
            weight=link.weight,
            tool=link.tool,
            source=link.source,
            verdict=link.verdict,
            ran_at=link.ran_at,
            evidence_id=link.evidence_id,
            evidence_name=link.evidence_name,
            evidence_sha256=link.evidence_sha256,
            excerpt=ExcerptOut(
                text=excerpt.text,
                highlight_start=excerpt.highlight_start,
                highlight_end=excerpt.highlight_end,
            )
            if excerpt
            else None,
        )


class FeedbackOut(BaseModel):
    verdict: Literal["confirmed", "rejected"]
    user_name: str
    created_at: UtcDatetime

    @classmethod
    def of(cls, row: ClaimFeedback, user_name: str) -> "FeedbackOut":
        return cls(
            verdict=row.verdict,  # type: ignore[arg-type]  # validated when stored
            user_name=user_name,
            created_at=row.created_at,
        )


class ClaimOut(BaseModel):
    id: str
    template_id: str | None
    statement: str
    status: Literal["CONFIRMED", "INFERRED", "CONTEXT"]
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    confidence: float
    stage: str | None
    mitre_ids: list[str]
    families: int  # independent families behind the claim
    chain: list[ChainLinkOut]
    feedback: FeedbackOut | None

    @classmethod
    def of(cls, view: ClaimView) -> "ClaimOut":
        claim = view.claim
        return cls(
            id=claim.id,
            template_id=claim.template_id,
            statement=claim.statement,
            status=claim.status,  # type: ignore[arg-type]  # validated when stored
            severity=claim.severity,  # type: ignore[arg-type]  # validated when stored
            confidence=claim.confidence,
            stage=claim.stage_id,
            mitre_ids=claim.mitre_ids_json,
            families=len({link.family for link in view.chain}),
            chain=[ChainLinkOut.of(link) for link in view.chain],
            feedback=feedback_out(view.feedback),
        )


def feedback_out(feedback: tuple[ClaimFeedback, str] | None) -> FeedbackOut | None:
    return FeedbackOut.of(*feedback) if feedback else None


class FeedbackIn(BaseModel):
    verdict: Literal["confirmed", "rejected"]
