# app/main_window.py
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from datetime import date, timedelta

from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor, QBrush
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTableWidget, QTableWidgetItem, QMessageBox, QDialog,
    QComboBox, QStyledItemDelegate, QDateEdit, QCompleter,
    QLineEdit, QLabel
)

from infra.repository import Repository
from infra import config as cfg
from infra.export import export_all
from .new_entry_dialog import NewEntryDialog
from .manage_values_dialog import ManageValuesDialog


# ----------------- Fluent button (lazy import) -----------------
def get_button_class():
    """
    Lazily import Fluent button AFTER QApplication exists.
    qfluentwidgets creates QWidget at import time, so it must NEVER
    be imported at module scope. Falls back to QPushButton.
    """
    try:
        from qfluentwidgets import PrimaryPushButton
        return PrimaryPushButton
    except Exception:
        return QPushButton


# ----------------- Helpers -----------------
STATUS_QCOLOR_MAP = {
    "done":    QColor("#107C10"),  # green
    "ongoing": QColor("#FFAA44"),  # readable yellow
    "ongiong": QColor("#FFAA44"),  # alias if it appears in data
    "stopped": QColor("#D13438"),  # red
}


def apply_status_color_to_item(item: QTableWidgetItem, text: str) -> None:
    """Set the foreground color of a QTableWidgetItem based on status text."""
    s = (text or "").strip().lower()
    color = STATUS_QCOLOR_MAP.get(s)
    if color:
        item.setForeground(QBrush(color))


def add_business_days(start: date, business_days: int) -> date:
    """Add N business days (Mon–Fri) to a date."""
    d = start
    added = 0
    while added < business_days:
        d += timedelta(days=1)
        if d.weekday() < 5:  # 0=Mon..4=Fri
            added += 1
    return d


# ----------------- Delegates -----------------
class DateDelegate(QStyledItemDelegate):
    """A QDateEdit cell bound to a specific date column; persists to DB and refreshes table."""
    def __init__(self, parent, repo: Repository, id_getter, column_key: str, refresh_cb):
        super().__init__(parent)
        self.repo = repo
        self.id_getter = id_getter      # callable(row:int) -> entry_id
        self.column_key = column_key    # DB column name to update
        self.refresh_cb = refresh_cb    # callable() to refresh the table

    def createEditor(self, parent, option, index):
        w = QDateEdit(parent)
        w.setDisplayFormat("yyyy-MM-dd")
        w.setCalendarPopup(True)
        return w

    def setEditorData(self, editor, index):
        iso = (index.data(Qt.ItemDataRole.DisplayRole) or "").strip()
        if iso:
            y, m, d = map(int, iso.split("-"))
            editor.setDate(QDate(y, m, d))
        else:
            editor.setDate(QDate.currentDate())

    def setModelData(self, editor, model, index):
        new_iso = editor.date().toString("yyyy-MM-dd")
        row = index.row()
        entry_id = self.id_getter(row)
        try:
            self.repo.update_entry(entry_id, {self.column_key: new_iso})

            # If you later allow editing Received in-table, auto-recompute Planned Due here.
            if self.column_key == "received_date":
                rec = date.fromisoformat(new_iso)
                pdue = add_business_days(rec, 15)
                self.repo.update_entry(entry_id, {"planned_due_date": pdue.isoformat()})

            self.refresh_cb()
        except Exception as ex:
            QMessageBox.critical(None, "Save Failed", str(ex))


class StatusDelegate(QStyledItemDelegate):
    """A combobox (Done/Ongoing/Stopped) that persists to DB and sets Date Closed when Done."""
    def __init__(self, parent, repo: Repository, id_getter, refresh_cb):
        super().__init__(parent)
        self.repo = repo
        self.id_getter = id_getter
        self.refresh_cb = refresh_cb
        self.allowed = ["Done", "Ongoing", "Stopped"]

    def createEditor(self, parent, option, index):
        cmb = QComboBox(parent)
        cmb.addItems(self.allowed)
        cmb.setEditable(False)
        # Color the dropdown items to match the grid (UX polish)
        model = cmb.model()
        for i, label in enumerate(self.allowed):
            c = STATUS_QCOLOR_MAP.get(label.lower())
            if c:
                model.setData(model.index(i, 0), c, Qt.ItemDataRole.ForegroundRole)
        return cmb

    def setEditorData(self, editor, index):
        value = index.data(Qt.ItemDataRole.DisplayRole) or ""
        try:
            pos = self.allowed.index(value)
        except ValueError:
            pos = 0
        editor.setCurrentIndex(pos)

    def setModelData(self, editor, model, index):
        new_status = editor.currentText()
        row = index.row()
        entry_id = self.id_getter(row)
        try:
            updates = {"status": new_status}
            if new_status == "Done":
                updates["date_closed"] = date.today().isoformat()
            self.repo.update_entry(entry_id, updates)
            self.refresh_cb()
        except Exception as ex:
            QMessageBox.critical(None, "Save Failed", str(ex))


