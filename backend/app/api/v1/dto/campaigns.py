"""Response bodies of `/api/v1/campaigns`."""

from typing import Literal

from pydantic import BaseModel

from app.api.v1.dto.cases import PredictedStageOut
from app.api.v1.dto.common import UtcDatetime
from app.services.campaign_service import Campaign


class CampaignCaseOut(BaseModel):
    id: str
    reference: str
    title: str
    risk_level: str | None
    current_stage: str | None
    predicted_next: list[PredictedStageOut]
    created_at: UtcDatetime
    updated_at: UtcDatetime


class SharedIdentifierOut(BaseModel):
    key: str
    type: str
    # Phones masked, links and domains defanged.
    label: str
    # Member cases whose evidence mentions it.
    case_count: int


class CampaignLinkOut(BaseModel):
    """Why two member cases are in the campaign."""

    a: str
    b: str
    reason: Literal["identifier", "text"]
    # The shared identifier (masked or defanged) for identifier links; None for text links.
    label: str | None
    # 1.0 for a shared identifier, the TF-IDF cosine for similar messages.
    score: float


class CampaignOut(BaseModel):
    # Stable while the member cases stay the same.
    id: str
    # The organisation most member cases name, else the most shared domain.
    name: str
    # The highest risk among the member cases.
    risk: str | None
    cases: list[CampaignCaseOut]
    shared_identifiers: list[SharedIdentifierOut]
    # Case pairs linked by a shared identifier, and by similar evidence text (TF-IDF cosine).
    identifier_links: int
    text_links: int
    links: list[CampaignLinkOut]
    # The most common current stage of the member cases, and the count per stage.
    dominant_stage: str | None
    stage_distribution: dict[str, int]
    first_seen: UtcDatetime
    last_seen: UtcDatetime
    active_days: int

    @classmethod
    def of(cls, campaign: Campaign) -> "CampaignOut":
        labels = {s.key: s.label for s in campaign.shared_identifiers}
        return cls(
            id=campaign.id,
            name=campaign.name,
            risk=campaign.risk,
            cases=[
                CampaignCaseOut(
                    id=c.id,
                    reference=c.reference,
                    title=c.title,
                    risk_level=c.risk_level,
                    current_stage=c.current_stage,
                    predicted_next=[
                        PredictedStageOut.model_validate(p) for p in c.predicted_next_json
                    ],
                    created_at=c.created_at,
                    updated_at=c.updated_at,
                )
                for c in campaign.cases
            ],
            shared_identifiers=[
                SharedIdentifierOut(key=s.key, type=s.type, label=s.label, case_count=s.case_count)
                for s in campaign.shared_identifiers
            ],
            identifier_links=campaign.identifier_links,
            text_links=campaign.text_links,
            links=[
                CampaignLinkOut(
                    a=link.a,
                    b=link.b,
                    reason=link.reason,
                    label=labels.get(link.key) if link.key else None,
                    score=round(link.score, 2),
                )
                for link in campaign.group.links
            ],
            dominant_stage=campaign.dominant_stage,
            stage_distribution=campaign.stage_distribution,
            first_seen=campaign.first_seen,
            last_seen=campaign.last_seen,
            active_days=campaign.active_days,
        )
