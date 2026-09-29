"""`/api/v1/entities`: entity profiles."""

from fastapi import APIRouter

from app.api.deps import CurrentPrincipal, EntityServiceDep
from app.api.v1.dto.entities import EntityProfileOut

router = APIRouter(prefix="/entities", tags=["entities"])


@router.get("/{key:path}")
def entity_profile(
    key: str, principal: CurrentPrincipal, entities: EntityServiceDep
) -> EntityProfileOut:
    """Everything the workspace knows about one entity ("Phone:+919876543210"): cases, first
    and last seen, roles, threat-intelligence verdicts, related claims and evidence excerpts.
    404 for unknown keys and other workspaces' keys."""
    return EntityProfileOut.model_validate(entities.profile(principal.workspace_id, key))
