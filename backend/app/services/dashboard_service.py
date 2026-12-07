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
from app.core.normalize import safe_label
from app.core.schemas import StageId
from app.kg.store import CROSS_CASE_TYPES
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
from app.stages.taxonomy import STAGES

TOP_IDENTIFIERS = 4
RECENT_CASES = 8
HIGH_RISK = frozenset({"HIGH", "CRITICAL"})

_STAGE_ALIASES: dict[str, StageId] = {}
for _stage in STAGES:
    _STAGE_ALIASES[_stage.id.upper()] = _stage.id
    _STAGE_ALIASES[_stage.code.upper()] = _stage.id
    _STAGE_ALIASES[_stage.name.upper()] = _stage.id
    _STAGE_ALIASES[_stage.name.upper().replace(" ", "_")] = _stage.id
    _STAGE_ALIASES[_stage.id.split("_", 1)[1].upper()] = _stage.id


def normalize_stage(raw: str | None) -> StageId | None:
    """Normalize stored stage codes/labels/variants into a canonical S1..S8 StageId."""
    if not raw:
        return None
    cleaned = raw.strip().upper().replace("-", "_").replace(" ", "_")
    if cleaned in _STAGE_ALIASES:
        return _STAGE_ALIASES[cleaned]
    prefix = cleaned.split("_", 1)[0]
    if prefix in _STAGE_ALIASES:
        return _STAGE_ALIASES[prefix]
    for stage in STAGES:
        if cleaned == stage.name.upper().replace(" ", "_"):
            return stage.id
    return None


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

    def summary(self, workspace_id: str, period: str = "all") -> DashboardSummary:
        """The workspace summary over `period` (a `RANGES` key), from the short-lived cache
        when fresh. Raises `KeyError` for an unknown period (the router validates it)."""
        cached = self._cache.get(workspace_id, period)
        if cached is not None:
            return cached
        summary = self._build(workspace_id, period)
        self._cache.put(workspace_id, period, summary)
        return summary

    def _build(self, workspace_id: str, period: str) -> DashboardSummary:
        base_days, step = RANGES[period]
        now = self._clock()
        cases = list(self._session.exec(select(Case).where(Case.workspace_id == workspace_id)))
        created = {c.id: as_utc(c.created_at) for c in cases}

        if period == "all":
            scoped_cases = cases
            if created:
                earliest = min(created.values())
                days = max(30, min(365, (now - earliest).days + 1))
            else:
                days = 30
            step = max(1, days // 30)
        else:
            days = base_days
            start = now - timedelta(days=days)
            scoped_cases = [c for c in cases if as_utc(c.updated_at) >= start]

        scoped_ids = {c.id for c in scoped_cases}
        scoped_created = {cid: ts for cid, ts in created.items() if cid in scoped_ids}
        runs = list(
            self._session.exec(
                select(InvestigationRun).where(InvestigationRun.workspace_id == workspace_id)
            )
        )
        outcomes = [o for o in self._outcomes(workspace_id, runs) if o.case_id in scoped_ids]
        mentions = self._mentions(workspace_id)
        scoped_mentions = {k: v & scoped_ids for k, v in mentions.items()}

        stage_counts: Counter[StageId] = Counter()
        for case in scoped_cases:
            stage = normalize_stage(case.current_stage)
            if stage is not None:
                stage_counts[stage] += 1

        return DashboardSummary(
            period=period,
            period_days=days,
            generated_at=now,
            open_cases=kpi(
                counter(scoped_created[c.id] for c in scoped_cases if c.status != "closed"),
                now,
                days,
                step,
            ),
            high_risk_cases=kpi(latest_sum(outcomes, lambda r: r.high_risk), now, days, step),
            confirmed_claims=kpi(
                latest_sum(outcomes, lambda r: r.confirmed_claims), now, days, step
            ),
            cross_case_links=kpi(
                counter(link_times(scoped_mentions.values(), scoped_created)), now, days, step
            ),
            total_cases=len(scoped_cases),
            cases_per_stage={str(stage): count for stage, count in stage_counts.items()},
            reused_identifiers=self._reused(workspace_id, scoped_mentions),
            recent_cases=self._recent(workspace_id, scoped_cases),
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
            if key.split(":", 1)[0] in CROSS_CASE_TYPES:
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
                safe_value=safe_label(node.type, node.label),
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
                current_stage=normalize_stage(c.current_stage),
                evidence_count=counts.get(c.id, 0),
                last_activity=c.updated_at,
            )
            for c in recent
        ]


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
