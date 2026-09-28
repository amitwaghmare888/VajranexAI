"""`/api/v1/cases/{case_id}/claims` and `/api/v1/claims/{claim_id}/feedback`."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import ClaimsServiceDep, ClientIpDep, CurrentPrincipal, require_role
from app.api.v1.dto.claims import ClaimOut, FeedbackIn, FeedbackOut
from app.services.auth_service import Principal

router = APIRouter(tags=["claims"])

Editor = Annotated[Principal, Depends(require_role("admin", "investigator"))]


@router.get("/cases/{case_id}/claims")
def list_claims(
    case_id: str, principal: CurrentPrincipal, claims: ClaimsServiceDep
) -> list[ClaimOut]:
    """Claims of the latest succeeded run, highest confidence first, each with its
    corroboration chain (source, verdict, run time, artifact, evidence SHA-256 and excerpt)
    and the newest investigator feedback."""
    return [ClaimOut.of(view) for view in claims.for_case(principal, case_id)]


@router.post("/claims/{claim_id}/feedback")
def give_feedback(
    claim_id: str,
    body: FeedbackIn,
    principal: Editor,
    claims: ClaimsServiceDep,
    ip: ClientIpDep,
) -> FeedbackOut:
    """Confirm or reject a claim. Stored with the user and time for evaluation; audited. It
    never changes the claim's status or confidence."""
    row, user_name = claims.give_feedback(principal, claim_id, body.verdict, ip)
    return FeedbackOut.of(row, user_name)
