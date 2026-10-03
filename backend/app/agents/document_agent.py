"""Document agent: PDFs (offer letters, notices, invoices).

Tool runs per PDF:
1. `pdf_extract` (child process): text per page, metadata and link targets.
2. `ocr` when the PDF is a scan (almost no text) and Tesseract is installed; otherwise the
   missing text is recorded as a limitation.
3. `pdf_metadata` (family `document`): metadata anomalies such as dates altered, edits after
   creation, consumer converters, or stripped metadata. They explain, they do not accuse.
4. The text agent's four tool runs on the extracted text (patterns, identifiers, decision
   layer, optional LLM), so a fee demand in a letter is found like one in a chat.
Links embedded in the PDF become URL and Domain entities (Document CONTAINS_LINK URL).
"""

import asyncio
from datetime import UTC, datetime

from app.agents.base import AgentContext
from app.agents.text_agent import TextAgent
from app.core.normalize import canonical_url, registered_domain
from app.core.schemas import AgentFinding, Entity, EvidenceItem, Relation, Signal
from app.core.text import plural
from app.tools import pdf_meta

EXTRACT_VERSION = "1"
METADATA_VERSION = "1"


class DocumentAgent:
    name = "document_agent"
    handles = frozenset({"pdf"})

    def __init__(self, text_agent: TextAgent | None = None) -> None:
        self._text = text_agent or TextAgent()

    async def run(self, evidence: EvidenceItem, ctx: AgentContext) -> AgentFinding:
        tools = ctx.require_tools()
        if evidence.storage_path is None:
            raise ValueError("PDF evidence without a stored file")
        path = tools.files.resolve(evidence.storage_path)
        run = ctx.prov.start("pdf_extract", EXTRACT_VERSION, evidence_id=evidence.id)
        ctx.session.commit()  # no open write transaction while the child process runs
        result = await asyncio.to_thread(tools.parse, "pdf_extract", path)
        if "error" in result:
            ctx.prov.fail(run, str(result["error"]))
            ctx.note(f"{evidence.source_name}: the PDF could not be read.")
            return _empty(self.name, evidence, [run.id], "unreadable PDF")
        summary = {k: result[k] for k in ("pages", "metadata", "links", "scanned")}
        ctx.prov.artifact(run, "pdf_extract", summary)
        ctx.prov.finish(run, {"pages": result["pages"], "scanned": result["scanned"]})
        tool_runs = [run.id]
        text = "\n".join(result["text"]).strip()
        if result["scanned"]:
            text, ocr_run = await self._ocr(evidence, ctx)
            tool_runs += [ocr_run] if ocr_run else []
        signals, entities, relations, meta_run = self._metadata(evidence, ctx, result)
        tool_runs.append(meta_run)
        finding = AgentFinding(
            agent=self.name,
            evidence_id=evidence.id,
            tool_run_ids=tool_runs,
            entities=entities,
            relations=relations,
            signals=signals,
            stage_hints=[],
            summary=f"{plural(result['pages'], 'page')}, "
            f"{plural(len(signals), 'metadata anomaly', 'metadata anomalies')}, "
            f"{plural(len(result['links']), 'embedded link')}",
        )
        if not text:
            return finding
        from_text = await self._text.run(evidence.model_copy(update={"text": text}), ctx)
        return _merge(finding, from_text)

    async def _ocr(self, evidence: EvidenceItem, ctx: AgentContext) -> tuple[str, str | None]:
        tools = ctx.require_tools()
        if tools.ocr is None:
            ctx.note(
                f"{evidence.source_name} is a scanned PDF; OCR is unavailable (Tesseract is "
                "not installed), so its text was not analysed."
            )
            return "", None
        assert evidence.storage_path is not None  # noqa: S101 - checked by the caller
        run = ctx.prov.start(
            "ocr", tools.ocr_version, evidence_id=evidence.id, params={"lang": tools.ocr.lang}
        )
        ctx.session.commit()
        path = tools.files.resolve(evidence.storage_path)
        result = await asyncio.to_thread(
            tools.parse, "ocr_pdf", path, tools.ocr.cmd, tools.ocr.lang
        )
        if "error" in result:
            ctx.prov.fail(run, str(result["error"]))
            ctx.note(f"OCR of the scanned PDF {evidence.source_name} failed.")
            return "", run.id
        text = "\n".join(result["text"]).strip()
        ctx.prov.artifact(run, "ocr_text", {"pages_read": result["pages_read"]}, span=text[:500])
        ctx.prov.finish(run, {"chars": len(text)})
        return text, run.id

    def _metadata(
        self, evidence: EvidenceItem, ctx: AgentContext, result: dict[str, object]
    ) -> tuple[list[Signal], list[Entity], list[Relation], str]:
        metadata = result["metadata"]
        assert isinstance(metadata, dict)  # noqa: S101 - parser contract
        run = ctx.prov.start("pdf_metadata", METADATA_VERSION, evidence_id=evidence.id)
        signals = []
        for anomaly in pdf_meta.anomalies(metadata, datetime.now(UTC)):
            artifact = ctx.prov.artifact(
                run,
                "document_anomaly",
                {"anomaly": anomaly.name, "field": anomaly.field, "detail": anomaly.detail},
                span=f"{anomaly.field}: {metadata.get(anomaly.field, '')}"[:300],
            )
            signals.append(
                Signal(
                    name=f"document:{anomaly.name}",
                    family="document",
                    severity=anomaly.severity,
                    confidence=anomaly.confidence,
                    detail=anomaly.detail,
                    artifact_id=artifact.id,
                )
            )
        document = Entity(type="Document", value=evidence.id, raw=evidence.source_name)
        entities: list[Entity] = []
        relations: list[Relation] = []
        links = result["links"]
        assert isinstance(links, list)  # noqa: S101 - parser contract
        for link in links:
            url = canonical_url(str(link))
            if url is None:
                continue
            artifact = ctx.prov.artifact(run, "embedded_link", {"url": url}, span=str(link))
            entity = Entity(type="URL", value=url, raw=str(link), artifact_id=artifact.id)
            entities.append(entity)
            relations.append(
                Relation(src=document, rel="CONTAINS_LINK", dst=entity, artifact_id=artifact.id)
            )
            domain = registered_domain(url)
            if domain:
                host = Entity(type="Domain", value=domain, raw=domain, artifact_id=artifact.id)
                entities.append(host)
                relations.append(
                    Relation(src=entity, rel="HOSTED_ON", dst=host, artifact_id=artifact.id)
                )
        ctx.prov.finish(run, {"anomalies": len(signals), "links": len(links)})
        return signals, entities, relations, run.id


def _merge(document: AgentFinding, text: AgentFinding) -> AgentFinding:
    seen = {(e.type, e.value) for e in document.entities}
    return document.model_copy(
        update={
            "tool_run_ids": [*document.tool_run_ids, *text.tool_run_ids],
            "entities": [
                *document.entities,
                *(e for e in text.entities if (e.type, e.value) not in seen),
            ],
            "relations": [*document.relations, *text.relations],
            "signals": [*document.signals, *text.signals],
            "stage_hints": [*document.stage_hints, *text.stage_hints],
            "summary": f"{document.summary}; text: {text.summary}",
        }
    )


def _empty(agent: str, evidence: EvidenceItem, runs: list[str], summary: str) -> AgentFinding:
    return AgentFinding(
        agent=agent,
        evidence_id=evidence.id,
        tool_run_ids=runs,
        entities=[],
        relations=[],
        signals=[],
        stage_hints=[],
        summary=summary,
    )
