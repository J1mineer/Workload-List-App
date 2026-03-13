from __future__ import annotations
from pathlib import Path
from typing import List, Dict
import pandas as pd

def export_all(entries: List[Dict], dest_xlsx: Path) -> None:
    df = pd.DataFrame(entries)
    if not df.empty:
        cols = [
            'code',
            'cae_no',
            'location',
            'oem',
            'program',
            'task_description',
            'project_owner',
            'status',
            'received_date',
            'planned_start_date',
            'planned_due_date',
            'actual_start_date',
            'actual_due_date',
            'date_closed',
            'lead_group',
            'engineers',
            'remarks',
            'created_at',
            'updated_at',
        ]
        df = df.reindex(columns=[c for c in cols if c in df.columns])

        # Optional: friendly column headers
        display_names = {
            'code': 'Code',
            'cae_no': 'CAE #',
            'location': 'Location',
            'oem': 'OEM',
            'program': 'Program',
            'task_description': 'Task Description',
            'project_owner': 'Project Owner',
            'status': 'Status',
            'received_date': 'Received',
            'planned_start_date': 'Start (Planned)',
            'planned_due_date':   'Due (Planned)',
            'actual_start_date':  'Start (Actual)',
            'actual_due_date':    'Due (Actual)',
            'date_closed': 'Date Closed',
            'lead_group': 'Lead Group',
            'engineers': 'Engineers',
            'remarks': 'Remarks',
            'created_at': 'Created At',
            'updated_at': 'Updated At',
        }
        df = df.rename(columns=display_names)

    dest_xlsx.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(dest_xlsx, engine='openpyxl') as xw:
        df.to_excel(xw, sheet_name='Workloads', index=False)

def export_week(entries: List[Dict], dest_xlsx: Path) -> None:
    export_all(entries, dest_xlsx)