"""Golden case: a WhatsApp job scam with three evidence files (offline, rules backend).

Evidence (synthetic; every identifier is fake): a WhatsApp export (`chat.txt`), an offer-letter
PDF with altered dates made in an online converter, and a dark-mode payment screenshot. The
files go through the real upload service (magic bytes, hashing, WhatsApp split, probes) and the
whole pipeline. OCR returns `screenshot_ocr.txt` (the text drawn on the image), so the result
is the same with or without Tesseract installed.
"""

import json
import time
from pathlib import Path
from typing import Any

from sqlmodel import Session, SQLModel

from app.core.config import Settings
from app.infra.database import create_db_engine
from app.infra.isolated import run_parser
from app.infra.storage import EvidenceStore
from app.orchestrator.build import PipelineDeps, build_pipeline
from app.orchestrator.contracts import RunRequest
from app.repositories.cases import CaseRepository
from app.repositories.claims import ClaimRepository
from app.repositories.investigations import InvestigationRepository
from app.repositories.users import UserRepository
from app.repositories.workspaces import WorkspaceRepository
from app.services.auth_service import Principal
from app.services.evidence_service import EvidenceService, UploadLimits
from app.tools.ocr import OcrEngine
from tests.helpers import fake_llm, noop_emit, rules_decisions

CASE_DIR = Path(__file__).with_name("whatsapp_job_scam")
EXPECTED: dict[str, Any] = json.loads((CASE_DIR / "expected.json").read_text(encoding="utf-8"))
FILES = ("chat.txt", "offer_letter.pdf", "payment_screenshot.png")
OCR_TEXT = (CASE_DIR / "screenshot_ocr.txt").read_text(encoding="utf-8").strip()
MAX_SECONDS = 45  # reliability-jobs skill: golden case under 45 s with fixtures


def _parse(parser: str, path: Path, *options: str) -> dict[str, Any]:
    if parser == "ocr_image":
        return {"text": OCR_TEXT, "lang": options[1]}
    return run_parser(parser, path)


async def run_golden_case(tmp_path: Path) -> tuple[dict[str, Any], dict[str, Any], float]:
    """Upload the three files, run the pipeline; return the report, claims and seconds."""
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'golden.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    store = EvidenceStore(tmp_path / "uploads")
    ocr = OcrEngine("tesseract", ("eng", "hin"))
    settings = Settings(_env_file=None, secret_key_file=tmp_path / "k", jwt_secret="x" * 40)
    with Session(engine, expire_on_commit=False) as session:
        workspace = WorkspaceRepository(session).create(name="Golden")
        user = UserRepository(session).create(
            workspace_id=workspace.id,
            email="golden@example.com",
            name="Golden",
            password_hash="x",
            role="investigator",
        )
        case = CaseRepository(session).create(workspace_id=workspace.id, title="WhatsApp job scam")
        session.commit()
        principal = Principal(user_id=user.id, workspace_id=workspace.id, role="investigator")
        uploads = EvidenceService(
            session, store, UploadLimits(20 * 1024 * 1024, 100 * 1024 * 1024), _parse, ocr=ocr
        )
        started = time.perf_counter()
        for name in FILES:
            data = (CASE_DIR / name).read_bytes()
            uploads.upload(principal, case.id, filename=name, data=data, ip=None)
        run = InvestigationRepository(session).create(
            workspace_id=workspace.id, case_id=case.id, requested_by=user.id
        )
        session.commit()
        request = RunRequest(workspace.id, case.id, run.id)
        deps = PipelineDeps(
            settings=settings, llm=fake_llm(None), decisions=rules_decisions(), store=store, ocr=ocr
        )
        report = await build_pipeline(deps, node_timeout_seconds=30).run(
            session, request, noop_emit
        )
        elapsed = time.perf_counter() - started
        claims = {
            c.template_id: {"status": c.status, "confidence": c.confidence}
            for c in ClaimRepository(session).list_for_run(workspace.id, run.id)
        }
    engine.dispose()
    return report, claims, elapsed


async def test_golden_whatsapp_job_scam(tmp_path: Path) -> None:
    report, claims, elapsed = await run_golden_case(tmp_path)

    identifiers = {(i["type"], i["value"]) for i in report["identifiers"]}
    for kind, value in EXPECTED["identifiers"]:
        assert (kind, value) in identifiers, (kind, value)
    assert {tid: claims[tid] for tid in EXPECTED["claims"]} == EXPECTED["claims"]
    assert report["reached_stages"] == EXPECTED["reached_stages"]
    assert report["current_stage"]["id"] == EXPECTED["current_stage"]
    assert [(p["id"], p["probability"]) for p in report["predicted_next"]] == [
        tuple(p) for p in EXPECTED["predicted_next"]
    ]
    assert report["risk_level"] == EXPECTED["risk_level"]
    confirmed = [c for c in report["claims"] if c["status"] == "CONFIRMED"]
    assert confirmed, "at least one claim is confirmed by independent families"
    for claim in confirmed:
        assert len({s["family"] for s in claim["support"]}) >= 2
    assert elapsed < MAX_SECONDS
