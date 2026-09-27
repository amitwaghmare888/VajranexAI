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
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from sqlmodel import Session

from app.core.errors import FileTooLarge, NotFound, UnsupportedFileType, ValidationFailed
from app.core.hashing import sha256_bytes
from app.core.normalize import canonical_url
from app.infra.isolated import ParserRunner
from app.infra.storage import EvidenceStore
from app.repositories.artifacts import ArtifactRepository
from app.repositories.audit_log import AuditLogRepository
from app.repositories.cases import CaseRepository
from app.repositories.evidence import EvidenceRepository
from app.repositories.models import Evidence
from app.repositories.tool_runs import ToolRunRepository
from app.services.auth_service import Principal
from app.tools import filetype, pdf_meta
from app.tools.ocr import OcrEngine

PROBES = {"pdf": "probe_pdf", "image": "probe_image", "audio": "probe_audio"}
PROBE_TOOL_VERSION = "1"
OCR_UNAVAILABLE = "OCR unavailable: Tesseract is not installed"
SOURCE_NAME_MAX = 255
_UNSAFE_NAME = re.compile(r"[\x00-\x1f\x7f<>:\"|?*]")


@dataclass(frozen=True, slots=True)
class UploadLimits:
    max_file_bytes: int
    max_case_bytes: int
    # Wall-clock offset of chat export times (WhatsApp writes local time without a zone).
    chat_utc_offset_minutes: int = 330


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
        *,
        ocr: OcrEngine | None = None,
    ) -> None:
        self._session = session
        self._store = store
        self._limits = limits
        self._parse = parse
        self._ocr = ocr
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

    def add_urls(
        self, principal: Principal, case_id: str, urls: list[str], ip: str | None
    ) -> list[UploadResult]:
        """One `url` item per distinct canonical URL (refanged, normalised), hashed over the
        canonical text; a URL the case already holds is returned as a duplicate. The server
        never fetches these URLs.

        Raises:
            NotFound: the case is not in the caller's workspace.
            ValidationFailed: none of the lines is a usable URL.
        """
        ws = principal.workspace_id
        case = self._cases.get(ws, case_id)
        if case is None:
            raise NotFound("Case not found")
        canonical = list(dict.fromkeys(u for u in map(canonical_url, urls) if u))
        if not canonical:
            raise ValidationFailed("No valid URL found; give one URL per line")
        results = []
        for url in canonical:
            raw = url.encode("utf-8")
            sha256 = sha256_bytes(raw)
            existing = self._evidence.find_by_hash(ws, case.id, sha256)
            if existing is not None:
                results.append(UploadResult(existing, duplicate=True, derived_count=0))
                continue
            evidence = self._evidence.create(
                workspace_id=ws,
                case_id=case.id,
                kind="url",
                source_name=url[:SOURCE_NAME_MAX],
                sha256=sha256,
                content_text=url,
                size_bytes=len(raw),
                mime_type="text/uri-list",
            )
            self._audit.record(
                action="create",
                target_type="evidence",
                target_id=evidence.id,
                workspace_id=ws,
                actor_user_id=principal.user_id,
                ip=ip,
                detail={"case_id": case.id, "sha256": sha256, "type": "url"},
            )
            results.append(UploadResult(evidence, duplicate=False, derived_count=0))
        self._cases.touch(case)
        self._session.commit()
        return results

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
        """Probe the stored file or split a chat export; return how many derived evidence items
        were created."""
        if evidence.kind == "text":
            return self._split_chat(evidence)
        parser = PROBES.get(evidence.kind)
        if parser is None or evidence.storage_path is None:
            return 0
        result = self._run_tool(evidence, "file_probe", parser, "file_probe")
        evidence.meta_json = {**evidence.meta_json, "probe": result}
        metadata = result.get("metadata")
        if isinstance(metadata, dict):  # a PDF's own date places it on the case timeline
            created = pdf_meta.parse_pdf_date(metadata.get("CreationDate"))
            evidence.occurred_at = created.astimezone(UTC) if created else None
        if evidence.kind == "image" and "error" not in result:
            return self._read_screenshot(evidence)
        self._session.add(evidence)
        return 0

    def _read_screenshot(self, evidence: Evidence) -> int:
        """OCR text of an image becomes a derived `text` item (origin "ocr"); without
        Tesseract the tool run records that OCR is unavailable."""
        if self._ocr is None:
            runs = ToolRunRepository(self._session)
            run = runs.start(
                workspace_id=evidence.workspace_id,
                case_id=evidence.case_id,
                tool="ocr",
                tool_version="none",
                evidence_id=evidence.id,
            )
            runs.fail(evidence.workspace_id, run.id, OCR_UNAVAILABLE)
            evidence.meta_json = {**evidence.meta_json, "ocr": "unavailable"}
            self._session.add(evidence)
            return 0
        engine = self._ocr
        result = self._run_tool(
            evidence,
            "ocr",
            "ocr_image",
            "ocr_text",
            engine.cmd,
            engine.lang,
            version=f"tesseract:{engine.lang}",
        )
        text = str(result.get("text") or "").strip()
        evidence.meta_json = {**evidence.meta_json, "ocr": "failed" if "error" in result else "ok"}
        self._session.add(evidence)
        if not text:
            return 0
        raw = text.encode("utf-8")
        self._evidence.create(
            workspace_id=evidence.workspace_id,
            case_id=evidence.case_id,
            kind="text",
            source_name=f"Text in {evidence.source_name}"[:SOURCE_NAME_MAX],
            sha256=sha256_bytes(raw),
            content_text=text,
            size_bytes=len(raw),
            mime_type="text/plain",
            parent_evidence_id=evidence.id,
            meta={"origin": "ocr", "engine": "tesseract", "lang": engine.lang},
        )
        return 1

    def _split_chat(self, evidence: Evidence) -> int:
        """A WhatsApp export becomes a `chat` with one `message` item per message (sender,
        time and text), each linked to the file and hashed over its own text."""
        offset = str(self._limits.chat_utc_offset_minutes)
        result = self._run_tool(evidence, "whatsapp_parser", "whatsapp", "chat_parse", offset)
        messages = result.get("messages") or []
        if not messages:
            return 0
        evidence.kind = "chat"
        evidence.occurred_at = _utc(messages[0]["timestamp"])
        evidence.meta_json = {
            **evidence.meta_json,
            "origin": "whatsapp",
            "format": result.get("format"),
            "participants": result.get("participants", []),
            "messages": len(messages),
        }
        self._session.add(evidence)
        for message in messages:
            text = str(message["text"])
            raw = text.encode("utf-8")
            self._evidence.create(
                workspace_id=evidence.workspace_id,
                case_id=evidence.case_id,
                kind="message",
                source_name=f"{message['sender']}, message {message['index'] + 1}"[
                    :SOURCE_NAME_MAX
                ],
                sha256=sha256_bytes(raw),
                content_text=text,
                size_bytes=len(raw),
                mime_type="text/plain",
                parent_evidence_id=evidence.id,
                meta={
                    "origin": "whatsapp",
                    "sender": message["sender"],
                    "index": message["index"],
                    "line": message["line"],
                    "media": message["media"],
                },
                occurred_at=_utc(message["timestamp"]),
            )
        return len(messages)

    def _run_tool(
        self,
        evidence: Evidence,
        tool: str,
        parser: str,
        kind: str,
        *options: str,
        version: str = PROBE_TOOL_VERSION,
    ) -> dict[str, Any]:
        """Run `parser` on the evidence file in a child process, as a recorded tool run. The
        artifact keeps a summary (message texts stay in the evidence rows)."""
        assert evidence.storage_path is not None  # noqa: S101 - callers check
        runs, artifacts = ToolRunRepository(self._session), ArtifactRepository(self._session)
        ws = evidence.workspace_id
        run = runs.start(
            workspace_id=ws,
            case_id=evidence.case_id,
            tool=tool,
            tool_version=version,
            evidence_id=evidence.id,
            params={"parser": parser},
        )
        self._session.commit()  # no open write transaction while the child process runs
        result = self._parse(parser, self._store.resolve(evidence.storage_path), *options)
        # The artifact keeps a summary; message and OCR texts live in their evidence rows.
        summary = {k: v for k, v in result.items() if k not in ("messages", "text")}
        if "messages" in result:
            summary["message_count"] = len(result["messages"])
        artifacts.create(workspace_id=ws, tool_run_id=run.id, kind=kind, payload=summary)
        if "error" in result:
            runs.fail(ws, run.id, str(result["error"]))
        else:
            runs.finish(ws, run.id)
        return result


def _utc(iso: str) -> datetime:
    """An offset timestamp in UTC (SQLite keeps no offset, so rows always hold UTC)."""
    return datetime.fromisoformat(iso).astimezone(UTC)


def _mb(size: int) -> int:
    return size // (1024 * 1024)
