"""URL agent: links given as evidence, and links other agents found in text and documents.

Per URL (each step a recorded tool run tied to the evidence the URL came from):
1. `url_heuristics` (family `url_heuristic`): local checks from `tools/url_intel` (punycode,
   IP host, suspicious TLD, brand look-alike, login/KYC words, many subdomains, shortener).
2. `threat_intel`, one run per source (families `virustotal`, `safe_browsing`, `urlhaus`,
   `ipqs_url`, then `abuseipdb` for IPs): each malicious or suspicious verdict is its own
   signal, so sources corroborate each other independently. Sources that could not answer
   (not configured, over budget, offline, failing) become report limitations.
Entities: URL -HOSTED_ON-> Domain -RESOLVES_TO-> IP (IPs only from IP hosts, citing the URL
facts, or from VirusTotal's recorded DNS answers, citing that verdict). A malicious link hints
S3 (phishing delivery).
"""

import asyncio
import ipaddress
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from app.agents.base import AgentContext
from app.core.schemas import (
    AgentFinding,
    Entity,
    EvidenceItem,
    Relation,
    Severity,
    Signal,
    SignalFamily,
    StageHint,
)
from app.infra.threat_intel import (
    DOMAIN_SOURCES,
    SOURCE_LABELS,
    URL_SOURCES,
    ThreatIntelService,
    TiResult,
    unknown,
)
from app.infra.threat_intel.types import IndicatorType, SourceName
from app.tools import url_intel

HEURISTICS_VERSION = "kavach-port-1"
TI_VERSION = "1"
MAX_IPS = 2
TI_SEVERITY: dict[str, Severity] = {"malicious": "HIGH", "suspicious": "MEDIUM"}
UNAVAILABLE = {
    "not_configured": "not configured (no API key)",
    "over_budget": "over its free quota (90% used)",
    "rate_limited": "rate limited",
    "circuit_open": "skipped after repeated failures",
    "error": "unavailable (error or timeout)",
    "timeout": "timed out (the investigation's time budget for external checks ran out)",
}
# One lookup: source, indicator type, indicator.
_Call = tuple[SourceName, IndicatorType, str]
TI_OFF = (
    "Threat intelligence was off (disabled or offline mode); links were checked with local "
    "heuristics only."
)


