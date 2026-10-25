"""Run every evaluation input through the pipeline (eval.harness) and keep each mode's answer.

Messages run twice: each in its own workspace (modes A to C and "D without cross-case") and all
in one shared workspace in id order (mode D, where identifiers can link cases). Sequence prefixes
and UCI messages run in their own workspaces.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from app.corroboration.engine import ClaimDraft
from app.stages.classifier import StageConfig
from eval.dataset import Message
from eval.harness import Captured, Harness, ThreatIntelMode
from eval.modes import Outcome, outcome
from eval.sequences import Prefix
from eval.uci import Sms

Progress = Callable[[str], None]


@dataclass(frozen=True, slots=True)
class ItemResult:
    item: Message
    outcomes: dict[str, Outcome]  # "A", "B", "C", "D_isolated", "D"
    claims: list[ClaimDraft]  # mode D (shared workspace)
    isolated: Captured
    seconds: float  # the isolated full run


@dataclass(frozen=True, slots=True)
class PrefixResult:
    prefix: Prefix
    outcomes: dict[str, Outcome]  # "A", "B", "C", "D"
    captured: Captured


@dataclass(frozen=True, slots=True)
class SmsResult:
    sms: Sms
    outcomes: dict[str, Outcome]  # "A", "B", "C", "D"


def isolated_outcomes(captured: Captured, config: StageConfig | None = None) -> dict[str, Outcome]:
    return {mode: outcome(captured, mode, config) for mode in ("A", "B", "C", "D")}


async def run_messages(
    items: Sequence[Message],
    folder: Path,
    fixtures: Path | None,
    *,
    threat_intel: ThreatIntelMode = "fixtures",
    shared: bool = True,
    progress: Progress | None = None,
) -> list[ItemResult]:
    harness = Harness(folder / "messages", fixtures, threat_intel)
    try:
        isolated: dict[str, Captured] = {}
        for index, item in enumerate(sorted(items, key=lambda m: m.id)):
            workspace = harness.new_workspace(f"isolated {item.id}")
            isolated[item.id] = await harness.investigate(workspace, [item.text], item.id)
            _tick(progress, "messages (own workspace)", index, len(items))
        together: dict[str, Captured] = {}
        if shared:
            workspace = harness.new_workspace("shared")
            for index, item in enumerate(sorted(items, key=lambda m: m.id)):
                together[item.id] = await harness.investigate(workspace, [item.text], item.id)
                _tick(progress, "messages (shared workspace)", index, len(items))
    finally:
        await harness.aclose()
    results = []
    for item in sorted(items, key=lambda m: m.id):
        own = isolated[item.id]
        outcomes = isolated_outcomes(own)
        outcomes["D_isolated"] = outcomes.pop("D")
        joint = together.get(item.id, own)
        outcomes["D"] = outcome(joint, "D")
        results.append(ItemResult(item, outcomes, joint.claims, own, own.seconds))
    return results


async def run_prefixes(
    prefixes: Sequence[Prefix], folder: Path, fixtures: Path | None, progress: Progress | None
) -> list[PrefixResult]:
    harness = Harness(folder / "sequences", fixtures)
    results = []
    try:
        for index, prefix in enumerate(prefixes):
            workspace = harness.new_workspace(f"{prefix.sequence_id}#{prefix.k}")
            captured = await harness.investigate(workspace, [prefix.chat], prefix.sequence_id)
            results.append(PrefixResult(prefix, isolated_outcomes(captured), captured))
            _tick(progress, "sequence prefixes", index, len(prefixes))
    finally:
        await harness.aclose()
    return results


async def run_sms(
    messages: Sequence[Sms], folder: Path, fixtures: Path | None, progress: Progress | None
) -> list[SmsResult]:
    harness = Harness(folder / "uci", fixtures)
    results = []
    try:
        for index, sms in enumerate(messages):
            workspace = harness.new_workspace(sms.id)
            captured = await harness.investigate(workspace, [sms.text], sms.id)
            results.append(SmsResult(sms, isolated_outcomes(captured)))
            _tick(progress, "UCI test messages", index, len(messages))
    finally:
        await harness.aclose()
    return results


def _tick(progress: Progress | None, what: str, index: int, total: int) -> None:
    done = index + 1
    if progress and (done == total or done % 250 == 0):
        progress(f"{what}: {done}/{total}")
