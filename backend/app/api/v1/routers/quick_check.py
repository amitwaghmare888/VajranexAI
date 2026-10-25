"""`/api/v1/quick-check`: rate one message or link without creating a case."""

from fastapi import APIRouter, Response

from app.api.deps import ClientIpDep, CurrentPrincipal, QuickCheckServiceDep
from app.api.v1.dto.quick_check import QuickCheckIn, QuickCheckOut

router = APIRouter(prefix="/quick-check", tags=["quick-check"])


@router.post("")
async def quick_check(
    body: QuickCheckIn,
    principal: CurrentPrincipal,
    service: QuickCheckServiceDep,
    ip: ClientIpDep,
    response: Response,
) -> QuickCheckOut:
    """Run the investigation pipeline on one pasted message or URL (English, Hinglish or Hindi)
    and return risk, claims, stage, top-2 next stages, identifiers, watchlist matches and
    recommended actions. Any signed-in role. Nothing about the text is stored except an audit
    entry without it. Rate-limited per user (429 with Retry-After)."""
    response.headers["Cache-Control"] = "no-store"
    return QuickCheckOut.of(await service.check(principal, body.text, ip))
