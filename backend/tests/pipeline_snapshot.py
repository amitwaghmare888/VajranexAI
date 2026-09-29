"""A run's recorded results in a comparable form: tool runs, artifacts, graph, claims, report.

Timestamps and latencies are left out and ids become stable labels ("artifact#3"). Tool runs,
claims and the graph keep their recording order; artifacts are grouped by their tool run, in
recording order within it (a concurrent run may write one tool run's artifacts later). Used to
check the concurrent agents node against a snapshot taken from the sequential implementation.
"""

import json
import re
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlmodel import Session

from app.orchestrator.contracts import RunRequest

SNAPSHOT_TEXTS = [
    "Dear candidate, TechNova Careers HR here. Complete your verification at "
    "http://technova-careers.in/verify and pay Rs 2,500 registration fee today. "
    "Also update KYC at http://sbi-kyc-update.in/login urgently. Call +91 98765 43210.",
    "Final reminder: open http://testsafebrowsing.appspot.com/s/phishing.html to claim.",
]
SNAPSHOT_LLM_REPLY = {
    "organizations": [{"value": "TechNova Careers", "evidence_span": "TechNova Careers HR"}],
    "sender_roles": [{"value": "HR", "evidence_span": "HR here"}],
    "scam_indicators": [
        {"indicator": "payment_request", "evidence_span": "pay Rs 2,500 registration fee"}
    ],
}
SNAPSHOT_FILE = Path(__file__).parent / "fixtures" / "pipeline" / "sequential_snapshot.json"
_VOLATILE = {"latency_ms", "generated_at"}
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def _rows(session: Session, sql: str, **params: Any) -> list[dict[str, Any]]:
    return [dict(row._mapping) for row in session.execute(text(sql), params)]


def _stable(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(("{", "[")):
        value = json.loads(value)
    if isinstance(value, dict):
        return {k: _stable(v) for k, v in value.items() if k not in _VOLATILE}
    if isinstance(value, list):
        return [_stable(v) for v in value]
    return value


def snapshot(session: Session, request: RunRequest, report: dict[str, Any]) -> dict[str, Any]:
    run = {"run": request.run_id}
    evidence = {
        row["id"]: index
        for index, row in enumerate(
            _rows(
                session,
                "SELECT id FROM evidence WHERE case_id = :case ORDER BY rowid",
                case=request.case_id,
            )
        )
    }
    tool_runs = _rows(
        session,
        "SELECT id, tool, evidence_id, params_json, meta_json, status FROM tool_runs "
        "WHERE investigation_run_id = :run ORDER BY rowid",
        **run,
    )
    order = {row["id"]: index for index, row in enumerate(tool_runs)}
    artifacts = _rows(
        session,
        "SELECT a.id, a.tool_run_id, a.kind, a.payload_json, a.span_text FROM artifacts a "
        "JOIN tool_runs t ON t.id = a.tool_run_id WHERE t.investigation_run_id = :run "
        "ORDER BY a.rowid",
        **run,
    )
    artifacts.sort(key=lambda row: order[row["tool_run_id"]])  # stable: rowid order within
    claims = _rows(
        session,
        "SELECT id, template_id, statement, status, severity, confidence, stage_id, "
        "mitre_ids_json "
        "FROM claims WHERE investigation_run_id = :run ORDER BY rowid",
        **run,
    )
    edges = _rows(
        session,
        "SELECT src_key, rel, dst_key FROM kg_edges WHERE case_id = :case",
        case=request.case_id,
    )
    labels = {
        request.case_id: "case",
        request.run_id: "run",
        request.workspace_id: "workspace",
        **{key: f"evidence#{index}" for key, index in evidence.items()},
        **{key: f"tool_run#{index}" for key, index in order.items()},
        **{row["id"]: f"artifact#{index}" for index, row in enumerate(artifacts)},
        **{row.pop("id"): f"claim#{index}" for index, row in enumerate(claims)},
    }
    result = {
        "tool_runs": [
            {
                "tool": row["tool"],
                "evidence": evidence.get(row["evidence_id"]),
                "params": _stable(row["params_json"]),
                "meta": _stable(row["meta_json"]),
                "status": row["status"],
            }
            for row in tool_runs
        ],
        "artifacts": [
            {
                "tool_run": order[row["tool_run_id"]],
                "kind": row["kind"],
                "payload": _stable(row["payload_json"]),
                "span": row["span_text"],
            }
            for row in artifacts
        ],
        "claims": [_stable(row) for row in claims],
        "edges": edges,
        "report": {
            key: _stable(report.get(key))
            for key in (
                "risk_level",
                "current_stage",
                "reached_stages",
                "predicted_next",
                "limitations",
                "identifiers",
            )
        },
    }
    dumped = json.dumps(result, sort_keys=True, default=str)
    labelled: dict[str, Any] = json.loads(
        _UUID.sub(lambda m: labels.get(m.group(0), "uuid?"), dumped)
    )
    labelled["edges"].sort(key=lambda e: (e["src_key"], e["rel"], e["dst_key"]))
    return _sorted_citations(labelled)  # type: ignore[no-any-return]


def _sorted_citations(value: Any) -> Any:
    """Lists of cited artifacts are sets (the report orders them by id), so sort the labels."""
    if isinstance(value, dict):
        return {k: _sorted_citations(v) for k, v in value.items()}
    if isinstance(value, list):
        items = [_sorted_citations(v) for v in value]
        if items and all(isinstance(v, str) and v.startswith("artifact#") for v in items):
            return sorted(items, key=lambda v: int(v.split("#")[1]))
        return items
    return value
