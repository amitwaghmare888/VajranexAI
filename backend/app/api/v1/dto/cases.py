"""Response bodies for `/api/v1/cases`."""

from datetime import datetime

from pydantic import BaseModel


class CaseOut(BaseModel):
    id: str
    title: str
    status: str
    created_at: datetime
