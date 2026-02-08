from __future__ import annotations
from datetime import datetime

def fmt_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M")
