"""Local TF-IDF text similarity between cases (stdlib only, deterministic, no model or API).

Tokens are lowercase words of three or more letters (Latin or Devanagari); digits never count,
so identifiers and amounts do not make two texts look alike. Weights are smoothed TF-IDF
(`tf * (ln((1 + n) / (1 + df)) + 1)`), vectors are L2-normalised and similarity is the cosine.
"""

import math
import re
from collections import Counter

_TOKEN_RE = re.compile(r"[a-zऀ-ॿ]{3,}")
STOPWORDS = frozenset(
    [
        "the",
        "and",
        "for",
        "you",
        "your",
        "are",
        "with",
        "this",
        "that",
        "from",
        "have",
        "has",
        "was",
        "will",
        "our",
        "not",
        "can",
        "all",
        "any",
        "get",
        "now",
        "today",
        "only",
        "per",
        "who",
        "what",
        "when",
        "how",
        "please",
        "dear",
        "sir",
        "madam",
        "hai",
        "aap",
        "aur",
        "kar",
    ]
)


def tokens(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


def tfidf_vectors(texts: dict[str, str]) -> dict[str, dict[str, float]]:
    """One L2-normalised TF-IDF vector per key (empty for a text without tokens)."""
    counts = {key: Counter(tokens(text)) for key, text in texts.items()}
    df: Counter[str] = Counter(term for c in counts.values() for term in c)
    n = len(texts)
    vectors = {}
    for key, c in counts.items():
        weights = {t: tf * (math.log((1 + n) / (1 + df[t])) + 1) for t, tf in c.items()}
        norm = math.sqrt(sum(w * w for w in weights.values())) or 1.0
        vectors[key] = {t: w / norm for t, w in weights.items()}
    return vectors


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(w * b.get(t, 0.0) for t, w in a.items())