class UrlAgent:
    name = "url_agent"
    handles = frozenset({"url"})

    async def run(self, evidence: EvidenceItem, ctx: AgentContext) -> AgentFinding:
        return await self.analyse_urls(evidence, [evidence.text or evidence.source_name], ctx)

    async def analyse_urls(
        self, evidence: EvidenceItem, urls: Sequence[str], ctx: AgentContext
    ) -> AgentFinding:
        """One finding for the URLs of one evidence item."""
        return self.record(evidence, urls, await self.check(urls, ctx), ctx)

    async def check(self, urls: Sequence[str], ctx: AgentContext) -> "LinkAnswers":
        """Ask every source about every link at once (IP lookups follow, once the domains'
        DNS answers are known), each within the enrichment budget. Writes nothing."""
        ti: ThreatIntelService | None = ctx.tools.threat_intel if ctx.tools else None
        checked = [f for f in _links(urls) if not f.trusted] if ti else []
        if ti is None or not checked:
            return LinkAnswers()
        await ctx.progress(_checking(len(checked), ti, ctx))
        answers = await self._lookups(ti, checked, ctx)
        ips = list(dict.fromkeys(ip for f in checked for ip in _ips(f, answers[f.url])))
        ip_calls: list[_Call] = [("abuseipdb", "ip", ip) for ip in ips]
        ip_answers = dict(zip(ips, await _asked(ti, ip_calls, ctx), strict=True))
        return LinkAnswers(answers, ip_answers)

    def record(
        self,
        evidence: EvidenceItem,
        urls: Sequence[str],
        answers: "LinkAnswers",
        ctx: AgentContext,
    ) -> AgentFinding:
        """Record the heuristics and the answers of `check`, link by link in `urls` order."""
        finding = _Collector(evidence)
        for facts in _links(urls):
            self._one(facts, answers.urls.get(facts.url), answers.ips, finding, ctx)
        return finding.build(self.name)

    async def _lookups(
        self, ti: ThreatIntelService, links: list[url_intel.UrlFacts], ctx: AgentContext
    ) -> dict[str, list[TiResult]]:
        """URL sources, then domain sources, per link; all asked at once."""
        per_link: list[list[_Call]] = []
        for f in links:
            calls: list[_Call] = [(source, "url", f.url) for source in URL_SOURCES]
            if f.domain and not f.ip_host:
                calls += [(source, "domain", f.domain) for source in DOMAIN_SOURCES]
            per_link.append(calls)
        results = iter(await _asked(ti, [call for calls in per_link for call in calls], ctx))
        return {
            f.url: [next(results) for _ in calls] for f, calls in zip(links, per_link, strict=True)
        }

    def _one(
        self,
        facts: url_intel.UrlFacts,
        results: list[TiResult] | None,
        ip_answers: dict[str, TiResult],
        found: "_Collector",
        ctx: AgentContext,
    ) -> None:
        run = ctx.prov.start(
            "url_heuristics",
            HEURISTICS_VERSION,
            evidence_id=found.evidence.id,
            params={"url": facts.url},
        )
        found.tool_run_ids.append(run.id)
        facts_payload = {
            "url": facts.url,
            "domain": facts.domain,
            "host": facts.host,
            "ip_host": facts.ip_host,
            "trusted": facts.trusted,
        }
        cite = ctx.prov.artifact(run, "url_facts", facts_payload, span=facts.url).id
        url = found.entity(Entity(type="URL", value=facts.url, raw=facts.url, artifact_id=cite))
        domain = None
        if facts.domain and not facts.ip_host:
            domain = found.entity(
                Entity(type="Domain", value=facts.domain, raw=facts.domain, artifact_id=cite)
            )
            found.relate(url, "HOSTED_ON", domain, cite)
        for heuristic in facts.heuristics:
            artifact = ctx.prov.artifact(
                run,
                "url_heuristic",
                {
                    "url": facts.url,
                    "domain": facts.domain,
                    "heuristic": heuristic.name,
                    "detail": heuristic.detail,
                    "brand": heuristic.brand,
                },
                span=facts.url,
            )
            found.signal(
                f"url:{heuristic.name}",
                "url_heuristic",
                heuristic.severity,
                heuristic.confidence,
                heuristic.detail,
                artifact.id,
                facts.url,
            )
            if heuristic.name == "brand_lookalike":
                found.hint(heuristic.confidence, heuristic.detail, artifact.id)
        ctx.prov.finish(
            run, {"trusted": facts.trusted, "heuristics": [h.name for h in facts.heuristics]}
        )
        if results is None:  # a trusted link, or no threat intelligence at all
            if ctx.tools is None or ctx.tools.threat_intel is None:
                ctx.note(TI_OFF)
            return
        cited = [(r, self._record(r, facts.url, found, ctx)) for r in results]
        ips = [(facts.ip_host, cite)] if facts.ip_host else _a_records(cited)
        for ip, source in ips[:MAX_IPS]:
            node = found.entity(Entity(type="IP", value=ip, raw=ip, artifact_id=source))
            found.relate(domain or url, "RESOLVES_TO" if domain else "HOSTED_ON", node, source)
            self._record(ip_answers[ip], facts.url, found, ctx)

    def _record(self, result: TiResult, url: str, found: "_Collector", ctx: AgentContext) -> str:
        """Record one source's answer about `url` (or its domain or IP) as a tool run and
        `ti_verdict` artifact (returned), and turn a malicious or suspicious verdict into a
        signal of that source's family."""
        label = SOURCE_LABELS[result.source]
        run = ctx.prov.start(
            "threat_intel",
            TI_VERSION,
            evidence_id=found.evidence.id,
            params={"source": result.source, "type": result.indicator_type},
        )
        found.tool_run_ids.append(run.id)
        artifact = ctx.prov.artifact(run, "ti_verdict", result.as_dict(), span=result.indicator)
        ctx.prov.finish(
            run,
            {"status": result.status, "verdict": result.verdict, "latency_ms": result.latency_ms},
        )
        if result.status == "disabled":
            ctx.note(TI_OFF)
        elif not result.answered:
            ctx.note(f"{label}: {UNAVAILABLE.get(result.status, result.status)}.")
        elif result.verdict in TI_SEVERITY:
            self._flag(result, label, url, artifact.id, found)
        return artifact.id

    def _flag(
        self, result: TiResult, label: str, url: str, artifact_id: str, found: "_Collector"
    ) -> None:
        prefix = "ti_ip" if result.indicator_type == "ip" else "ti_url"
        detail = f"{label}: {result.verdict} (score {result.score:.2f})"
        found.signal(
            f"{prefix}:{result.source}",
            result.source,
            TI_SEVERITY[result.verdict],
            result.score,
            detail,
            artifact_id,
            url,
        )
        if result.verdict == "malicious" and prefix == "ti_url":
            found.hint(result.score, f"Link flagged as malicious by {label}", artifact_id)


def ti_verdicts(signals: Iterable[Signal]) -> dict[str, dict[str, str]]:
    """Per link (canonical URL): source label -> "malicious" or "suspicious", read back from
    this agent's `ti_url:` signals (a malicious answer wins over a suspicious one)."""
    verdict_of = {severity: verdict for verdict, severity in TI_SEVERITY.items()}
    verdicts: dict[str, dict[str, str]] = {}
    for signal in signals:
        if signal.name.startswith("ti_url:") and signal.subject:
            label = SOURCE_LABELS[signal.name.split(":", 1)[1]]
            per_source = verdicts.setdefault(signal.subject, {})
            if per_source.get(label) != "malicious":
                per_source[label] = verdict_of[signal.severity]
    return verdicts


