"""`/api/v1/campaigns`: groups of cases linked by shared identifiers or similar text."""

from fastapi import APIRouter

from app.api.deps import CampaignServiceDep, CurrentPrincipal
from app.api.v1.dto.campaigns import CampaignOut
from app.api.v1.dto.graph import GraphOut

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


@router.get("")
def list_campaigns(principal: CurrentPrincipal, campaigns: CampaignServiceDep) -> list[CampaignOut]:
    """Campaigns of the workspace (highest risk first, then largest). Only cases at MEDIUM risk
    or above take part, so benign cases never join one."""
    return [CampaignOut.of(c) for c in campaigns.detect(principal.workspace_id)]


@router.get("/{campaign_id}/graph")
def campaign_graph(
    campaign_id: str, principal: CurrentPrincipal, campaigns: CampaignServiceDep
) -> GraphOut:
    """The member cases and the identifiers they share (SHARES), plus SIMILAR_TEXT links."""
    return GraphOut.model_validate(campaigns.graph(principal.workspace_id, campaign_id))
