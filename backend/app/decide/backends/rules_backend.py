"""Rules decision backend: deterministic keyword and regex heuristics, always available.

It needs no model, no network and no key, so it is the offline default and the fallback when
Laya or the LLM fails. Indicators come from `rules_patterns`; the stage choice and the
manipulation score are derived from the indicators plus a few direct stage cues.
"""

from collections.abc import Iterable, Sequence

from app.decide.backends import rules_patterns as rp
from app.decide.questions import BENIGN, FRAUD_RELATED_ID, OTHER
from app.decide.types import (
    Answer,
    BackendName,
    Choice,
    Noul,
    Question,
    Score,
    choice_answer,
    noul_answer,
    score_answer,
)


class RulesBackend:
    """Heuristic answers for the VAJRANEX question set (see `app.decide.questions`)."""

    name: BackendName = "rules"
    model: str | None = "rules-v1"
    revision: str | None = None
    context_tokens: int | None = None  # regexes read any length

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    async def answer(
        self, states: Sequence[str], questions: Sequence[Question]
    ) -> list[dict[str, Answer]]:
        return [self.answer_one(state, questions) for state in states]

    def answer_one(self, state: str, questions: Sequence[Question]) -> dict[str, Answer]:
        """Answer every question about one state. Unknown noul ids get the prior."""
        indicators = indicator_probabilities(state)
        answers: dict[str, Answer] = {}
        for question in questions:
            if isinstance(question, Noul):
                p = indicators.get(question.id, rp.PRIOR)
                answers[question.id] = noul_answer(question.id, p)
            elif isinstance(question, Choice):
                answers[question.id] = _stage_answer(question, state, indicators)
            elif isinstance(question, Score):
                answers[question.id] = _intensity_answer(question, indicators)
        return answers


def indicator_probabilities(state: str) -> dict[str, float]:
    """P(true) for every indicator noul plus `is_fraud_related`."""
    probabilities = {
        noul_id: _noisy_or(_matched_weights(state, cues)) for noul_id, cues in rp.NOUL_CUES.items()
    }
    fraud_evidence = [
        weight * _excess(probabilities[noul_id])
        for noul_id, weight in rp.FRAUD_EVIDENCE_WEIGHTS.items()
    ]
    direct = [weight for cues in rp.STAGE_CUES.values() for weight in _matched_weights(state, cues)]
    probabilities[FRAUD_RELATED_ID] = _noisy_or([*fraud_evidence, *direct])
    return probabilities


def _stage_answer(question: Choice, state: str, indicators: dict[str, float]) -> Answer:
    """Stage weights: indicator links and direct cues, scaled by how scam-like the text is."""
    fraud = indicators[FRAUD_RELATED_ID]
    evidence: dict[str, list[float]] = {}
    for noul_id, (stage, strength) in rp.STAGE_FROM_INDICATOR.items():
        evidence.setdefault(stage, []).append(strength * _excess(indicators[noul_id]))
    for stage, cues in rp.STAGE_CUES.items():
        evidence.setdefault(stage, []).extend(_matched_weights(state, cues))
    weights: dict[str, float] = {}
    for option in question.options:
        if option == BENIGN:
            weights[option] = 1.0 - fraud
        elif option == OTHER:
            weights[option] = rp.OTHER_STAGE_WEIGHT
        else:
            weights[option] = fraud * _noisy_or(evidence.get(option, []), prior=0.0)
    return choice_answer(question.id, weights)


def _intensity_answer(question: Score, indicators: dict[str, float]) -> Answer:
    """Spread probability around the expected level implied by manipulation pressure."""
    pressure = _noisy_or(
        [weight * _excess(indicators[noul_id]) for noul_id, weight in rp.PRESSURE_WEIGHTS.items()],
        prior=0.0,
    )
    top = len(question.levels) - 1
    expected = pressure * top
    weights = [max(0.0, 1.0 - abs(level - expected)) for level in range(top + 1)]
    return score_answer(question.id, weights)


def _matched_weights(state: str, cues: Iterable[rp.Cue]) -> list[float]:
    """Weights of the cues that match `state` at least once without being negated."""
    return [cue.weight for cue in cues if _matches(state, cue)]


def _matches(state: str, cue: rp.Cue) -> bool:
    for match in cue.pattern.finditer(state):
        if not cue.negatable or not _negated(state, match.start(), match.group(0)):
            return True
    return False


def _negated(state: str, start: int, matched: str) -> bool:
    before = state[max(0, start - rp.NEGATION_WINDOW) : start]
    return bool(rp.NEGATION_INSIDE_RE.search(matched) or rp.NEGATION_BEFORE_RE.search(before))


def _excess(p: float) -> float:
    """Evidence above the prior, rescaled to [0, 1]: unmatched indicators contribute nothing."""
    return max(0.0, p - rp.PRIOR) / (1.0 - rp.PRIOR)


def _noisy_or(weights: Iterable[float], prior: float = rp.PRIOR) -> float:
    """1 - (1 - prior) * prod(1 - w): independent pieces of evidence for the same statement."""
    remaining = 1.0 - prior
    for weight in weights:
        remaining *= 1.0 - weight
    return 1.0 - remaining
