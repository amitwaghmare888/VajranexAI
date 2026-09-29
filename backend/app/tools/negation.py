"""Negation window shared by the scam patterns and the rules decision backend.

A request cue ("fee", "pay", "share the OTP") is negated when, in the same clause:
- a negator is inside the match ("OTP mat batao"), or
- a negator is among the `WORDS_BEFORE` words before it ("there is no fee", "we never ask
  you to pay", "do not share"), or
- a trailing negator is among the `WORDS_AFTER` words after it: Hinglish and Hindi put it
  after the noun ("koi fee nahi", "paise nahi lagenge", "कोई शुल्क नहीं"), English uses
  phrases ("fee is waived", "free of cost").

A clause ends at . ! ? ; , newline, the danda or a joining word ("and", "just", "bas"), so
"No fee. Pay Rs 499 now" and "don't worry, just pay" still fire on "Pay". A conditional before
the negation ("if you do not pay", "agar fee nahi bhari") is a threat, not a denial, so it
cancels the negation.
"""

import re

WORDS_BEFORE = 6
WORDS_AFTER = 4

# Devanagari combining marks are not word characters, so Hindi words use whitespace boundaries.
_HINDI_NEGATOR = r"(?<!\S)(?:मत|न|नहीं)(?!\S)"
# "no." is an abbreviation ("account no. 1234"), not a negation.
_NEGATOR_BEFORE = re.compile(
    r"\b(?:not|never|don'?t|dont|no(?!\.)|without|mat|nahi|nahin|na)\b|" + _HINDI_NEGATOR,
    re.IGNORECASE,
)
_NEGATOR_AFTER = re.compile(
    r"\b(?:nahi|nahin|mat|na|waived|nil|free of (?:cost|charge)|"
    r"not (?:required|needed|charged|applicable|payable))\b|" + _HINDI_NEGATOR,
    re.IGNORECASE,
)
_CONDITIONAL = re.compile(r"\b(?:if|unless|agar|warna|otherwise)\b|(?<!\S)(?:अगर|यदि)(?!\S)", re.I)
_CLAUSE_BREAK = re.compile(
    r"[.!?;,\n।]|\b(?:and|but|just|only|then|aur|lekin|bas|sirf|phir)\b", re.IGNORECASE
)


def is_negated(text: str, start: int, end: int) -> bool:
    """True when the match `text[start:end]` is denied in its clause (see the module rules)."""
    before = _CLAUSE_BREAK.split(text[:start])[-1]
    after = _CLAUSE_BREAK.split(text[end:])[0]
    if _CONDITIONAL.search(before):
        return False
    window_before = " ".join(before.split()[-WORDS_BEFORE:])
    window_after = " ".join(after.split()[:WORDS_AFTER])
    return bool(
        _NEGATOR_BEFORE.search(text[start:end])
        or _NEGATOR_BEFORE.search(window_before)
        or _NEGATOR_AFTER.search(window_after)
    )