@dataclass(frozen=True, slots=True)
class LinkAnswers:
    """What the sources said: per canonical URL (URL sources, then domain sources) and per IP."""

    urls: dict[str, list[TiResult]] = field(default_factory=dict)
    ips: dict[str, TiResult] = field(default_factory=dict)


def _links(urls: Sequence[str]) -> list[url_intel.UrlFacts]:
    return [f for f in (url_intel.analyse(raw) for raw in dict.fromkeys(urls)) if f]


async def _asked(
    ti: ThreatIntelService, calls: Sequence["_Call"], ctx: AgentContext
) -> list[TiResult]:
    """Every (source, kind, indicator) lookup at once, in order. A lookup still pending when the
    enrichment budget runs out is cancelled and answers `timeout`."""

    async def one(source: SourceName, kind: IndicatorType, value: str) -> TiResult:
        call = ti.lookup(source, kind, value, allow_external=ctx.allow_external)
        result = await ctx.enrichment.wait(call)
        return result or unknown(source, kind, value, "timeout", "enrichment budget ran out")

    return list(await asyncio.gather(*(one(*call) for call in calls)))


def _ips(facts: url_intel.UrlFacts, results: list[TiResult]) -> list[str]:
    """The IPs `_one` records for a link: its IP host, or VirusTotal's DNS answers."""
    if facts.ip_host:
        return [facts.ip_host]
    return [ip for ip, _ in _a_records([(r, "") for r in results])][:MAX_IPS]


def _checking(count: int, ti: ThreatIntelService, ctx: AgentContext) -> str:
    """Progress message: how many links and which sources (never the links themselves)."""
    sources = ti.answering(URL_SOURCES, allow_external=ctx.allow_external)
    names = ", ".join(SOURCE_LABELS[s] for s in sources) or "local heuristics only"
    return f"Checking {count} link{'s' if count != 1 else ''}: {names}"


def _a_records(cited: Sequence[tuple[TiResult, str]]) -> list[tuple[str, str]]:
    """Distinct valid IPs from VirusTotal's recorded DNS answers, each with the artifact of the
    verdict it came from. The answers are third-party data, so anything not an IP is dropped."""
    records: dict[str, str] = {}
    for result, artifact_id in cited:
        for value in result.detail.get("a_records", []):
            try:
                ip = str(ipaddress.ip_address(str(value)))
            except ValueError:
                continue
            records.setdefault(ip, artifact_id)
    return list(records.items())


class _Collector:
    """Entities, relations, signals and the S3 hint for one evidence item's URLs."""

    def __init__(self, evidence: EvidenceItem) -> None:
        self.evidence = evidence
        self.entities: dict[tuple[str, str], Entity] = {}
        self.relations: list[Relation] = []
        self.signals: list[Signal] = []
        self.tool_run_ids: list[str] = []
        self.s3: StageHint | None = None

    def entity(self, entity: Entity) -> Entity:
        return self.entities.setdefault((entity.type, entity.value), entity)

    def relate(self, src: Entity, rel: str, dst: Entity, artifact_id: str) -> None:
        self.relations.append(Relation(src=src, rel=rel, dst=dst, artifact_id=artifact_id))

    def signal(
        self,
        name: str,
        family: SignalFamily,
        severity: Severity,
        confidence: float,
        detail: str,
        artifact_id: str,
        subject: str,
    ) -> None:
        self.signals.append(
            Signal(
                name=name,
                family=family,
                severity=severity,
                confidence=round(confidence, 2),
                detail=detail,
                artifact_id=artifact_id,
                subject=subject,
            )
        )

    def hint(self, confidence: float, reason: str, artifact_id: str) -> None:
        """One S3 hint per evidence item: the strongest reason, citing every artifact."""
        artifacts = [*(self.s3.artifact_ids if self.s3 else []), artifact_id]
        if self.s3 is None or confidence > self.s3.confidence:
            self.s3 = StageHint(
                stage="S3_PHISHING_DELIVERY",
                confidence=round(confidence, 2),
                reason=reason,
                artifact_ids=artifacts,
            )
        else:
            self.s3 = self.s3.model_copy(update={"artifact_ids": artifacts})

    def build(self, agent: str) -> AgentFinding:
        malicious = sum(s.name.startswith("ti_") for s in self.signals)
        return AgentFinding(
            agent=agent,
            evidence_id=self.evidence.id,
            tool_run_ids=self.tool_run_ids,
            entities=list(self.entities.values()),
            relations=self.relations,
            signals=self.signals,
            stage_hints=[self.s3] if self.s3 else [],
            summary=f"{len(self.entities)} URL entities, {malicious} threat-intel flags",
        )
