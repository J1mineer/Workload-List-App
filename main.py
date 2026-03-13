from __future__ import annotations  # postpone evaluation of annotations
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

# Import infra that must not create widgets at import time
from infra import config as cfg
from infra.logging_setup import init_logging
from infra.db import Database
from infra.repository import Repository
from infra.migrations import ensure_schema
from services.weekly_export import opportunistic_weekly_export


def main() -> int:
    """Application entry point."""
    # 1) Create the QApplication FIRST (Qt requires this before any QWidget)
    log = init_logging()
    app = QApplication(sys.argv)

    # 2) Load config and connect to the database
    app_cfg = cfg.load_or_prompt_for_shared_root()
    shared_root = Path(app_cfg["shared_root"])
    db_path = shared_root / "workloads.db"

    db = Database(db_path)
    ensure_schema(db)
    repo = Repository(db)

    # 3) Non-blocking weekly export (errors are logged but never stop the UI)
    try:
        opportunistic_weekly_export(shared_root, repo)
    except Exception as ex:
        log.exception("Weekly export check failed: %s", ex)

    # 4) Import the MainWindow ONLY AFTER QApplication exists
    try:
        from app.main_window import MainWindow
    except ImportError:
        print("MainWindow unavailable (import error). Application logic initialized without GUI.")
        return 0

    # 5) Create and show the main window
    win = MainWindow(repo, shared_root)
    win.show()

    # 6) Enter the Qt event loop
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())