class LookupComboDelegate(QStyledItemDelegate):
    """
    Editable drop-down backed by a lookup table.
    On save:
      - Insert new value into lookup if needed
      - Update the entry column
      - Refresh table
    """
    def __init__(self, parent, repo: Repository, id_getter, kind: str, column_key: str, refresh_cb):
        super().__init__(parent)
        self.repo = repo
        self.id_getter = id_getter
        self.kind = kind              # e.g., "location", "oem", ...
        self.column_key = column_key  # column name in entries
        self.refresh_cb = refresh_cb

    def createEditor(self, parent, option, index):
        cmb = QComboBox(parent)
        cmb.setEditable(True)
        items = self.repo.get_lookup_values(self.kind)
        cmb.addItems(items)
        comp = QCompleter(items)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        cmb.setCompleter(comp)
        cmb.setInsertPolicy(QComboBox.NoInsert)
        return cmb

    def setEditorData(self, editor, index):
        current = index.data(Qt.ItemDataRole.DisplayRole) or ""
        ix = editor.findText(current, Qt.MatchFlag.MatchFixedString)
        if ix >= 0:
            editor.setCurrentIndex(ix)
        else:
            editor.setEditText(current)

    def setModelData(self, editor, model, index):
        new_val = (editor.currentText() or "").strip()
        row = index.row()
        entry_id = self.id_getter(row)
        try:
            if new_val:
                self.repo.add_lookup_value(self.kind, new_val)  # ensure lookup
            self.repo.update_entry(int(entry_id), {self.column_key: new_val or None})
            self.refresh_cb()
        except Exception as ex:
            QMessageBox.critical(None, "Save Failed", str(ex))


