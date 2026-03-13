# app/new_entry_dialog.py
from __future__ import annotations
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QLineEdit,
                               QDialogButtonBox, QComboBox, QCompleter, QPushButton, QHBoxLayout)
from PySide6.QtCore import Qt
from domain.validators import validate_required
from services.codegen import generate_code
from .manage_values_dialog import ManageValuesDialog   # <-- add

class NewEntryDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle('New Entry')

        v = QVBoxLayout(self)

        # Top row with Manage button
        top = QHBoxLayout()
        self.btn_manage = QPushButton("Manage Lists…")
        self.btn_manage.clicked.connect(self.manage_lists)
        top.addStretch()
        top.addWidget(self.btn_manage)
        v.addLayout(top)

        form = QFormLayout()

        def make_combo(items: list[str]) -> QComboBox:
            cmb = QComboBox()
            cmb.setEditable(True)
            cmb.addItems(items or [])
            comp = QCompleter(items or [])
            comp.setCaseSensitivity(Qt.CaseInsensitive)
            cmb.setCompleter(comp)
            cmb.setInsertPolicy(QComboBox.NoInsert)
            return cmb

        # Load from repo
        repo = getattr(parent, "repo", None)
        get = repo.get_lookup_values if repo else (lambda k: [])

        self.cmb_location = make_combo(get("location"))
        self.cmb_cae      = make_combo(get("cae_no"))
        self.cmb_oem      = make_combo(get("oem"))
        self.cmb_program  = make_combo(get("program"))
        self.cmb_owner    = make_combo(get("project_owner"))
        self.cmb_lead     = make_combo(get("lead_group"))
        self.cmb_engineer = make_combo(get("engineers"))

        self.txt_task  = QLineEdit()

        self.cmb_status = QComboBox()
        self.cmb_status.addItems(["Done", "Ongoing", "Stopped"])
        self.cmb_status.setEditable(False)

        form.addRow('Location*', self.cmb_location)
        form.addRow('CAE #',     self.cmb_cae)
        form.addRow('OEM',       self.cmb_oem)
        form.addRow('Program',   self.cmb_program)
        form.addRow('Task Description', self.txt_task)
        form.addRow('Project Owner',    self.cmb_owner)
        form.addRow('Lead Group',       self.cmb_lead)
        form.addRow('Engineers',        self.cmb_engineer)
        form.addRow('Status*',          self.cmb_status)
        v.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        v.addWidget(buttons)

        self._repo = repo  # save for later

    def manage_lists(self):
        dlg = ManageValuesDialog(self._repo, self)
        dlg.exec()
        # refresh all combos after changes
        self._refresh_combos()

    def _refresh_combos(self):
        if not self._repo:
            return
        def refill(cmb: QComboBox, items: list[str]):
            txt = cmb.currentText().strip()
            cmb.clear()
            cmb.addItems(items or [])
            # try restore typed text if still present
            ix = cmb.findText(txt, Qt.MatchFlag.MatchFixedString)
            if ix >= 0:
                cmb.setCurrentIndex(ix)
            else:
                cmb.setEditText(txt)
        refill(self.cmb_location, self._repo.get_lookup_values("location"))
        refill(self.cmb_cae,      self._repo.get_lookup_values("cae_no"))
        refill(self.cmb_oem,      self._repo.get_lookup_values("oem"))
        refill(self.cmb_program,  self._repo.get_lookup_values("program"))
        refill(self.cmb_owner,    self._repo.get_lookup_values("project_owner"))
        refill(self.cmb_lead,     self._repo.get_lookup_values("lead_group"))
        refill(self.cmb_engineer, self._repo.get_lookup_values("engineers"))

    def to_payload(self, repo):
        location = self.cmb_location.currentText().strip()
        status   = self.cmb_status.currentText().strip()
        validate_required(location, 'Location')
        validate_required(status, 'Status')

        # ensure new typed values are recorded
        for kind, value in [
            ("location",      location),
            ("cae_no",        self.cmb_cae.currentText().strip()),
            ("oem",           self.cmb_oem.currentText().strip()),
            ("program",       self.cmb_program.currentText().strip()),
            ("project_owner", self.cmb_owner.currentText().strip()),
            ("lead_group",    self.cmb_lead.currentText().strip()),
            ("engineers",     self.cmb_engineer.currentText().strip()),
        ]:
            if value:
                repo.add_lookup_value(kind, value)

        code = generate_code(repo, location)
        return {
            "code": code,
            "location": location,
            "cae_no": self.cmb_cae.currentText().strip() or None,
            "oem": self.cmb_oem.currentText().strip() or None,
            "program": self.cmb_program.currentText().strip() or None,
            "task_description": self.txt_task.text().strip() or None,
            "project_owner": self.cmb_owner.currentText().strip() or None,
            "status": status,
            "lead_group": self.cmb_lead.currentText().strip() or None,
            "engineers": self.cmb_engineer.currentText().strip() or None,
            # dates are auto-filled in main_window.create_entry()
        }