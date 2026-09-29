"""Campaigns (campaign-intelligence skill): groups of cases linked by shared identifiers or
similar evidence text, with a name, risk, stages, active span and the identifiers they share.

Detection (`app/campaigns/detection.py`) runs on every request over the workspace's cases, their
graph mentions and their evidence text, so the page is always current.
"""

import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime

from sqlmodel import Session, col, select

from app.campaigns.detection import CampaignConfig, CaseProfile, Group, detect, load_config
from app.core.clock import as_utc
from app.core.errors import NotFound
from app.core.normalize import organization_name, safe_label
from app.kg.graph_view import ViewEdge
from app.kg.sqlite_store import SqliteGraphStore
from app.kg.store import case_key
from app.repositories.models import Case, Evidence, KgEdge
from app.services.graph_service import GraphService, GraphView
from app.stages.taxonomy import ORDER

MAX_TEXT_CHARS = 20_000  # evidence text per case used for similarity
_RISK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
# ponytail: detection runs per request (all pairs of eligible cases); store results from a
# background job once workspaces hold thousands of cases.


@dataclass(frozen=True, slots=True)
class SharedIdentifier:
    key: str
    type: str
    label: str
    case_count: int


@dataclass(frozen=True, slots=True)
class Campaign:
    id: str
    name: str
    risk: str | None
    cases: list[Case]
    shared_identifiers: list[SharedIdentifier]
    identifier_links: int
    text_links: int
    dominant_stage: str | None
    stage_distribution: dict[str, int]
    first_seen: datetime
    last_seen: datetime
    active_days: int
    group: Group


class CampaignService:
    def __init__(self, session: Session, config: CampaignConfig | None = None) -> None:
        self._session = session
        self._config = config or load_config()

    def detect(self, workspace_id: str) -> list[Campaign]:
        """Campaigns of the workspace, highest risk first, then largest."""
        cases = {
            c.id: c
            for c in self._session.exec(select(Case).where(Case.workspace_id == workspace_id))
        }
        mentions: dict[str, set[str]] = defaultdict(set)
        for case_id, key in self._session.exec(
            select(KgEdge.case_id, KgEdge.dst_key).where(
                KgEdge.workspace_id == workspace_id, KgEdge.rel == "MENTIONS"
            )
        ):
            mentions[case_id].add(key)
        texts: dict[str, list[str]] = defaultdict(list)
        for case_id, text in self._session.exec(
            select(Evidence.case_id, Evidence.content_text).where(
                Evidence.workspace_id == workspace_id, col(Evidence.content_text).is_not(None)
            )
        ):
            texts[case_id].append(text or "")
        profiles = [
            CaseProfile(
                c.id,
                c.risk_level,
                frozenset(mentions[c.id]),
                "\n".join(texts[c.id])[:MAX_TEXT_CHARS],
            )
            for c in cases.values()
        ]
        labels = self._labels(workspace_id, mentions)
        found = [self._campaign(g, cases, mentions, labels) for g in detect(profiles, self._config)]
        return sorted(found, key=lambda c: (-_RISK.get(c.risk or "", -1), -len(c.cases), c.id))

    def graph(self, workspace_id: str, campaign_id: str) -> GraphView:
        """The campaign's cases and the identifiers they share (SHARES edges), plus SIMILAR_TEXT
        edges between cases linked by text. Raises `NotFound` for an unknown campaign."""
        campaign = next((c for c in self.detect(workspace_id) if c.id == campaign_id), None)
        if campaign is None:
            raise NotFound("Campaign not found")
        shared = {s.key for s in campaign.shared_identifiers}
        edges = [
            ViewEdge(
                f"{case_key(a)}|SHARES|{link.key}", case_key(a), link.key, "SHARES", None, (a,)
            )
            for link in campaign.group.links
            if link.key in shared
            for a in (link.a, link.b)
        ]
        edges += [
            ViewEdge(
                f"{case_key(link.a)}|SIMILAR_TEXT|{case_key(link.b)}",
                case_key(link.a),
                case_key(link.b),
                "SIMILAR_TEXT",
                None,
                (link.a, link.b),
            )
            for link in campaign.group.links
            if link.reason == "text"
        ]
        unique = list({e.id: e for e in edges}.values())
        keys = {case_key(c.id) for c in campaign.cases} | shared
        return GraphService(self._session).view(workspace_id, keys, unique)

    def _labels(self, workspace_id: str, mentions: dict[str, set[str]]) -> dict[str, str]:
        keys = {k for ks in mentions.values() for k in ks}
        return {n.key: n.label for n in SqliteGraphStore(self._session).nodes(workspace_id, keys)}

    def _campaign(
        self,
        group: Group,
        cases: dict[str, Case],
        mentions: dict[str, set[str]],
        labels: dict[str, str],
    ) -> Campaign:
        members = [cases[i] for i in group.case_ids]
        holders: Counter[str] = Counter(k for c in members for k in mentions[c.id])
        shared = []
        for key, count in sorted(holders.items(), key=lambda kv: (-kv[1], kv[0])):
            kind = key.split(":", 1)[0]
            if count > 1 and kind in self._config.link_types:
                label = safe_label(kind, labels.get(key, key))
                shared.append(SharedIdentifier(key, kind, label, count))
        stages = Counter(c.current_stage for c in members if c.current_stage)
        first = min(as_utc(c.created_at) for c in members)
        last = max(as_utc(c.updated_at) for c in members)
        return Campaign(
            id=hashlib.sha256("|".join(group.case_ids).encode()).hexdigest()[:12],
            name=_name(holders, labels, shared),
            risk=max(
                (c.risk_level for c in members if c.risk_level),
                key=lambda level: _RISK.get(level, -1),
                default=None,
            ),
            cases=sorted(members, key=lambda c: as_utc(c.created_at)),
            shared_identifiers=shared,
            identifier_links=sum(1 for link in group.links if link.reason == "identifier"),
            text_links=sum(1 for link in group.links if link.reason == "text"),
            dominant_stage=min(stages, key=lambda s: (-stages[s], ORDER.get(s, 99)), default=None),
            stage_distribution=dict(sorted(stages.items(), key=lambda kv: ORDER.get(kv[0], 99))),
            first_seen=first,
            last_seen=last,
            active_days=(last.date() - first.date()).days + 1,
            group=group,
        )


def _shares(case_id: str, key: str | None) -> ViewEdge:
    source = case_key(case_id)
    return ViewEdge(f"{source}|SHARES|{key}", source, key or "", "SHARES", None, (case_id,))


def _name(holders: Counter[str], labels: dict[str, str], shared: list[SharedIdentifier]) -> str:
    """The organisation most member cases name, else the most shared domain, else the most
    shared identifier."""
    for prefix in ("Organization:", "Domain:"):
        named = [(n, k) for k, n in holders.items() if k.startswith(prefix)]
        if named:
            _, key = min(named, key=lambda nk: (-nk[0], nk[1]))
            label = labels.get(key, key.split(":", 1)[1])
            return (
                organization_name(label)
                if prefix == "Organization:"
                else safe_label("Domain", label)
            )
    return f"Cases sharing {shared[0].label}" if shared else "Cases with similar messages"
