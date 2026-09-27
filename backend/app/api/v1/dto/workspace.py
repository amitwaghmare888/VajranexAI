"""Response bodies for `/api/v1/workspace`."""

from pydantic import BaseModel

from app.api.v1.dto.common import UtcDatetime


class AuditEntryOut(BaseModel):
    """One audit-log row. `detail_json` is left out: it is for forensic export, not the UI."""

    id: str
    action: str
    target_type: str
    target_id: str | None
    actor_user_id: str | None
    ip: str | None
    created_at: UtcDatetime
