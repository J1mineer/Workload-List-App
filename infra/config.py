
from __future__ import annotations
import json, os
from pathlib import Path
from typing import Dict

APP_FOLDER = Path(os.getenv('APPDATA') or Path.home() / '.workload_list_app') / 'WorkloadListApp'
APP_FOLDER.mkdir(parents=True, exist_ok=True)
CONFIG_FILE = APP_FOLDER / 'config.json'

DEFAULTS = {
    "shared_root": "",
    "weekly_day": "Sunday",
    "export": {
        "all_filename": "All_Workloads.xlsx",
        "weekly_subfolder": "Weekly_Summaries"
    }
}

def load_config() -> Dict:
    if CONFIG_FILE.exists():
        with CONFIG_FILE.open('r', encoding='utf-8') as f:
            data = json.load(f)
        return {**DEFAULTS, **data, "export": {**DEFAULTS["export"], **data.get("export", {})}}
    return DEFAULTS.copy()

def save_config(cfg: Dict) -> None:
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with CONFIG_FILE.open('w', encoding='utf-8') as f:
        json.dump(cfg, f, indent=2)

def load_or_prompt_for_shared_root() -> Dict:
    cfg = load_config()
    if cfg.get('shared_root'):
        return cfg
    from PySide6.QtWidgets import QApplication, QFileDialog
    app = QApplication.instance() or QApplication([])
    folder = QFileDialog.getExistingDirectory(None, 'Select Shared Folder for Master Database')
    if not folder:
        raise SystemExit('No shared folder selected; exiting.')
    cfg['shared_root'] = folder
    save_config(cfg)
    return cfg
