"""Baselines (docs/EVALUATION.md, section 5).

- Keyword filter: a fixed list of 25 common English spam and scam words, written from general
  spam-filter vocabulary (not tuned on any split). English only by design: it is the "simple"
  baseline, and its blindness to Hindi is part of what it shows.
- Naive Bayes: scikit-learn CountVectorizer + MultinomialNB with default settings, trained on the
  UCI dev part. scikit-learn is imported lazily (eval dependency group).
- Next stage: lifecycle successor and prior only.
"""

import re
from collections.abc import Sequence
from typing import Any

from app.core.schemas import StageId
from app.stages.classifier import StageConfig, predict_next
from app.stages.taxonomy import ORDER, STAGES

KEYWORDS: tuple[str, ...] = (
    "free",
    "win",
    "winner",
    "won",
    "prize",
    "cash",
    "claim",
    "urgent",
    "congratulations",
    "offer",
    "click",
    "txt",
    "reply",
    "guaranteed",
    "reward",
    "bonus",
    "lottery",
    "limited",
    "expires",
    "selected",
    "award",
    "gift",
    "credit",
    "loan",
    "call now",
)
_KEYWORD_RE = re.compile(r"\b(?:" + "|".join(re.escape(k) for k in KEYWORDS) + r")\b", re.I)


def keyword_flags(texts: Sequence[str]) -> list[bool]:
    """True for each text containing any keyword (whole words, any case)."""
    return [bool(_KEYWORD_RE.search(text)) for text in texts]


class NaiveBayes:
    """Bag-of-words multinomial Naive Bayes (scikit-learn defaults)."""

    def __init__(self) -> None:
        from sklearn.feature_extraction.text import CountVectorizer
        from sklearn.naive_bayes import MultinomialNB
        from sklearn.pipeline import make_pipeline

        self._model: Any = make_pipeline(CountVectorizer(), MultinomialNB())

    def fit(self, texts: Sequence[str], labels: Sequence[bool]) -> "NaiveBayes":
        self._model.fit(list(texts), [int(label) for label in labels])
        return self

    def predict(self, texts: Sequence[str]) -> list[bool]:
        return [bool(p) for p in self._model.predict(list(texts))]


def sklearn_available() -> bool:
    try:
        import sklearn  # noqa: F401
    except ImportError:
        return False
    return True


def lifecycle_successor(current: StageId | None, reached: Sequence[str]) -> list[StageId]:
    """The two next unreached stages in S1..S8 order after `current` (from S1 when None)."""
    start = ORDER[current] + 1 if current else 0
    after = [s.id for s in STAGES[start:] if s.id not in reached]
    return after[:2]


def prior_only(
    current: StageId | None, reached: Sequence[str], config: StageConfig | None = None
) -> list[StageId]:
    """Top-2 of the transition prior row of `current`, with no evidence boosts."""
    return [p.stage for p in predict_next(current, {}, set(), config, reached=reached)]
