"""Stage sequences as prefix evaluation points (docs/EVALUATION.md, section 2.2).

A prefix ending at message k is scored for the current stage when message k shows a stage, and for
the next stage when a later message shows a stage not yet reached. The prefix is investigated as
one pasted chat in the WhatsApp export format.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.schemas import StageId
from eval.dataset import StageSequence, latest, stage_ids

_START = datetime(2026, 10, 1, 10, 0)


@dataclass(frozen=True, slots=True)
class Prefix:
    sequence_id: str
    k: int  # number of messages in the prefix (1-based end)
    chat: str
    reached: list[StageId]
    current: StageId | None
    next_stages: list[StageId]  # empty: not scored for next stage


def chat_text(sequence: StageSequence, k: int) -> str:
    """The first k messages as a WhatsApp export (one line per message, 3 minutes apart)."""
    lines = []
    for index, message in enumerate(sequence.messages[:k]):
        when = _START + timedelta(minutes=3 * index)
        name = sequence.scammer if message.sender == "scammer" else sequence.victim
        lines.append(f"{when:%d/%m/%Y, %H:%M} - {name}: {message.text}")
    return "\n".join(lines) + "\n"


def prefixes(sequence: StageSequence) -> list[Prefix]:
    """Every scored prefix of one sequence."""
    out = []
    seen: list[str] = []
    for k, message in enumerate(sequence.messages, start=1):
        seen += message.stages
        if not message.stages:
            continue
        reached = stage_ids(seen)
        out.append(
            Prefix(
                sequence_id=sequence.id,
                k=k,
                chat=chat_text(sequence, k),
                reached=reached,
                current=latest(reached),
                next_stages=_next_new(sequence, k, set(reached)),
            )
        )
    return out


def _next_new(sequence: StageSequence, k: int, reached: set[str]) -> list[StageId]:
    for later in sequence.messages[k:]:
        new = [s for s in stage_ids(later.stages) if s not in reached]
        if new:
            return new
    return []
