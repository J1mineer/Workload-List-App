# app/manage_values_dialog.py
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton,
    QComboBox, QLineEdit, QMessageBox, QLabel, QCheckBox, QInputDialog
)

class ManageValuesDialog(QDialog):
    """
    Manage lookup values for: Location / CAE # / OEM / Program / Project Owner / Lead Group / Engineers
    Actions: Rename (with mass-update), Deactivate/Reactivate, Delete (only if unused).
    Shows usage count and can include inactive values on demand.
    """
    def __init__(self, repo, parent=None):
        super().__init__(parent)
        self.repo = repo
        self.setWindowTitle("Manage Lookup Values")
        self.resize(520, 480)

        self.kind_map = {
            "Location": "location",
            "CAE #": "cae_no",
            "OEM": "oem",
            "Program": "program",
            "Project Owner": "project_owner",
            "Lead Group": "lead_group",
            "Engineers": "engineers",
        }

        v = QVBoxLayout(self)

        # Top row: kind + show inactive
        top = QHBoxLayout()
        top.addWidget(QLabel("List:"))
        self.cmb_kind = QComboBox()
        self.cmb_kind.addItems(self.kind_map.keys())
        self.chk_inactive = QCheckBox("Show inactive")
        top.addWidget(self.cmb_kind)
        top.addStretch()
        top.addWidget(self.chk_inactive)
        v.addLayout(top)

        # List of values
        self.lst = QListWidget()
        self.lst.setSelectionMode(self.lst.SelectionMode.SingleSelection)
        v.addWidget(self.lst)

        # Usage
        self.lbl_usage = QLabel("Usage: 0")
        v.addWidget(self.lbl_usage)

        # Buttons
        row = QHBoxLayout()
        self.btn_rename = QPushButton("Rename…")
        self.btn_deactivate = QPushButton("Deactivate")
        self.btn_reactivate = QPushButton("Reactivate")
        self.btn_delete = QPushButton("Delete")
        row.addWidget(self.btn_rename)
        row.addWidget(self.btn_deactivate)
        row.addWidget(self.btn_reactivate)
        row.addWidget(self.btn_delete)
        row.addStretch()
        v.addLayout(row)

        # Close
        close_row = QHBoxLayout()
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        close_row.addStretch()
        close_row.addWidget(btn_close)
        v.addLayout(close_row)

        # signals
        self.cmb_kind.currentTextChanged.connect(self.reload)
        self.chk_inactive.toggled.connect(self.reload)
        self.lst.currentTextChanged.connect(self._update_usage)
        self.btn_rename.clicked.connect(self._rename_selected)
        self.btn_deactivate.clicked.connect(lambda: self._set_active(False))
        self.btn_reactivate.clicked.connect(lambda: self._set_active(True))
        self.btn_delete.clicked.connect(self._delete_selected)

        self.reload()

    # Helpers
    def _current_kind_value(self):
        label = self.cmb_kind.currentText()
        kind = self.kind_map[label]
        val = self.lst.currentItem().text() if self.lst.currentItem() else ""
        return kind, val

    def reload(self):
        show_inactive = self.chk_inactive.isChecked()
        label = self.cmb_kind.currentText()
        kind = self.kind_map[label]

        values = self.repo.get_lookup_values(kind, include_inactive=show_inactive)
        self.lst.clear()
        self.lst.addItems(values)
        self._update_usage()

    def _update_usage(self):
        kind, val = self._current_kind_value()
        c = self.repo.usage_count(kind, val) if val else 0
        self.lbl_usage.setText(f"Usage: {c}")
        # enable delete only when unused
        self.btn_delete.setEnabled(val != "" and c == 0)

    def _rename_selected(self):
        kind, old = self._current_kind_value()
        if not old:
            return
        new, ok = QInputDialog.getText(self, "Rename", f"Rename '{old}' to:")
        if not ok or not (new or "").strip():
            return
        new = new.strip()
        try:
            self.repo.rename_lookup_value_everywhere(kind, old, new)
            QMessageBox.information(self, "Renamed", f"'{old}' → '{new}' (entries updated)")
            self.reload()
        except Exception as ex:
            QMessageBox.critical(self, "Error", str(ex))

    def _set_active(self, active: bool):
        kind, val = self._current_kind_value()
        if not val:
            return
        try:
            if active:
                self.repo.reactivate_lookup_value(kind, val)
                QMessageBox.information(self, "Reactivated", f"'{val}' is active.")
            else:
                self.repo.deactivate_lookup_value(kind, val)
                QMessageBox.information(self, "Deactivated", f"'{val}' is hidden from dropdowns.")
            self.reload()
        except Exception as ex:
            QMessageBox.critical(self, "Error", str(ex))

    def _delete_selected(self):
        kind, val = self._current_kind_value()
        if not val:
            return
        reply = QMessageBox.question(
            self, "Delete",
            f"Delete '{val}'?\nOnly allowed if unused.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        try:
            self.repo.delete_lookup_value(kind, val)
            QMessageBox.information(self, "Deleted", f"'{val}' removed.")
            self.reload()
        except Exception as ex:
            QMessageBox.critical(self, "Error", str(ex))