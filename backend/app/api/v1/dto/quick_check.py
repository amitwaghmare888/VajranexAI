"""Request and response bodies for `/api/v1/quick-check`."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.api.v1.dto.common import UtcDatetime
from app.core.normalize import safe_label
from app.core.schemas import ReportPrediction, ReportStage
from app.services.quick_check_service import QuickCheckResult

# Request bound only; the configured limit (QUICK_CHECK_MAX_CHARS) is checked by the service so
# it can answer with a readable message.
TEXT_MAX_LENGTH = 20_000


class QuickCheckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=TEXT_MAX_LENGTH)


class QuickCheckSupportOut(BaseModel):
    """Why a claim was raised: the tool, its source family and the matched words, if any."""

    tool: str
    family: str
    excerpt: str | None


class QuickCheckClaimOut(BaseModel):
    statement: str
    status: Literal["CONFIRMED", "INFERRED", "CONTEXT"]
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    confidence: float
    stage: str | None
    independent_sources: int  # distinct source families behind the claim
    support: list[QuickCheckSupportOut]


class QuickCheckIdentifierOut(BaseModel):
    """An extracted identifier: phones masked, links and domains defanged."""

    type: str
    safe_value: str
    threat_intel: dict[str, str]
    other_case_count: int  # other cases of the workspace that mention it


class WatchlistHitOut(BaseModel):
    type: str
    safe_value: str
    status: str


class QuickCheckOut(BaseModel):
    """The same assessment an investigation of this text would give, without the case."""

    checked_at: UtcDatetime
    input_kind: Literal["text", "url"]
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    risk_rationale: list[str]
    current_stage: ReportStage | None
    predicted_next: list[ReportPrediction]
    claims: list[QuickCheckClaimOut]
    identifiers: list[QuickCheckIdentifierOut]
    watchlist_matches: list[WatchlistHitOut]
    recommended_actions: list[str]
    limitations: list[str]

    @classmethod
    def of(cls, result: QuickCheckResult) -> "QuickCheckOut":
        report = result.report
        return cls(
            checked_at=report.generated_at,
            input_kind=result.input_kind,
            risk_level=report.risk_level,
            risk_rationale=report.risk_rationale,
            current_stage=report.current_stage,
            predicted_next=report.predicted_next,
            claims=[
                QuickCheckClaimOut(
                    statement=claim.statement,
                    status=claim.status,
                    severity=claim.severity,
                    confidence=claim.confidence,
                    stage=claim.stage,
                    independent_sources=len({s.family for s in claim.support}),
                    support=[
                        QuickCheckSupportOut(tool=s.tool, family=s.family, excerpt=s.excerpt)
                        for s in claim.support
                    ],
                )
                for claim in report.claims
            ],
            identifiers=[
                QuickCheckIdentifierOut(
                    type=item.type,
                    safe_value=safe_label(
                        item.type, item.value if item.type in ("URL", "Domain") else item.label
                    ),
                    threat_intel=item.threat_intel,
                    other_case_count=len(item.other_case_ids),
                )
                for item in report.identifiers
            ],
            watchlist_matches=[
                WatchlistHitOut(type=hit.entity_type, safe_value=hit.safe_value, status=hit.status)
                for hit in result.watchlist
            ],
            recommended_actions=report.recommended_actions,
            limitations=report.limitations,
        )
