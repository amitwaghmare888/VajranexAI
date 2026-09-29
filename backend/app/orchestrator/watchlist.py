"""Watchlist matching for an investigation run (campaign-intelligence skill).

Every real identifier the run's findings mention is looked up on the workspace watchlist. Each
hit is a `watchlist_lookup` artifact (the evidence for a `watchlist` family claim) and a
`watchlist_matches` row; the first time a case matches an entry, every active member of the
workspace gets an in-app notification. Re-running a case records the match again for the run
but does not notify again.
"""

from sqlmodel import Session

from app.core.normalize import safe_label
from app.corroboration.engine import WatchlistFact
from app.kg.store import LINK_IDENTIFIER_TYPES, node_key
from app.orchestrator.pipeline import RunState
from app.orchestrator.provenance import Provenance
from app.repositories.cases import CaseRepository
from app.repositories.notifications import NotificationRepository
from app.repositories.users import UserRepository
from app.repositories.watchlist import WatchlistRepository

NOTIFICATION_KIND = "watchlist_match"
MAX_TITLE_CASE_CHARS = 100


def match_watchlist(session: Session, state: RunState, prov: Provenance) -> list[WatchlistFact]:
    """Facts for the watchlisted identifiers of this run (empty when none matches)."""
    request = state.request
    written = {
        node_key(entity.type, entity.value): entity.raw
        for finding in state.findings
        for entity in finding.entities
        if entity.type in LINK_IDENTIFIER_TYPES
    }
    watchlist = WatchlistRepository(session)
    entries = watchlist.by_keys(request.workspace_id, written)
    if not entries:
        return []
    run = prov.start("watchlist_lookup", "1", params={"identifiers": len(written)})
    facts = []
    for key, entry in sorted(entries.items()):
        label = written[key]
        artifact = prov.artifact(
            run,
            "watchlist_match",
            {"key": key, "entry_id": entry.id, "status": entry.status},
            span=label,
        )
        facts.append(WatchlistFact(entry.entity_type, label, entry.status, artifact.id))
        first_in_case = not watchlist.case_has_match(entry.id, request.case_id)
        watchlist.add_match(request.workspace_id, entry.id, request.case_id, request.run_id)
        if first_in_case:
            _notify(
                session,
                state,
                entry.entity_type,
                safe_label(entry.entity_type, label),
                entry.status,
            )
    prov.finish(run, {"matches": len(facts)})
    return facts


def _notify(session: Session, state: RunState, entity_type: str, label: str, status: str) -> None:
    request = state.request
    case = CaseRepository(session).get(request.workspace_id, request.case_id)
    if case is None:
        return
    notifications = NotificationRepository(session)
    for user in UserRepository(session).active_in_workspace(request.workspace_id):
        notifications.create(
            workspace_id=request.workspace_id,
            user_id=user.id,
            kind=NOTIFICATION_KIND,
            title=f"Watchlist match: {entity_type} {label} ({status})",
            body=f"{case.reference} · {case.title[:MAX_TITLE_CASE_CHARS]}",
            link=f"/cases/{case.id}",
        )
