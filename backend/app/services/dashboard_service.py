"""Workspace dashboard: KPIs with their change over the period and a sparkline series, stage
distribution, reused identifiers, recent cases and running investigations.

The period is 7, 30 or 90 days. KPIs are counts "as of" a time (see `dashboard_kpis`); case
status changes are not versioned, so "open cases" at a past time counts the cases created by
then with their current status. The stage chart and the reused identifiers cover the cases
active (updated) in the period.
"""

import time
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlmodel import Session, col, func, select

from app.core.clock import Clock, as_utc
from app.core.normalize import defang, mask_phone
from app.repositories.cases import CaseRepository
from app.repositories.models import Case, Claim, InvestigationRun, KgEdge, KgNode
from app.services.dashboard_kpis import (
    RANGES,
    Kpi,
    RunOutcome,
    counter,
    kpi,
    latest_sum,
    link_times,
)

TOP_IDENTIFIERS = 4
RECENT_CASES = 5
HIGH_RISK = frozenset({"HIGH", "CRITICAL"})
# Identifier types whose reuse across cases links them (as in the corroboration node).
LINK_TYPES = frozenset({"Phone", "Email", "URL", "Domain", "Account", "IP"})


@dataclass(frozen=True, slots=True)
class ReusedIdentifier:
    key: str
    type: str
    safe_value: str
    value: str
    case_count: int


@dataclass(frozen=True, slots=True)
class RecentCase:
    id: str
    reference: str
    title: str
    risk_level: str | None
    current_stage: str | None
    evidence_count: int
    last_activity: datetime


@dataclass(frozen=True, slots=True)
class RunningInvestigation:
    run_id: str
    case_id: str
    reference: str
    title: str
    status: str
    current_node: str | None
    started_at: datetime | None


@dataclass(frozen=True, slots=True)
class DashboardSummary:
    period: str
    period_days: int
    generated_at: datetime
    open_cases: Kpi
    high_risk_cases: Kpi
    confirmed_claims: Kpi
    cross_case_links: Kpi
    total_cases: int
    cases_per_stage: dict[str, int]
    reused_identifiers: list[ReusedIdentifier]
    recent_cases: list[RecentCase]
    running: list[RunningInvestigation] = field(default_factory=list)


class SummaryCache:
    """Summaries per workspace and range, kept for a few seconds (the dashboard polls; counts
    may lag by at most `ttl_seconds`)."""

    def __init__(self, ttl_seconds: float) -> None:
        self._ttl = ttl_seconds
        self._items: dict[tuple[str, str], tuple[float, DashboardSummary]] = {}

    def get(self, workspace_id: str, period: str) -> DashboardSummary | None:
        item = self._items.get((workspace_id, period))
        if item is None or item[0] < time.monotonic():
            return None
        return item[1]

    def put(self, workspace_id: str, period: str, summary: DashboardSummary) -> None:
        self._items[(workspace_id, period)] = (time.monotonic() + self._ttl, summary)


