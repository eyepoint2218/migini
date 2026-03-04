from __future__ import annotations

from pydantic import BaseModel


class QueueRecord(BaseModel):
    id: int | None = None
    run_id: int
    row_idx: int
    field_name: str
    reason: str
    raw_value: str
    cleaned_value: str
    candidates: str
    fail_reason: str | None = None
    recommended_value: str | None = None
    status: str = "OPEN"
    chosen_value: str | None = None
