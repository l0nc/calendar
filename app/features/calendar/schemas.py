from dataclasses import dataclass
from datetime import date, datetime


@dataclass
class EventInput:
    local_date: date
    title: str
    description: str = ""
    all_day: bool = False
    start_local: datetime | None = None
    end_local: datetime | None = None
