"""Split long evidence into overlapping chunks and merge the per-chunk answers.

Laya reads a limited number of tokens, so long text is split into chunks that fit, each chunk is
answered on its own, and the answers are merged (see the jev-decision-layer skill):

- noul:   max P(true) over chunks (one chunk showing the indicator is enough);
- choice: probabilities averaged over chunks, weighted by each chunk's `is_fraud_related`;
- score:  the answer of the chunk with the highest expected level (one manipulative chunk is
          enough, as for nouls).
"""

import re
from collections.abc import Callable, Sequence

from app.decide.questions import FRAUD_RELATED_ID
from app.decide.types import Answer, Choice, Noul, Question, Score, choice_answer, noul_answer

TokenCounter = Callable[[str], int]

_SENTENCE_END = re.compile(r"(?<=[.!?।])\s+")
_MIN_WEIGHT = 1e-6  # every chunk keeps some say when no chunk looks fraud-related


def split_into_chunks(
    text: str, max_tokens: int, overlap_tokens: int, count: TokenCounter
) -> list[str]:
    """Pack lines (or sentences, or words) greedily into chunks of at most `max_tokens`.

    Each chunk after the first starts with the trailing segments of the previous chunk, up to
    `overlap_tokens`, so an indicator split across a boundary is still seen whole once.
    Text that already fits is returned as a single chunk.
    """
    if count(text) <= max_tokens:
        return [text]
    segments = [seg for seg in _segments(text, max_tokens, count) if seg.strip()]
    chunks: list[list[str]] = [[]]
    size = 0
    for segment in segments:
        seg_size = count(segment)
        if chunks[-1] and size + seg_size > max_tokens:
            carried = _tail(chunks[-1], overlap_tokens, max_tokens - seg_size, count)
            chunks.append(carried)
            size = sum(count(part) for part in carried)
        chunks[-1].append(segment)
        size += seg_size
    return [" ".join(chunk) for chunk in chunks if chunk]


def merge_answers(
    per_chunk: Sequence[dict[str, Answer]], questions: Sequence[Question]
) -> dict[str, Answer]:
    """Combine one answer map per chunk into a single answer map (see module docstring)."""
    if len(per_chunk) == 1:
        return dict(per_chunk[0])
    weights = [
        max(_MIN_WEIGHT, answers[FRAUD_RELATED_ID].probability)
        if FRAUD_RELATED_ID in answers
        else 1.0
        for answers in per_chunk
    ]
    merged: dict[str, Answer] = {}
    for question in questions:
        answers = [chunk[question.id] for chunk in per_chunk]
        if isinstance(question, Noul):
            merged[question.id] = noul_answer(
                question.id,
                max(a.probability for a in answers),
                self_reported=answers[0].self_reported,
            )
        elif isinstance(question, Choice):
            total = sum(weights)
            pairs = list(zip(weights, answers, strict=True))
            averaged = {
                option: sum(w * a.probabilities[option] for w, a in pairs) / total
                for option in question.options
            }
            merged[question.id] = choice_answer(
                question.id, averaged, self_reported=answers[0].self_reported
            )
        elif isinstance(question, Score):
            merged[question.id] = max(answers, key=lambda a: float(a.value))
    return merged


def _segments(text: str, max_tokens: int, count: TokenCounter) -> list[str]:
    """Lines, then sentences for long lines, then word windows for long sentences."""
    pieces: list[str] = []
    for line in text.splitlines():
        if count(line) <= max_tokens:
            pieces.append(line)
            continue
        for sentence in _SENTENCE_END.split(line):
            if count(sentence) <= max_tokens:
                pieces.append(sentence)
            else:
                pieces.extend(_word_windows(sentence, max_tokens, count))
    return pieces


def _word_windows(sentence: str, max_tokens: int, count: TokenCounter) -> list[str]:
    windows: list[str] = []
    current: list[str] = []
    for word in sentence.split():
        if current and count(" ".join([*current, word])) > max_tokens:
            windows.append(" ".join(current))
            current = []
        current.append(word)
    if current:
        windows.append(" ".join(current))
    return windows


def _tail(segments: list[str], overlap: int, room: int, count: TokenCounter) -> list[str]:
    """Trailing segments whose total size stays within both `overlap` and `room`."""
    budget = min(overlap, room)
    carried: list[str] = []
    for segment in reversed(segments):
        size = count(segment)
        if size > budget:
            break
        carried.insert(0, segment)
        budget -= size
    return carried
