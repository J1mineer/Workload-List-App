from __future__ import annotations
from dataclasses import dataclass

@dataclass
class Entry:
    location: str
    cae_no: str | None = None
    oem: str | None = None
    program: str | None = None
    task_description: str | None = None
    project_owner: str | None = None
    status: str | None = None
    received_date: str | None = None

    # NEW planned & actual
    planned_start_date: str | None = None
    planned_due_date: str | None = None
    actual_start_date: str | None = None
    actual_due_date: str | None = None

    date_closed: str | None = None
    lead_group: str | None = None
    engineers: str | None = None
    remarks: str | None = None