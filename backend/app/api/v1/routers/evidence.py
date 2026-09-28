"""`/api/v1/cases/{case_id}/evidence/...`: file uploads and downloads."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from fastapi.responses import FileResponse

from app.api.deps import (
    ClientIpDep,
    CurrentPrincipal,
    EvidenceServiceDep,
    SettingsDep,
    TelecomSimulationServiceDep,
    require_role,
)
from app.api.v1.dto.cases import (
    EvidenceOut,
    EvidenceUploadOut,
    TelecomSimulationIn,
    UrlListIn,
)
from app.core.errors import FileTooLarge
from app.services.auth_service import Principal

router = APIRouter(prefix="/cases/{case_id}/evidence", tags=["evidence"])

Editor = Annotated[Principal, Depends(require_role("admin", "investigator"))]
_CHUNK = 1024 * 1024


@router.post(
    "/files",
    status_code=status.HTTP_201_CREATED,
    responses={200: {"description": "Duplicate: the case already holds this file"}},
)
async def upload_file(
    case_id: str,
    file: Annotated[UploadFile, File(description="One evidence file (20 MB at most)")],
    principal: Editor,
    evidence: EvidenceServiceDep,
    settings: SettingsDep,
    ip: ClientIpDep,
    response: Response,
) -> EvidenceUploadOut:
    """Upload one file. Its type comes from its content (txt, pdf, png, jpg, webp, wav, mp3,
    ogg, opus, m4a); the SHA-256 is of the raw bytes. A file the case already holds returns the
    existing item with 200 and `duplicate: true`."""
    limit = settings.max_upload_mb * 1024 * 1024
    data = bytearray()
    while chunk := await file.read(_CHUNK):
        data.extend(chunk)
        if len(data) > limit:
            raise FileTooLarge(f"Files can be at most {settings.max_upload_mb} MB")
    result = evidence.upload(principal, case_id, filename=file.filename, data=bytes(data), ip=ip)
    if result.duplicate:
        response.status_code = status.HTTP_200_OK
    return EvidenceUploadOut(
        **EvidenceOut.of(result.evidence).model_dump(),
        duplicate=result.duplicate,
        derived_count=result.derived_count,
    )


@router.post("/urls", status_code=status.HTTP_201_CREATED)
def add_urls(
    case_id: str,
    body: UrlListIn,
    principal: Editor,
    evidence: EvidenceServiceDep,
    ip: ClientIpDep,
) -> list[EvidenceUploadOut]:
    """Add a URL list: one item per distinct canonical URL (defanged forms are accepted).
    URLs are only stored here; they are checked through threat-intelligence APIs during an
    investigation and never fetched by the server."""
    results = evidence.add_urls(principal, case_id, body.urls, ip)
    return [
        EvidenceUploadOut(
            **EvidenceOut.of(r.evidence).model_dump(),
            duplicate=r.duplicate,
            derived_count=r.derived_count,
        )
        for r in results
    ]


@router.post("/telecom-simulation", status_code=status.HTTP_201_CREATED)
def simulate_sim_swap(
    case_id: str,
    body: TelecomSimulationIn,
    principal: Editor,
    simulation: TelecomSimulationServiceDep,
    ip: ClientIpDep,
) -> list[EvidenceOut]:
    """Add simulated SIM swap events for a phone number (SIM change, device switch, location
    jump, OTP flood; KAVACH's simulation). Each item is marked `simulated`; no carrier is
    contacted."""
    items = simulation.simulate_sim_swap(principal, case_id, body.phone, ip)
    return [EvidenceOut.of(item) for item in items]


@router.get(
    "/{evidence_id}/file",
    response_class=FileResponse,
    responses={200: {"content": {"application/octet-stream": {}}}},
)
def download_file(
    case_id: str,
    evidence_id: str,
    principal: CurrentPrincipal,
    evidence: EvidenceServiceDep,
    ip: ClientIpDep,
) -> FileResponse:
    """The original file, always as an attachment with a generic content type (never rendered
    inline, whatever it contains)."""
    path, item = evidence.file(principal, case_id, evidence_id, ip)
    return FileResponse(
        path,
        media_type="application/octet-stream",
        filename=item.source_name,
        content_disposition_type="attachment",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )
