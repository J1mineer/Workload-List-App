from __future__ import annotations

def validate_required(value: str | None, field_name: str) -> None:
    if not value or not str(value).strip():
        raise ValueError(f"{field_name} is required")

def validate_date_order(start_iso: str | None, due_iso: str | None, label_start='Start Date', label_due='Due Date') -> None:
    # Strings in YYYY-MM-DD compare lexicographically correctly.
    if start_iso and due_iso and start_iso > due_iso:
        raise ValueError(f"{label_start} must be on/before {label_due}")

def validate_status(value: str) -> None:
    allowed = {"Done", "Ongoing", "Stopped"}
    if value not in allowed:
        raise ValueError("Status must be one of: Done, Ongoing, Stopped")