"""Types shared by response bodies."""

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator

from app.core.clock import as_utc

# SQLite returns naive datetimes (written as UTC). Every timestamp leaves the API with an explicit
# UTC offset, so browsers never read one as local time.
UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]