class DashboardService:
    def __init__(self, session: Session, clock: Clock, cache: SummaryCache) -> None:
        self._session = session
        self._clock = clock
        self._cache = cache

    def summary(self, workspace_id: str, period: str = "30d") -> DashboardSummary:
        """The workspace summary over `period` (a `RANGES` key), from the short-lived cache
        when fresh. Raises `KeyError` for an unknown period (the router validates it)."""
        cached = self._cache.get(workspace_id, period)
        if cached is not None:
            return cached
        summary = self._build(workspace_id, period)
        self._cache.put(workspace_id, period, summary)
        return summary

    def _build(self, workspace_id: str, period: str) -> DashboardSummary:
        days, step = RANGES[period]
        now = self._clock()
        start = now - timedelta(days=days)
        cases = list(self._session.exec(select(Case).where(Case.workspace_id == workspace_id)))
        created = {c.id: as_utc(c.created_at) for c in cases}
        active = [c for c in cases if as_utc(c.updated_at) >= start]
        runs = list(
            self._session.exec(
                select(InvestigationRun).where(InvestigationRun.workspace_id == workspace_id)
            )
        )
        outcomes = self._outcomes(workspace_id, runs)
        mentions = self._mentions(workspace_id)
        active_ids = {c.id for c in active}
        return DashboardSummary(
            period=period,
            period_days=days,
            generated_at=now,
            open_cases=kpi(
                counter(created[c.id] for c in cases if c.status != "closed"), now, days, step
            ),
            high_risk_cases=kpi(latest_sum(outcomes, lambda r: r.high_risk), now, days, step),
            confirmed_claims=kpi(
                latest_sum(outcomes, lambda r: r.confirmed_claims), now, days, step
            ),
            cross_case_links=kpi(counter(link_times(mentions.values(), created)), now, days, step),
            total_cases=len(cases),
            cases_per_stage=dict(Counter(c.current_stage for c in active if c.current_stage)),
            reused_identifiers=self._reused(
                workspace_id, {k: v & active_ids for k, v in mentions.items()}
            ),
            recent_cases=self._recent(workspace_id, cases),
            running=_running(runs, {c.id: c for c in cases}),
        )

    def _outcomes(self, workspace_id: str, runs: Sequence[InvestigationRun]) -> list[RunOutcome]:
        """Succeeded runs with their risk and number of confirmed claims (one count query)."""
        confirmed: dict[str | None, int] = dict(
            self._session.exec(
                select(Claim.investigation_run_id, func.count())
                .where(Claim.workspace_id == workspace_id, Claim.status == "CONFIRMED")
                .group_by(col(Claim.investigation_run_id))
            ).all()
        )
        return [
            RunOutcome(
                case_id=r.case_id,
                finished_at=as_utc(r.finished_at),
                high_risk=r.report_json.get("risk_level") in HIGH_RISK,
                confirmed_claims=confirmed.get(r.id, 0),
            )
            for r in runs
            if r.status == "succeeded" and r.finished_at is not None
        ]

    def _mentions(self, workspace_id: str) -> dict[str, set[str]]:
        """Cases mentioning each entity key."""
        rows = self._session.exec(
            select(KgEdge.dst_key, KgEdge.case_id).where(
                KgEdge.workspace_id == workspace_id, KgEdge.rel == "MENTIONS"
            )
        )
        cases: dict[str, set[str]] = defaultdict(set)
        for key, case_id in rows:
            if key.split(":", 1)[0] in LINK_TYPES:
                cases[key].add(case_id)
        return cases

    def _reused(self, workspace_id: str, mentions: dict[str, set[str]]) -> list[ReusedIdentifier]:
        shared = {k: len(v) for k, v in mentions.items() if len(v) > 1}
        top = sorted(shared, key=lambda k: (-shared[k], k))[:TOP_IDENTIFIERS]
        if not top:
            return []
        nodes = {
            n.key: n
            for n in self._session.exec(
                select(KgNode).where(KgNode.workspace_id == workspace_id, col(KgNode.key).in_(top))
            )
        }
        return [
            ReusedIdentifier(
                key=key,
                type=node.type,
                safe_value=safe_value(node.type, node.label),
                value=node.label,
                case_count=shared[key],
            )
            for key in top
            if (node := nodes.get(key)) is not None
        ]

    def _recent(self, workspace_id: str, cases: Sequence[Case]) -> list[RecentCase]:
        recent = sorted(cases, key=lambda c: as_utc(c.updated_at), reverse=True)[:RECENT_CASES]
        counts = CaseRepository(self._session).evidence_counts(workspace_id, [c.id for c in recent])
        return [
            RecentCase(
                id=c.id,
                reference=c.reference,
                title=c.title,
                risk_level=c.risk_level,
                current_stage=c.current_stage,
                evidence_count=counts.get(c.id, 0),
                last_activity=c.updated_at,
            )
            for c in recent
        ]


def safe_value(entity_type: str, label: str) -> str:
    """Display form for overviews: phones masked, links and domains defanged."""
    if entity_type == "Phone":
        return mask_phone(label)
    if entity_type in ("URL", "Domain"):
        return defang(label)
    return label


def _running(
    runs: Sequence[InvestigationRun], cases: dict[str, Case]
) -> list[RunningInvestigation]:
    active = [r for r in runs if r.status in ("queued", "running") and r.case_id in cases]
    return [
        RunningInvestigation(
            run_id=r.id,
            case_id=r.case_id,
            reference=cases[r.case_id].reference,
            title=cases[r.case_id].title,
            status=r.status,
            current_node=r.current_node,
            started_at=r.started_at,
        )
        for r in sorted(active, key=lambda r: as_utc(r.created_at))
    ]
