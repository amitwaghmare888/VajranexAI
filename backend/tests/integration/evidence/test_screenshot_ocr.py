"""Screenshots: OCR text becomes derived evidence in the "ocr" family; without Tesseract the
image is kept, the tool run says OCR is unavailable and the report lists it."""

import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI, Request
from PIL import Image
from sqlmodel import Session, select

from app.api.deps import get_evidence_service
from app.core.config import Settings
from app.infra.isolated import run_parser
from app.repositories.models import Evidence, ToolRun
from app.services.evidence_service import EvidenceService, UploadLimits
from app.tools.ocr import OcrEngine
from tests.integration.conftest import ApiClient, UserFactory
from tests.integration.evidence.test_upload_api import _case, _files, _wait

OCR_TEXT = "Registration fee 1999 turant bhejo UPI hr.technova@okaxis pe"


def _screenshot() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (360, 640), (18, 18, 18)).save(buffer, format="PNG")
    return buffer.getvalue()


def _fake_parse(parser: str, path: Path, *options: str) -> dict[str, Any]:
    if parser == "ocr_image":
        return {"text": OCR_TEXT, "lang": options[1]}
    return run_parser(parser, path)


@pytest.fixture
def with_ocr(app: FastAPI, settings: Settings) -> Iterator[None]:
    """The upload service with a Tesseract engine whose output is fixed (no binary needed)."""
    engine = OcrEngine("tesseract", ("eng", "hin"))

    def service(request: Request) -> Iterator[EvidenceService]:
        with Session(request.app.state.engine, expire_on_commit=False) as session:
            yield EvidenceService(
                session,
                request.app.state.evidence_store,
                UploadLimits(20 * 1024 * 1024, 100 * 1024 * 1024),
                _fake_parse,
                ocr=engine,
            )

    app.dependency_overrides[get_evidence_service] = service
    yield
    app.dependency_overrides.clear()


def test_ocr_text_is_derived_evidence_of_the_screenshot(
    api: ApiClient, make_user: UserFactory, db: Session, with_ocr: None
) -> None:
    case_id = _case(api, make_user)

    image = api.upload(_files(case_id), "payment.png", _screenshot()).json()

    assert (image["kind"], image["derived_count"], image["meta"]["ocr"]) == ("image", 1, "ok")
    derived = db.exec(select(Evidence).where(Evidence.parent_evidence_id == image["id"])).one()
    assert (derived.kind, derived.content_text) == ("text", OCR_TEXT)
    assert derived.meta_json == {"origin": "ocr", "engine": "tesseract", "lang": "eng+hin"}
    run = db.exec(select(ToolRun).where(ToolRun.tool == "ocr")).one()
    assert (run.status, run.tool_version) == ("succeeded", "tesseract:eng+hin")


def test_the_screenshot_text_is_analysed_as_an_independent_ocr_source(
    api: ApiClient, make_user: UserFactory, with_ocr: None
) -> None:
    case_id = _case(api, make_user)
    api.upload(_files(case_id), "payment.png", _screenshot())
    api.post(f"/api/v1/cases/{case_id}/evidence", {"text": "Registration fee 1999 bhejo"})

    run = api.post(f"/api/v1/cases/{case_id}/investigations").json()

    assert _wait(api, run["id"])["status"] == "succeeded"
    report = api.get(f"/api/v1/cases/{case_id}/report").json()
    payment = next(c for c in report["claims"] if c["statement"].startswith("Message requests"))
    # The pasted message (lexical) and the screenshot text (ocr) are two sources.
    assert {s["family"] for s in payment["support"]} == {"lexical", "ocr"}
    assert payment["status"] == "CONFIRMED"


def test_without_tesseract_the_image_is_kept_and_the_gap_reported(
    api: ApiClient, make_user: UserFactory, db: Session, app: FastAPI
) -> None:
    app.state.ocr_engine = None
    case_id = _case(api, make_user)

    image = api.upload(_files(case_id), "payment.png", _screenshot()).json()
    run = api.post(f"/api/v1/cases/{case_id}/investigations").json()

    assert (image["derived_count"], image["meta"]["ocr"]) == (0, "unavailable")
    ocr = db.exec(select(ToolRun).where(ToolRun.tool == "ocr")).one()
    assert (ocr.status, ocr.error) == ("failed", "OCR unavailable: Tesseract is not installed")
    assert _wait(api, run["id"])["status"] == "succeeded"
    report = api.get(f"/api/v1/cases/{case_id}/report").json()
    assert any("No text was read from payment.png" in note for note in report["limitations"])