# ----------------- Main Window -----------------
class MainWindow(QMainWindow):
    def __init__(self, repo: Repository, shared_root: Path) -> None:
        super().__init__()
        self.repo = repo
        self.shared_root = shared_root
        self.setWindowTitle("Workload List App")
        self.resize(1200, 720)

        Button = get_button_class()  # Fluent button (or QPushButton fallback)

        # ---- Central layout ----
        central = QWidget()
        v = QVBoxLayout(central)

        # ---- Filter bar ----
        flt = QHBoxLayout()
        # Quick text search
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Search: code/program/task/owner/oem/location/engineers…")
        flt.addWidget(QLabel("Search:"))
        flt.addWidget(self.txt_search)

        # Location filter
        self.cmb_f_loc = QComboBox(); self.cmb_f_loc.setEditable(False)
        self.cmb_f_loc.addItem("All")
        flt.addWidget(QLabel("Location:")); flt.addWidget(self.cmb_f_loc)

        # OEM filter
        self.cmb_f_oem = QComboBox(); self.cmb_f_oem.addItem("All")
        flt.addWidget(QLabel("OEM:")); flt.addWidget(self.cmb_f_oem)

        # Program filter
        self.cmb_f_prog = QComboBox(); self.cmb_f_prog.addItem("All")
        flt.addWidget(QLabel("Program:")); flt.addWidget(self.cmb_f_prog)

        # Engineers filter
        self.cmb_f_eng = QComboBox(); self.cmb_f_eng.addItem("All")
        flt.addWidget(QLabel("Engineers:")); flt.addWidget(self.cmb_f_eng)

        # Received date range (default both to today)
        self.dt_from = QDateEdit(); self.dt_from.setDisplayFormat("yyyy-MM-dd"); self.dt_from.setCalendarPopup(True)
        self.dt_to   = QDateEdit(); self.dt_to.setDisplayFormat("yyyy-MM-dd");   self.dt_to.setCalendarPopup(True)
        today_q = QDate.currentDate()
        self.dt_from.setDate(today_q)
        self.dt_to.setDate(today_q)
        self.dt_from.setSpecialValueText(" — ")
        self.dt_to.setSpecialValueText(" — ")

        # Show the date controls on the filter bar
        flt.addWidget(QLabel("Received:"))
        flt.addWidget(self.dt_from)
        flt.addWidget(QLabel("to"))
        flt.addWidget(self.dt_to)

        # Buttons on the filter bar
        self.btn_today = Button("Today")
        self.btn_reset = Button("Reset")

        self.btn_today.clicked.connect(lambda: (
            self.dt_from.setDate(QDate.currentDate()),
            self.dt_to.setDate(QDate.currentDate()),
            self.apply_filters()
        ))

        def _reset_filters():
            self.txt_search.clear()
            for cmb in (self.cmb_f_loc, self.cmb_f_oem, self.cmb_f_prog, self.cmb_f_eng, self.cmb_filter_status):
                ix = cmb.findText("All")
                self.cmb_filter_status  # reference ok; bound when user clicks
                cmb.setCurrentIndex(ix if ix >= 0 else 0)
            t = QDate.currentDate()
            self.dt_from.setDate(t); self.dt_to.setDate(t)
            self.apply_filters()

        self.btn_reset.clicked.connect(_reset_filters)

        flt.addWidget(self.btn_today)
        flt.addWidget(self.btn_reset)

        v.addLayout(flt)  # add filter bar first

        # ---- Action bar ----
        bar = QHBoxLayout()
        self.btn_new = Button("New Entry")
        self.btn_export = Button("Export Filtered to Excel")
        self.btn_delete = Button("Delete Selected")
        self.btn_manage = Button("Manage Lists…")
        self.btn_manage.clicked.connect(lambda: (ManageValuesDialog(self.repo, self).exec(), self.refresh()))
        self.btn_makefolders = Button("Create Folders (filtered)")
        self.btn_makefolders.clicked.connect(self.create_folders_for_filtered)

        self.cmb_filter_status = QComboBox()
        self.cmb_filter_status.addItems(["All", "Done", "Ongoing", "Stopped"])
        self.cmb_filter_status.setEditable(False)
        self.cmb_filter_status.currentTextChanged.connect(self.refresh)

        bar.addWidget(self.btn_new)
        bar.addWidget(self.btn_export)
        bar.addWidget(self.btn_delete)
        bar.addWidget(self.cmb_filter_status)
        bar.addWidget(self.btn_manage)
        bar.addWidget(self.btn_makefolders)
        bar.addStretch()
        v.addLayout(bar)

        # Trigger filtering on changes
        self.txt_search.textChanged.connect(self.apply_filters)
        self.cmb_f_loc.currentTextChanged.connect(self.apply_filters)
        self.cmb_f_oem.currentTextChanged.connect(self.apply_filters)
        self.cmb_f_prog.currentTextChanged.connect(self.apply_filters)
        self.cmb_f_eng.currentTextChanged.connect(self.apply_filters)
        self.dt_from.dateChanged.connect(self.apply_filters)
        self.dt_to.dateChanged.connect(self.apply_filters)

        # ---- Columns & headers ----
        self.cols = [
            "code",
            "cae_no",
            "location",
            "oem",
            "program",
            "task_description",
            "project_owner",
            "status",
            "received_date",
            "planned_start_date",
            "planned_due_date",
            "actual_start_date",
            "actual_due_date",
            "date_closed",
            "lead_group",
            "engineers",
            "remarks",
        ]
        headers = [
            "Code",
            "CAE #",
            "Location",
            "OEM",
            "Program",
            "Task Description",
            "Project Owner",
            "Status",
            "Received",
            "Start (Planned)",
            "Due (Planned)",
            "Start (Actual)",
            "Due (Actual)",
            "Date Closed",
            "Lead Group",
            "Engineers",
            "Remarks",
        ]

        # ---- Table ----
        self.tbl = QTableWidget(0, len(self.cols))
        self.tbl.setHorizontalHeaderLabels(headers)
        self.tbl.setAlternatingRowColors(True)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setSelectionBehavior(self.tbl.SelectionBehavior.SelectRows)
        self.tbl.setSelectionMode(self.tbl.SelectionMode.ExtendedSelection)
        self.tbl.setEditTriggers(
            self.tbl.EditTrigger.DoubleClicked | self.tbl.EditTrigger.SelectedClicked
        )
        v.addWidget(self.tbl)

        # Persist simple text edits
        self.tbl.itemChanged.connect(self._on_item_changed)

        self.setCentralWidget(central)

        # --- Permanent labels in the status bar ---
        self.db_label = QLabel()
        self.folder_label = QLabel()  # shows the folder being created
        self.db_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.folder_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.statusBar().addPermanentWidget(self.db_label, 1)
        self.statusBar().addPermanentWidget(self.folder_label, 3)

        # ---- Helper to read row id from column 0 ----
        def _id_from_row(row: int):
            item0 = self.tbl.item(row, 0)
            if not item0:
                return None
            return item0.data(Qt.ItemDataRole.UserRole)

        # ---- Install delegates ----
        # Status delegate
        try:
            status_col = self.cols.index("status")
        except ValueError:
            status_col = -1
        if status_col >= 0:
            self.tbl.setItemDelegateForColumn(
                status_col,
                StatusDelegate(self.tbl, self.repo, _id_from_row, self.refresh),
            )

        # Lookup combo delegates
        lu_columns = {
            "location": "location",
            "cae_no": "cae_no",
            "oem": "oem",
            "program": "program",
            "project_owner": "project_owner",
            "lead_group": "lead_group",
            "engineers": "engineers",
        }
        for col_key, kind in lu_columns.items():
            try:
                col = self.cols.index(col_key)
            except ValueError:
                continue
            self.tbl.setItemDelegateForColumn(
                col,
                LookupComboDelegate(self.tbl, self.repo, _id_from_row, kind, col_key, self.refresh),
            )

        # Date delegates (editable in grid)
        for key in {"planned_start_date", "planned_due_date", "actual_start_date", "actual_due_date"}:
            try:
                col = self.cols.index(key)
            except ValueError:
                continue
            self.tbl.setItemDelegateForColumn(
                col,
                DateDelegate(self.tbl, self.repo, _id_from_row, key, self.refresh),
            )

        # ---- Signals ----
        self.btn_new.clicked.connect(self.create_entry)
        self.btn_export.clicked.connect(self.export_all)
        self.btn_delete.clicked.connect(self.delete_selected)

        # Initial load
        self.refresh()

    # ---------- Actions ----------
    def refresh(self) -> None:
        # 1) Filter selection (status)
        status_sel = None
        if hasattr(self, "cmb_filter_status"):
            pick = self.cmb_filter_status.currentText()
            if pick and pick != "All":
                status_sel = pick

        # 2) Query
        if status_sel:
            rows = self.repo.get_entries(where="status = ?", params=(status_sel,))
        else:
            rows = self.repo.get_entries()

        # 3) Populate with guard
        self._populating = True
        try:
            self.tbl.setRowCount(len(rows))
            for r, it in enumerate(rows):
                for c, key in enumerate(self.cols):
                    val = it.get(key, "") or ""
                    item = QTableWidgetItem(str(val))

                    if c == 0 and "id" in it:
                        item.setData(Qt.ItemDataRole.UserRole, int(it["id"]))

                    # Editable flags + color
                    if key == "status":
                        item.setFlags(item.flags() | Qt.ItemIsEditable)
                        apply_status_color_to_item(item, val)

                    if key in {"planned_start_date", "planned_due_date", "actual_start_date", "actual_due_date"}:
                        item.setFlags(item.flags() | Qt.ItemIsEditable)

                    if key in {"location", "cae_no", "oem", "program", "project_owner", "lead_group", "engineers"}:
                        item.setFlags(item.flags() | Qt.ItemIsEditable)

                    if key in {"remarks", "task_description"}:
                        item.setFlags(item.flags() | Qt.ItemIsEditable)

                    self.tbl.setItem(r, c, item)
        finally:
            self._populating = False

        self._populate_filter_values_from_grid()
        self.apply_filters()

        # Status bar info: which DB + row count
        cfg_data = cfg.load_config()
        db_path = str(Path(cfg_data["shared_root"]) / "workloads.db")
        self.db_label.setText(f"DB: {db_path}   |   Rows: {self.tbl.rowCount()}")

    def _populate_filter_values_from_grid(self):
        """
        Collect distinct values from the current dataset (as shown in the grid),
        and refresh the filters (All + distinct list). Keeps current selections if possible.
        """
        col_loc  = self.cols.index("location")
        col_oem  = self.cols.index("oem")
        col_prog = self.cols.index("program")
        col_eng  = self.cols.index("engineers")

        def collect_unique(col_index: int) -> list[str]:
            s = set()
            for r in range(self.tbl.rowCount()):
                itm = self.tbl.item(r, col_index)
                if not itm:
                    continue
                raw = (itm.text() or "").strip()
                if raw:
                    s.add(raw)
            return sorted(s, key=lambda x: x.lower())

        # split comma/semicolon-separated engineers into individual names
        def collect_engineers(col_index: int) -> list[str]:
            s = set()
            for r in range(self.tbl.rowCount()):
                itm = self.tbl.item(r, col_index)
                if not itm:
                    continue
                raw = (itm.text() or "").strip()
                if not raw:
                    continue
                for token in raw.replace(";", ",").split(","):
                    token = token.strip()
                    if token:
                        s.add(token)
            return sorted(s, key=lambda x: x.lower())

        # Save current selections
        cur_loc  = self.cmb_f_loc.currentText()  if self.cmb_f_loc.count()  else "All"
        cur_oem  = self.cmb_f_oem.currentText()  if self.cmb_f_oem.count()  else "All"
        cur_prog = self.cmb_f_prog.currentText() if self.cmb_f_prog.count() else "All"
        cur_eng  = self.cmb_f_eng.currentText()  if self.cmb_f_eng.count()  else "All"

        # Refill
        locations = ["All"] + collect_unique(col_loc)
        oems      = ["All"] + collect_unique(col_oem)
        programs  = ["All"] + collect_unique(col_prog)
        engineers = ["All"] + collect_engineers(col_eng)

        def refill_combo(cmb: QComboBox, items: list[str], prev: str):
            cmb.blockSignals(True)
            cmb.clear()
            cmb.addItems(items)
            ix = cmb.findText(prev)
            cmb.setCurrentIndex(ix if ix >= 0 else 0)
            cmb.blockSignals(False)

        refill_combo(self.cmb_f_loc,  locations, cur_loc)
        refill_combo(self.cmb_f_oem,  oems,      cur_oem)
        refill_combo(self.cmb_f_prog, programs,  cur_prog)
        refill_combo(self.cmb_f_eng,  engineers, cur_eng)

    def create_entry(self) -> None:
        """New entry: no date inputs. We stamp dates automatically here."""
        dlg = NewEntryDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return
        try:
            data = dlg.to_payload(self.repo)

            # Auto dates at submission
            today = date.today()
            data["received_date"] = today.isoformat()
            data["planned_due_date"] = add_business_days(today, 15).isoformat()

            # Other date fields start empty (user can edit in table)
            data["planned_start_date"] = None
            data["actual_start_date"] = None
            data["actual_due_date"] = None
            data["date_closed"] = None

            self.repo.insert_entry(data)
            QMessageBox.information(self, "Saved", "Entry saved successfully.")
            self.refresh()

            # Scroll to the new (last) row so the user sees it immediately
            last_row = self.tbl.rowCount() - 1
            if last_row >= 0:
                self.tbl.scrollToItem(self.tbl.item(last_row, 0))
                self.tbl.setCurrentCell(last_row, 0)

        except Exception as ex:
            QMessageBox.critical(self, "Error", str(ex))

    def delete_selected(self) -> None:
        ids: list[int] = []
        selected_rows = sorted({i.row() for i in self.tbl.selectedIndexes()})
        if not selected_rows:
            QMessageBox.information(self, "Delete", "Please select one or more rows to delete.")
            return

        for row in selected_rows:
            item = self.tbl.item(row, 0)  # first column (Code)
            if item is None:
                continue
            pk = item.data(Qt.ItemDataRole.UserRole)
            if pk is not None:
                ids.append(int(pk))

        if not ids:
            QMessageBox.warning(self, "Delete", "Could not identify the selected entries.")
            return

        plural = "entries" if len(ids) > 1 else "entry"
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Permanently delete {len(ids)} {plural}? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        try:
            for entry_id in ids:
                self.repo.delete_by_id(entry_id)
            QMessageBox.information(self, "Delete", f"Deleted {len(ids)} {plural}.")
            self.refresh()
        except Exception as ex:
            QMessageBox.critical(self, "Delete Failed", str(ex))

    def export_all(self) -> None:
        """Export only the rows that are currently visible in the grid (respects filters & search)."""
        cfg_data = cfg.load_config()
        out = Path(cfg_data["shared_root"]) / cfg_data["export"]["all_filename"]

        # 1) Collect visible row IDs, preserving on-screen order
        visible_ids: list[int] = []
        for r in range(self.tbl.rowCount()):
            if self.tbl.isRowHidden(r):
                continue
            item0 = self.tbl.item(r, 0)
            if not item0:
                continue
            pk = item0.data(Qt.ItemDataRole.UserRole)
            if pk is not None:
                visible_ids.append(int(pk))

        # 2) Fetch from DB (if none visible, export empty)
        if visible_ids:
            placeholders = ",".join(["?"] * len(visible_ids))
            rows = self.repo.get_entries(where=f"id IN ({placeholders})", params=tuple(visible_ids), order_by=None)
            # Reorder rows to match the visual order in the grid
            pos = {vid: i for i, vid in enumerate(visible_ids)}
            rows.sort(key=lambda d: pos.get(d.get("id"), 0))
        else:
            rows = []

        # 3) Export
        try:
            export_all(rows, out)
            QMessageBox.information(self, "Export", f"Exported {len(rows)} filtered row(s) to\n{out}")
        except Exception as ex:
            QMessageBox.critical(self, "Export Failed", str(ex))

    # ---- Folder-creation helpers ----
    def _sanitize(self, name: str) -> str:
        """Windows-safe folder piece: remove invalid characters and trailing dot/space."""
        # Remove invalid:  < > : " / \ | ? *
        cleaned = re.sub(r'[<>:"/\\|?*]+', '_', str(name))
        return cleaned.strip(" .") or "_"

    def _pick_dest_root(self, code_str: str, region_roots: dict[str, str]) -> str:
        """Pick destination root based on beginning of the code (prefix before '-')."""
        if not code_str:
            raise ValueError("Empty code.")
        u = str(code_str).strip().upper()
        # Prefer explicit 2–3 letter prefixes like your legacy flow
        for key in ("FR", "IT", "GO", "PZ", "PR", "CH", "I", "TH", "BR"):
            if u.startswith(key):
                return region_roots.get(key) or ""
        # Single-letter 'S' fallback (Southfield)
        if u.startswith("S"):
            return region_roots.get("S") or ""
        raise ValueError(f"Unrecognized region prefix in code '{code_str}'.")

    def _copy_sp_file_into(self, sp_file: str, target_folder: str, sp_basename: str,
                           overwrite: bool, require: bool) -> None:
        """Copy an SP checklist file into the given folder if reachable."""
        if not sp_file:
            return
        os.makedirs(target_folder, exist_ok=True)
        target = os.path.join(target_folder, sp_basename)
        if os.path.exists(target) and not overwrite:
            return  # skip silently
        if not os.path.exists(sp_file):
            if require:
                raise FileNotFoundError(f"SharePoint file not reachable: {sp_file}")
            return
        shutil.copy2(sp_file, target)

    def create_folders_for_filtered(self) -> None:
        """
        Create workload folders ONLY for visible (filtered) rows in the grid.
        Folder name: CODE_OEM_PROGRAM_TASK (sanitized).
        Destination: picked by code prefix (GO/PZ/FR/...).
        Copies the template folder, then optionally adds SP checklist to '05 - QUALITY'.
        Also shows the path at the bottom of GUI while creating.
        """
        # --- 1) Resolve config and defaults (works without config, uses your legacy defaults) ---
        cfg_data = cfg.load_config()
        folders_cfg = cfg_data.get("folders", {})

        source_template = folders_cfg.get(
            "source_template",
            r"\\PHPET-UNITYDM01\nasvol1\feaw\ecs\Workloads\00_SEAT\Z_Common_Folders\CODE-XXX_YYY"
        )
        region_roots = folders_cfg.get("region_roots", {
            "FR": r"\\PHPET-UNITYDM01\nasvol1\feaw\ecs\Workloads\00_SEAT\France\2026",
            "S":  r"\\PHPET-UNITYDM01\nasvol1\feaw\ecs\Workloads\00_SEAT\Southfield\2026",
            "IT": r"\\PHPET-UNITYDM01\nasvol1\feaw\ecs\Workloads\00_SEAT\Italy\2026",
            "GO": r"\\PHPET-UNITYDM01\nasvol1\feaw\ecs\Workloads\00_SEAT\Oberding\2026",
            "PZ": r"\\PHPET-UNITYDM01\nasvol1\feaw\ecs\Workloads\00_SEAT\Plzen\2026",
            "PR": r"\\PHPET-UNITYDM01\nasvol1\feaw\ecs\Workloads\00_SEAT\Presov\2026",
            "CH": r"\\PHPET-UNITYDM01\nasvol1\feaw\ecs\Workloads\00_SEAT\China\2026",
            "I":  r"\\PHPET-UNITYDM01\nasvol1\feaw\ecs\Workloads\00_SEAT\India\2026",
            "TH": r"\\PHPET-UNITYDM01\nasvol1\feaw\ecs\Workloads\00_SEAT\Thailand\2026",
            "BR": r"\\PHPET-UNITYDM01\nasvol1\feaw\ecs\Workloads\00_SEAT\Brazil\2026",
        })
        sp_file = folders_cfg.get(
            "sharepoint_file",
            r"\\teams.lear.com@SSL\DavWWWRoot\sites\petc_aqms\FEA\Shared Documents\Loadcase Model Checklist.xlsm"
        )
        sp_basename = os.path.basename(sp_file) if sp_file else ""
        overwrite_sp = bool(folders_cfg.get("overwrite_sp_file", False))
        require_sp   = bool(folders_cfg.get("require_sp_file", False))

        if not os.path.exists(source_template):
            QMessageBox.critical(self, "Create Folders", f"Template folder not found:\n{source_template}")
            return

        # --- 2) Collect visible rows (preserving on-screen order) ---
        try:
            col_code = self.cols.index("code")
            col_oem  = self.cols.index("oem")
            col_prog = self.cols.index("program")
            col_task = self.cols.index("task_description")
        except ValueError as e:
            QMessageBox.critical(self, "Create Folders", f"Missing columns in grid: {e}")
            return

        visible = []
        for r in range(self.tbl.rowCount()):
            if self.tbl.isRowHidden(r):
                continue

            def text(cidx: int) -> str:
                it = self.tbl.item(r, cidx)
                return (it.text() if it else "").strip()

            code = text(col_code)
            oem  = text(col_oem)
            prog = text(col_prog)
            task = text(col_task)
            visible.append((code, oem, prog, task))

        if not visible:
            QMessageBox.information(self, "Create Folders", "No visible rows. Adjust filters and try again.")
            return

        # --- 3) Confirm and run ---
        reply = QMessageBox.question(
            self, "Create Folders",
            f"Create folders for {len(visible)} visible item(s)?\n\nTemplate:\n{source_template}",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        created = 0
        skipped = 0
        failed  = 0
        errors  = []

        for (code, oem, prog, task) in visible:
            try:
                # Build folder name: CODE_OEM_PROGRAM_TASK (sanitized)
                parts = [
                    self._sanitize(code) or "_",
                    self._sanitize(oem)  or "_",
                    self._sanitize(prog) or "_",
                    self._sanitize(task) or "_",
                ]
                folder_name = "_".join(parts)

                # Pick destination root by code prefix (FR, GO, PZ, ...)
                root = self._pick_dest_root(code, region_roots)
                if not root:
                    raise ValueError(f"No destination root configured for code '{code}'.")

                dest_folder = os.path.join(root, folder_name)

                # --- SHOW IN BOTTOM STATUS BAR (same area as DB path) ---
                self.folder_label.setText(f"Folder: {dest_folder}")

                if os.path.exists(dest_folder):
                    skipped += 1
                    continue

                os.makedirs(root, exist_ok=True)
                shutil.copytree(source_template, dest_folder)  # copy the entire template

                # Optional: copy SP checklist into '05 - QUALITY'
                if sp_file and sp_basename:
                    quality_sub = os.path.join(dest_folder, "05 - QUALITY")
                    self._copy_sp_file_into(sp_file, quality_sub, sp_basename, overwrite_sp, require_sp)

                created += 1

            except Exception as ex:
                failed += 1
                errors.append(f"{code}: {ex}")

        # --- 4) Summary & final status text ---
        msg = f"Created: {created}   |   Already existed: {skipped}   |   Failed: {failed}"
        if errors:
            msg += "\n\nErrors:\n" + "\n".join(errors[:10])
            if len(errors) > 10:
                msg += f"\n...and {len(errors) - 10} more."
        QMessageBox.information(self, "Create Folders", msg)

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        """
        Persist inline edits for simple text columns (remarks, task_description).
        Uses column 0's UserRole to identify the row's primary key.
        """
        if getattr(self, "_populating", False):
            return

        row, col = item.row(), item.column()
        col_key = self.cols[col]

        # Only handle free-text fields here. (Lookups & dates are saved by their delegates.)
        simple_text_cols = {"remarks", "task_description"}
        if col_key not in simple_text_cols:
            return

        id_item = self.tbl.item(row, 0)
        entry_id = id_item.data(Qt.ItemDataRole.UserRole) if id_item else None
        if entry_id is None:
            return

        new_val = item.text().strip() or None
        try:
            self.repo.update_entry(int(entry_id), {col_key: new_val})
        except Exception as ex:
            QMessageBox.critical(self, "Save Failed", str(ex))

    def apply_filters(self) -> None:
        """
        Client-side filtering by hiding rows based on:
        - quick text search
        - Location/OEM/Program/Engineers filters
        - Received date range
        """
        # Read filter values
        q = (self.txt_search.text() or "").strip().lower()
        loc_f  = self.cmb_f_loc.currentText()  if self.cmb_f_loc.count() else "All"
        oem_f  = self.cmb_f_oem.currentText()  if self.cmb_f_oem.count() else "All"
        prog_f = self.cmb_f_prog.currentText() if self.cmb_f_prog.count() else "All"
        eng_f  = self.cmb_f_eng.currentText()  if self.cmb_f_eng.count()  else "All"

        # Dates (default is today..today as set in __init__)
        dfrom = self.dt_from.date().toString("yyyy-MM-dd")
        dto   = self.dt_to.date().toString("yyyy-MM-dd")

        # Column indexes we’ll reference often
        col_code = self.cols.index("code")
        col_loc  = self.cols.index("location")
        col_oem  = self.cols.index("oem")
        col_prog = self.cols.index("program")
        col_task = self.cols.index("task_description")
        col_owner = self.cols.index("project_owner")
        col_recv = self.cols.index("received_date")
        col_eng  = self.cols.index("engineers")

        for r in range(self.tbl.rowCount()):
            def text(cidx: int) -> str:
                it = self.tbl.item(r, cidx)
                return (it.text() if it else "").strip()

            # Quick search across several columns (includes Engineers)
            hay = " ".join([
                text(col_code), text(col_prog), text(col_task),
                text(col_owner), text(col_oem), text(col_loc),
                text(col_eng)
            ]).lower()
            ok_q = (q in hay) if q else True

            # Dropdown filters (exact match unless 'All')
            ok_loc  = (loc_f == "All"  or text(col_loc)  == loc_f)
            ok_oem  = (oem_f == "All"  or text(col_oem)  == oem_f)
            ok_prog = (prog_f == "All" or text(col_prog) == prog_f)

            # Engineers: substring contains (case-insensitive)
            if eng_f == "All":
                ok_eng = True
            else:
                raw_eng = text(col_eng)
                ok_eng = eng_f.lower() in raw_eng.lower()

            # Date range filter (ISO yyyy-mm-dd string comparison is valid)
            recv = text(col_recv)
            ok_from = (recv >= dfrom) if dfrom else True
            ok_to   = (recv <= dto)   if dto   else True

            show = (ok_q and ok_loc and ok_oem and ok_prog and ok_eng and ok_from and ok_to)
            self.tbl.setRowHidden(r, not show)