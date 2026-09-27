"""Evidence file intake: validate, hash, store, probe and derive; download as an attachment.

Order of work for an upload (evidence-ingestion and security-hardening skills):
1. The router has already capped the read at the per-file limit.
2. SHA-256 of the raw bytes, before anything else looks at them.
3. Type from magic bytes against the allow-list; the client's name and MIME type are ignored.
4. Duplicate check within the case (same hash returns the existing item), then the case budget.
5. Store as `<workspace>/<case>/<sha256>.<ext>`, create the evidence row, audit it.
6. Probe or derive (child process with a deadline for PDFs, images and audio), recorded as tool
   runs with artifacts. A parser failure is recorded on the item; it never loses the file.
Ingestion never calls external services.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from sqlmodel import Session

from app.core.errors import FileTooLarge, NotFound, UnsupportedFileType
from app.core.hashing import sha256_bytes
from app.infra.storage import EvidenceStore
from app.repositories.artifacts import ArtifactRepository
from app.repositories.audit_log import AuditLogRepository
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.models import Evidence
from app.repositories.tool_runs import ToolRunRepository
from app.services.auth_service import Principal
from app.tools import filetype

# parser name, file path -> parser output (or {"error": ...}); see app/infra/isolated.py.
ParserRunner = Callable[[str, Path], dict[str, Any]]
PROBES = {"pdf": "probe_pdf", "image": "probe_image", "audio": "probe_audio"}
PROBE_TOOL_VERSION = "1"
SOURCE_NAME_MAX = 255
_UNSAFE_NAME = re.compile(r"[\x00-\x1f\x7f<>:\"|?*]")


@dataclass(frozen=True, slots=True)
class UploadLimits:
    max_file_bytes: int
    max_case_bytes: int


@dataclass(frozen=True, slots=True)
class UploadResult:
    evidence: Evidence
    duplicate: bool
    derived_count: int


def safe_source_name(filename: str | None, ext: str) -> str:
    """Display name from a client file name: the last path part only, no control or reserved
    characters, at most 255 characters. Never used to build a path."""
    base = PurePosixPath((filename or "").replace("\\", "/")).name
    base = _UNSAFE_NAME.sub("", base).strip(" .")
    return base[:SOURCE_NAME_MAX] or f"upload.{ext}"


class EvidenceService:
    def __init__(
        self,
        session: Session,
        store: EvidenceStore,
        limits: UploadLimits,
        parse: ParserRunner,
    ) -> None:
        self._session = session
        self._store = store
        self._limits = limits
        self._parse = parse
        self._cases = CaseRepository(session)
        self._evidence = EvidenceRepository(session)
        self._audit = AuditLogRepository(session)

    def upload(
        self,
        principal: Principal,
        case_id: str,
        *,
        filename: str | None,
        data: bytes,
        ip: str | None,
    ) -> UploadResult:
        """Store one uploaded file as evidence of the case.

        Raises:
            NotFound: the case is not in the caller's workspace.
            FileTooLarge: the file or the case's total would exceed its limit.
            UnsupportedFileType: the content is not an allowed type (or text that does not
                decode).
        """
        ws = principal.workspace_id
        case = self._cases.get(ws, case_id)
        if case is None:
            raise NotFound("Case not found")
        if len(data) > self._limits.max_file_bytes:
            raise FileTooLarge(f"Files can be at most {_mb(self._limits.max_file_bytes)} MB")
        sha256 = sha256_bytes(data)
        detected = filetype.detect(data[: filetype.HEAD_BYTES], data)
        if detected is None or not data:
            raise UnsupportedFileType(
                "Allowed types: " + ", ".join(filetype.ALLOWED_EXTENSIONS) + " (by content)"
            )
        existing = self._evidence.find_by_hash(ws, case.id, sha256)
        if existing is not None:
            derived = len(self._evidence.children(ws, existing.id))
            return UploadResult(existing, duplicate=True, derived_count=derived)
        if self._evidence.stored_bytes(ws, case.id) + len(data) > self._limits.max_case_bytes:
            raise FileTooLarge(
                f"A case can hold at most {_mb(self._limits.max_case_bytes)} MB of files"
            )
        text = filetype.decode_text(data) if detected.kind == "text" else None
        if detected.kind == "text" and text is None:
            raise UnsupportedFileType("Text files must be UTF-8 or UTF-16 with a byte-order mark")
        evidence = self._evidence.create(
            workspace_id=ws,
            case_id=case.id,
            kind=detected.kind,
            source_name=safe_source_name(filename, detected.ext),
            sha256=sha256,
            storage_path=self._store.save(ws, case.id, sha256, detected.ext, data),
            content_text=text,
            size_bytes=len(data),
            mime_type=detected.mime,
        )
        self._audit.record(
            action="create",
            target_type="evidence",
            target_id=evidence.id,
            workspace_id=ws,
            actor_user_id=principal.user_id,
            ip=ip,
            detail={"case_id": case.id, "sha256": sha256, "type": detected.ext},
        )
        self._cases.touch(case)
        self._session.commit()
        derived = self._derive(evidence)
        self._session.commit()
        return UploadResult(evidence, duplicate=False, derived_count=derived)

    def file(
        self, principal: Principal, case_id: str, evidence_id: str, ip: str | None
    ) -> tuple[Path, Evidence]:
        """Path of an evidence file for download, audited as an export.

        Raises:
            NotFound: unknown case or evidence, another workspace's, or evidence without a file.
        """
        evidence = self._evidence.get(principal.workspace_id, evidence_id)
        if evidence is None or evidence.case_id != case_id or evidence.storage_path is None:
            raise NotFound("Evidence file not found")
        path = self._store.resolve(evidence.storage_path)
        if not path.is_file():
            raise NotFound("Evidence file not found")
        self._audit.record(
            action="export",
            target_type="evidence",
            target_id=evidence.id,
            workspace_id=principal.workspace_id,
            actor_user_id=principal.user_id,
            ip=ip,
            detail={"case_id": case_id, "sha256": evidence.sha256},
        )
        self._session.commit()
        return path, evidence

    def _derive(self, evidence: Evidence) -> int:
        """Probe the stored file; return how many derived evidence items were created."""
        parser = PROBES.get(evidence.kind)
        if parser is None or evidence.storage_path is None:
            return 0
        result = self._run_tool(evidence, "file_probe", parser, "file_probe")
        evidence.meta_json = {**evidence.meta_json, "probe": result}
        self._session.add(evidence)
        return 0

    def _run_tool(self, evidence: Evidence, tool: str, parser: str, kind: str) -> dict[str, Any]:
        """Run `parser` on the evidence file in a child process, as a recorded tool run."""
        assert evidence.storage_path is not None  # noqa: S101 - callers check
        runs, artifacts = ToolRunRepository(self._session), ArtifactRepository(self._session)
        ws = evidence.workspace_id
        run = runs.start(
            workspace_id=ws,
            case_id=evidence.case_id,
            tool=tool,
            tool_version=PROBE_TOOL_VERSION,
            evidence_id=evidence.id,
            params={"parser": parser},
        )
        self._session.commit()  # no open write transaction while the child process runs
        result = self._parse(parser, self._store.resolve(evidence.storage_path))
        artifacts.create(workspace_id=ws, tool_run_id=run.id, kind=kind, payload=result)
        if "error" in result:
            runs.fail(ws, run.id, str(result["error"]))
        else:
            runs.finish(ws, run.id)
        return result


def _mb(size: int) -> int:
    return size // (1024 * 1024)
