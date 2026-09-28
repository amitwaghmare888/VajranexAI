"""Normalised threat-intelligence results (kavach-port skill rule 3): one per source, never
collapsed into an opaque score, so corroboration can count sources separately."""

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Verdict = Literal["malicious", "suspicious", "clean", "unknown"]
IndicatorType = Literal["url", "domain", "ip", "phone"]
SourceMode = Literal["live", "fixtures", "disabled"]
BudgetPeriod = Literal["day", "month"]
SourceName = Literal[
    "virustotal", "safe_browsing", "urlhaus", "abuseipdb", "ipqs_url", "ipqs_phone"
]
# How the result was obtained, or why there is none.
LookupStatus = Literal[
    "ok",  # answered by the live API
    "cached",  # from the 24 h response cache
    "fixture",  # from recorded fixtures (USE_FIXTURES=true)
    "not_found",  # the source has no record of the indicator
    "not_configured",  # no API key
    "disabled",  # threat intelligence or the workspace's external calls are off
    "over_budget",  # 90 % of the daily or monthly quota used
    "rate_limited",  # the per-minute limit is reached
    "circuit_open",  # skipped after repeated failures
    "error",  # timeout, network or API error
    "timeout",  # cancelled when the investigation's enrichment time budget ran out
]
SOURCES: tuple[SourceName, ...] = (
    "virustotal",
    "safe_browsing",
    "urlhaus",
    "abuseipdb",
    "ipqs_url",
    "ipqs_phone",
)
SOURCE_LABELS: dict[str, str] = {
    "virustotal": "VirusTotal",
    "safe_browsing": "Google Safe Browsing",
    "urlhaus": "URLhaus",
    "abuseipdb": "AbuseIPDB",
    "ipqs_url": "IPQualityScore URL",
    "ipqs_phone": "IPQualityScore phone",
}


@dataclass(frozen=True, slots=True)
class Assessment:
    """What a source said about an indicator, parsed from its response."""

    verdict: Verdict
    score: float  # likelihood the indicator is malicious, 0 to 1
    raw_ref: str | None  # a public report link or record id (never an API key)
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class TiResult:
    source: SourceName
    indicator_type: IndicatorType
    indicator: str
    verdict: Verdict
    score: float
    raw_ref: str | None
    status: LookupStatus
    detail: dict[str, Any] = field(default_factory=dict)
    latency_ms: float | None = None

    @property
    def answered(self) -> bool:
        """True when the source actually assessed the indicator (live, cached or fixture)."""
        return self.status in ("ok", "cached", "fixture", "not_found")

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def unknown(
    source: SourceName, kind: IndicatorType, indicator: str, status: LookupStatus, reason: str
) -> TiResult:
    return TiResult(source, kind, indicator, "unknown", 0.0, None, status, {"reason": reason})
