"""Workspace dashboard: KPIs with change over the period, stage distribution, reused
identifiers, recent cases and running investigations.

Each KPI's `previous` is its value as of the start of the period (the last 30 days), so the
delta reads "change over the period". Case status changes are not versioned, so "open cases"
at the start of the period counts cases created before it with their current status.
"""

import time
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, col, select

from app.core.clock import Clock, as_utc
from app.core.normalize import defang, mask_phone
from app.repositories.cases import CaseRepository
from app.repositories.models import Case, Claim, InvestigationRun, KgEdge, KgNode

PERIOD_DAYS = 30
TOP_IDENTIFIERS = 5
RECENT_CASES = 5
HIGH_RISK = frozenset({"HIGH", "CRITICAL"})
# Identifier types whose reuse across cases links them (as in the corroboration node).
LINK_TYPES = frozenset({"Phone", "Email", "URL", "Domain", "Account", "IP"})


@dataclass(frozen=True, slots=True)
class Kpi:
    value: int
    previous: int


@dataclass(frozen=True, slots=True)
class ReusedIdentifier:
    type: str
    safe_value: str
    case_count: int
    case_ids: list[str]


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
    """Per-workspace summaries kept for a few seconds (the dashboard polls; counts may lag by
    at most `ttl_seconds`)."""

    def __init__(self, ttl_seconds: float) -> None:
        self._ttl = ttl_seconds
        self._items: dict[str, tuple[float, DashboardSummary]] = {}

    def get(self, workspace_id: str) -> DashboardSummary | None:
        item = self._items.get(workspace_id)
        if item is None or item[0] < time.monotonic():
            return None
        return item[1]

    def put(self, workspace_id: str, summary: DashboardSummary) -> None:
        self._items[workspace_id] = (time.monotonic() + self._ttl, summary)


class DashboardService:
    def __init__(self, session: Session, clock: Clock, cache: SummaryCache) -> None:
        self._session = session
        self._clock = clock
        self._cache = cache

    def summary(self, workspace_id: str) -> DashboardSummary:
        """The workspace summary, from the short-lived cache when fresh."""
        cached = self._cache.get(workspace_id)
        if cached is not None:
            return cached
        summary = self._build(workspace_id)
        self._cache.put(workspace_id, summary)
        return summary

    def _build(self, workspace_id: str) -> DashboardSummary:
        now = self._clock()
        start = now - timedelta(days=PERIOD_DAYS)
        # ponytail: whole-workspace scans in Python; fine for prototype sizes (hundreds of
        # cases), move to SQL aggregates if a workspace grows to many thousands.
        cases = list(self._session.exec(select(Case).where(Case.workspace_id == workspace_id)))
        before = {c.id for c in cases if as_utc(c.created_at) < start}
        runs = list(
            self._session.exec(
                select(InvestigationRun).where(InvestigationRun.workspace_id == workspace_id)
            )
        )
        latest_now = _latest_succeeded(runs, None)
        latest_then = _latest_succeeded(runs, start)
        mentions = self._mentions(workspace_id)
        return DashboardSummary(
            period_days=PERIOD_DAYS,
            generated_at=now,
            open_cases=Kpi(
                value=sum(c.status != "closed" for c in cases),
                previous=sum(c.status != "closed" for c in cases if c.id in before),
            ),
            high_risk_cases=Kpi(
                value=sum(c.risk_level in HIGH_RISK for c in cases),
                previous=sum(
                    run.report_json.get("risk_level") in HIGH_RISK for run in latest_then.values()
                ),
            ),
            confirmed_claims=Kpi(
                value=self._confirmed(latest_now), previous=self._confirmed(latest_then)
            ),
            cross_case_links=Kpi(value=_links(mentions, None), previous=_links(mentions, before)),
            total_cases=len(cases),
            cases_per_stage=dict(Counter(c.current_stage for c in cases if c.current_stage)),
            reused_identifiers=self._reused(workspace_id, mentions, cases),
            recent_cases=self._recent(workspace_id, cases),
            running=_running(runs, {c.id: c for c in cases}),
        )

    def _confirmed(self, latest: dict[str, InvestigationRun]) -> int:
        if not latest:
            return 0
        ids = [run.id for run in latest.values()]
        rows = self._session.exec(
            select(Claim.id).where(
                col(Claim.investigation_run_id).in_(ids), Claim.status == "CONFIRMED"
            )
        )
        return len(list(rows))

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

    def _reused(
        self, workspace_id: str, mentions: dict[str, set[str]], cases: Sequence[Case]
    ) -> list[ReusedIdentifier]:
        shared = {k: v for k, v in mentions.items() if len(v) > 1}
        top = sorted(shared, key=lambda k: (-len(shared[k]), k))[:TOP_IDENTIFIERS]
        if not top:
            return []
        nodes = {
            n.key: n
            for n in self._session.exec(
                select(KgNode).where(KgNode.workspace_id == workspace_id, col(KgNode.key).in_(top))
            )
        }
        updated = {c.id: as_utc(c.updated_at) for c in cases}
        items = []
        for key in top:
            node = nodes.get(key)
            if node is None:
                continue
            case_ids = sorted(shared[key], key=lambda cid: updated.get(cid, _EPOCH), reverse=True)
            items.append(
                ReusedIdentifier(
                    type=node.type,
                    safe_value=safe_value(node.type, node.label),
                    case_count=len(case_ids),
                    case_ids=case_ids,
                )
            )
        return items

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


_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def safe_value(entity_type: str, label: str) -> str:
    """Display form for overviews: phones masked, links and domains defanged."""
    if entity_type == "Phone":
        return mask_phone(label)
    if entity_type in ("URL", "Domain"):
        return defang(label)
    return label


def _latest_succeeded(
    runs: Sequence[InvestigationRun], before: datetime | None
) -> dict[str, InvestigationRun]:
    """Latest succeeded run per case, optionally among those finished before `before`."""
    latest: dict[str, InvestigationRun] = {}
    for run in runs:
        if run.status != "succeeded" or run.finished_at is None:
            continue
        finished = as_utc(run.finished_at)
        if before is not None and finished >= before:
            continue
        current = latest.get(run.case_id)
        if current is None or finished > as_utc(current.finished_at or finished):
            latest[run.case_id] = run
    return latest


def _links(mentions: dict[str, set[str]], cases: set[str] | None) -> int:
    """Identifiers shared by two or more cases (restricted to `cases` when given)."""
    return sum(len(v if cases is None else v & cases) > 1 for v in mentions.values())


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
