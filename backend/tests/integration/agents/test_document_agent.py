"""Document agent on PDFs generated in the test (all content synthetic)."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, select

from app.agents.base import AgentContext, AgentTools
from app.agents.document_agent import DocumentAgent
from app.core.hashing import sha256_bytes
from app.core.schemas import AgentFinding, EvidenceItem
from app.infra.database import create_db_engine
from app.infra.isolated import run_parser
from app.infra.storage import EvidenceStore
from app.orchestrator.provenance import Provenance
from app.repositories.evidence import EvidenceRepository
from app.repositories.models import ToolRun
from app.tools.ocr import OcrEngine
from tests.helpers import fake_llm, rules_decisions, seed_case
from tests.pdf_factory import build_pdf

OFFER = (
    "OFFER LETTER\n"
    "TechNova Solutions Pvt Ltd\n"
    "You are selected for the post of Data Entry Operator.\n"
    "Pay the registration fee of Rs 1999 to UPI hr.technova@okaxis within 24 hours."
)
FORGED_INFO = {
    "Producer": "iLovePDF",
    "CreationDate": "D:20260912101500+05'30'",
    "ModDate": "D:20260901090000+05'30'",
}


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'doc.db').as_posix()}")
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


async def _run(
    engine: Engine, tmp_path: Path, pdf: bytes, tools: AgentTools | None = None
) -> tuple[AgentFinding, list[str], Session]:
    store = EvidenceStore(tmp_path / "uploads")
    session = Session(engine, expire_on_commit=False)
    request = seed_case(session, [])
    sha = sha256_bytes(pdf)
    path = store.save(request.workspace_id, request.case_id, sha, "pdf", pdf)
    row = EvidenceRepository(session).create(
        workspace_id=request.workspace_id,
        case_id=request.case_id,
        kind="pdf",
        source_name="offer.pdf",
        sha256=sha,
        storage_path=path,
        size_bytes=len(pdf),
    )
    session.commit()
    evidence = EvidenceItem(
        id=row.id,
        case_id=row.case_id,
        kind="pdf",
        sha256=sha,
        source_name="offer.pdf",
        storage_path=path,
    )
    tools = tools or AgentTools(files=store, parse=run_parser)
    ctx = AgentContext(
        session, Provenance(session, request), fake_llm(None), rules_decisions(), tools=tools
    )
    finding = await DocumentAgent().run(evidence, ctx)
    session.commit()
    return finding, ctx.notes, session


async def test_text_metadata_anomalies_and_links(engine: Engine, tmp_path: Path) -> None:
    pdf = build_pdf([OFFER], FORGED_INFO, ["http://technova-careers.in/apply"])

    finding, notes, session = await _run(engine, tmp_path, pdf)

    by_family: dict[str, set[str]] = {}
    for signal in finding.signals:
        by_family.setdefault(signal.family, set()).add(signal.name)
    assert by_family["document"] == {"document:modified_before_created", "document:consumer_tool"}
    assert "pattern:registration_fee" in by_family["lexical"]
    entities = {(e.type, e.value) for e in finding.entities}
    assert {
        ("URL", "http://technova-careers.in/apply"),
        ("Domain", "technova-careers.in"),
        ("Account", "hr.technova@okaxis"),
    } <= entities
    assert any(r.rel == "CONTAINS_LINK" for r in finding.relations)
    assert "S7_FINANCIAL_EXPLOITATION" in {h.stage for h in finding.stage_hints}
    tools = {r.tool: r.status for r in session.exec(select(ToolRun))}
    assert tools["pdf_extract"] == tools["pdf_metadata"] == "succeeded"
    assert "scam_patterns" in tools
    assert notes == []
    session.close()


async def test_a_scan_without_ocr_is_a_limitation_not_a_failure(
    engine: Engine, tmp_path: Path
) -> None:
    finding, notes, session = await _run(engine, tmp_path, build_pdf([""], {}))

    assert [s.name for s in finding.signals] == ["document:metadata_removed"]
    assert notes == [
        "offer.pdf is a scanned PDF; OCR is unavailable (Tesseract is not installed), so its "
        "text was not analysed."
    ]
    session.close()


async def test_a_scan_is_read_with_ocr_when_available(engine: Engine, tmp_path: Path) -> None:
    calls: list[tuple[Any, ...]] = []

    def parse(parser: str, path: Path, *options: str) -> dict[str, Any]:
        calls.append((parser, *options))
        if parser == "ocr_pdf":
            return {"text": ["Registration fee 1999 turant bhejo"], "pages_read": 1}
        return run_parser(parser, path)

    store = EvidenceStore(tmp_path / "uploads")
    tools = AgentTools(files=store, parse=parse, ocr=OcrEngine("tesseract", ("eng", "hin")))

    finding, notes, session = await _run(engine, tmp_path, build_pdf([""], {}), tools)

    assert ("ocr_pdf", "tesseract", "eng+hin") in calls
    assert "pattern:registration_fee" in {s.name for s in finding.signals}
    ocr_run = session.exec(select(ToolRun).where(ToolRun.tool == "ocr")).one()
    assert (ocr_run.status, ocr_run.tool_version) == ("succeeded", "tesseract:eng+hin")
    assert notes == []
    session.close()
