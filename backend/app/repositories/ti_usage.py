"""Threat-intelligence usage counters (table `ti_usage`)."""

from collections.abc import Sequence
from typing import Literal

from sqlmodel import Session, col, func, select

from app.repositories.models import TiUsage, utcnow

Counter = Literal["calls", "cache_hits", "failures"]


class TiUsageRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, source: str, period: str, counter: Counter) -> None:
        """Increment one counter of `source` for `period` (flushed, not committed)."""
        row = self._session.exec(
            select(TiUsage).where(TiUsage.source == source, TiUsage.period == period)
        ).first()
        if row is None:
            row = TiUsage(source=source, period=period)
        setattr(row, counter, getattr(row, counter) + 1)
        row.updated_at = utcnow()
        self._session.add(row)
        self._session.flush()

    def calls(self, sources: Sequence[str], period: str) -> int:
        """Live calls of `sources` in `period` (a shared budget sums its sources)."""
        total = self._session.exec(
            select(func.coalesce(func.sum(TiUsage.calls), 0)).where(
                col(TiUsage.source).in_(sources), TiUsage.period == period
            )
        ).one()
        return int(total)

    def row(self, source: str, period: str) -> TiUsage | None:
        return self._session.exec(
            select(TiUsage).where(TiUsage.source == source, TiUsage.period == period)
        ).first()
