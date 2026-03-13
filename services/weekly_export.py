
from __future__ import annotations
from datetime import datetime, timedelta, date
from pathlib import Path
from typing import Tuple
from infra.repository import Repository
from infra.export import export_week

def sunday_saturday_range(today: date) -> Tuple[date, date]:
    dow = (today.weekday() + 1) % 7  # Monday=0..Sunday=6
    end = today - timedelta(days=dow + 1)  # last Saturday
    start = end - timedelta(days=6)        # previous Sunday
    return start, end

def opportunistic_weekly_export(shared_root: Path, repo: Repository) -> None:
    start, end = sunday_saturday_range(datetime.utcnow().date())
    weekly_dir = shared_root / 'Weekly_Summaries'
    weekly_dir.mkdir(parents=True, exist_ok=True)
    out = weekly_dir / f"Workloads_{start.isoformat()}_to_{end.isoformat()}.xlsx"
    if out.exists():
        return
    rows = repo.get_entries(where='received_date >= ? AND received_date <= ?', params=(start.isoformat(), end.isoformat()))
    export_week(rows, out)
