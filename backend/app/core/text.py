"""Small helpers for user-facing text."""


def plural(count: int, one: str, many: str | None = None) -> str:
    """ "1 case", "3 cases": a count with its noun (`many` defaults to `one` plus "s")."""
    return f"{count} {one if count == 1 else (many or one + 's')}"
