"""BudgetWise AI — Settings & Local Document Storage dialogs."""

from __future__ import annotations

import os
import re
import shutil
import sys
import webbrowser
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

DIALOG_STYLE = """
    QDialog {
        background-color: #090E1A;
        color: #F1F5F9;
        font-family: 'Segoe UI', Arial, sans-serif;
    }
    QLabel { color: #F1F5F9; background: transparent; border: none; }
    QComboBox, QSpinBox, QLineEdit {
        background-color: #0D1424;
        color: #F8FAFC;
        border: 1px solid #293855;
        border-radius: 8px;
        padding: 6px 10px;
    }
    QListWidget {
        background-color: #0D1424;
        color: #E2E8F0;
        border: 1px solid #1E293B;
        border-radius: 10px;
        padding: 6px;
    }
    QListWidget::item {
        padding: 8px 10px;
        border-radius: 6px;
    }
    QListWidget::item:selected {
        background-color: rgba(56, 189, 248, 0.2);
        color: #F8FAFC;
    }
"""


def get_documents_dir(username: str) -> Path:
    """Return a safe, isolated per-user local document storage directory."""
    if getattr(sys, "frozen", False):
        base = Path(os.environ.get("APPDATA") or Path.home() / ".budgetwise") / "BudgetWise AI"
    else:
        base = Path(__file__).resolve().parent.parent / "documents"
    safe_user = re.sub(r"[^A-Za-z0-9_\-]", "_", str(username or "Student")).strip("_") or "Student"
    target = base / safe_user
    target.mkdir(parents=True, exist_ok=True)
    return target


class SettingsDialog(QDialog):
    """App settings dialog accessible from the profile icon menu."""

    def __init__(
        self,
        *,
        budget_alert_threshold: int,
        ai_strictness: str,
        report_export_path: str,
        sync_key: str = "",
        on_open_documents=None,
        on_sync_push=None,
        on_sync_pull=None,
        parent=None,
    ):
        super().__init__(parent)
        self.report_export_path = report_export_path
        self.sync_key = str(sync_key or "")
        self.on_open_documents = on_open_documents
        self.on_sync_push = on_sync_push
        self.on_sync_pull = on_sync_pull
        self.setWindowTitle("Settings")
        self.setFixedWidth(470)
        self.setStyleSheet(DIALOG_STYLE)
        self._build_ui(budget_alert_threshold, ai_strictness)

    def _build_ui(self, threshold: int, strictness: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)

        title = QLabel("⚙️  App Settings")
        title.setFont(QFont("Segoe UI", 15, QFont.Bold))
        layout.addWidget(title)

        card = QFrame()
        card.setStyleSheet("QFrame { background-color: #0D1424; border: 1px solid #1E293B; border-radius: 12px; }")
        c_lyt = QVBoxLayout(card)
        c_lyt.setContentsMargins(16, 14, 16, 14)
        c_lyt.setSpacing(8)

        c_lyt.addWidget(QLabel("Budget Alert Threshold (%):"))
        self.spin_threshold = QSpinBox()
        self.spin_threshold.setRange(50, 95)
        self.spin_threshold.setValue(int(threshold or 80))
        self.spin_threshold.setSuffix("%")
        c_lyt.addWidget(self.spin_threshold)

        c_lyt.addWidget(QLabel("SafeSpend Sensitivity:"))
        self.combo_strict = QComboBox()
        options = [
            "Strict (EWMA Alpha 0.50 - High Vigilance)",
            "Standard (EWMA Alpha 0.35 - Balanced)",
            "Standard (EWMA Balanced)",
            "Relaxed (EWMA Alpha 0.20 - Flexible)",
        ]
        self.combo_strict.addItems(options)
        if strictness in options:
            self.combo_strict.setCurrentText(strictness)
        c_lyt.addWidget(self.combo_strict)

        c_lyt.addWidget(QLabel("Default Export Folder:"))
        path_row = QHBoxLayout()
        self.lbl_path = QLabel(self.report_export_path)
        self.lbl_path.setStyleSheet("color: #94A3B8; font-size: 11px;")
        self.lbl_path.setWordWrap(True)
        btn_browse = QPushButton("Browse")
        btn_browse.setStyleSheet("background-color: #1E293B; color: #F8FAFC; border: 1px solid #334155; border-radius: 6px; padding: 5px 12px; font-weight: 600;")
        btn_browse.clicked.connect(self._choose_folder)
        path_row.addWidget(self.lbl_path, 1)
        path_row.addWidget(btn_browse)
        c_lyt.addLayout(path_row)

        layout.addWidget(card)

        # Cross-Device Sync card
        sync_card = QFrame()
        sync_card.setStyleSheet("QFrame { background-color: #0D1424; border: 1px solid #1E293B; border-radius: 12px; }")
        s_lyt = QVBoxLayout(sync_card)
        s_lyt.setContentsMargins(16, 12, 16, 12)
        s_lyt.setSpacing(8)
        s_lyt.addWidget(QLabel("☁️  Cross-Device Sync (Desktop ↔ Android):"))

        key_row = QHBoxLayout()
        self.sync_key_input = QLineEdit(self.sync_key)
        self.sync_key_input.setPlaceholderText("Paste or generate a Sync Key (16+ chars)")
        btn_gen = QPushButton("Generate")
        btn_gen.setStyleSheet("background-color: #1E293B; color: #38BDF8; border: 1px solid #293855; border-radius: 6px; padding: 6px 10px; font-weight: 600;")
        btn_gen.clicked.connect(self._generate_key)
        key_row.addWidget(self.sync_key_input, 1)
        key_row.addWidget(btn_gen)
        s_lyt.addLayout(key_row)

        sync_btns = QHBoxLayout()
        btn_push = QPushButton("↑ Push to Cloud")
        btn_push.setStyleSheet("background-color: #1E293B; color: #34D399; border: 1px solid rgba(16,185,129,0.4); border-radius: 6px; padding: 6px 10px; font-weight: 700;")
        btn_push.clicked.connect(self._do_push)
        btn_pull = QPushButton("↓ Pull from Cloud")
        btn_pull.setStyleSheet("background-color: #1E293B; color: #60A5FA; border: 1px solid rgba(56,189,248,0.4); border-radius: 6px; padding: 6px 10px; font-weight: 700;")
        btn_pull.clicked.connect(self._do_pull)
        sync_btns.addWidget(btn_push)
        sync_btns.addWidget(btn_pull)
        s_lyt.addLayout(sync_btns)

        self.lbl_sync_status = QLabel("Use the same Sync Key on Windows and Android.")
        self.lbl_sync_status.setStyleSheet("color: #64748B; font-size: 11px;")
        self.lbl_sync_status.setWordWrap(True)
        s_lyt.addWidget(self.lbl_sync_status)
        layout.addWidget(sync_card)

        if callable(self.on_open_documents):
            btn_docs = QPushButton("📁  Open Document Storage")
            btn_docs.setFixedHeight(36)
            btn_docs.setStyleSheet("background-color: #111827; color: #38BDF8; border: 1px solid #293855; border-radius: 9px; font-weight: 700;")
            btn_docs.clicked.connect(self.on_open_documents)
            layout.addWidget(btn_docs)

        btn_row = QHBoxLayout()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setFixedHeight(38)
        btn_cancel.setStyleSheet("background-color: #111827; color: #94A3B8; border: 1px solid #293855; border-radius: 9px; font-weight: 600;")
        btn_cancel.clicked.connect(self.reject)

        btn_save = QPushButton("Save Settings")
        btn_save.setFixedHeight(38)
        btn_save.setStyleSheet(
            "background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #2563EB,stop:1 #10B981);"
            "color: #FFFFFF; border: none; border-radius: 9px; font-weight: 700;"
        )
        btn_save.clicked.connect(self.accept)

        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_save)
        layout.addLayout(btn_row)

    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Export Folder", self.report_export_path)
        if folder:
            self.report_export_path = folder
            self.lbl_path.setText(folder)

    def _generate_key(self):
        from utils.sync_service import generate_sync_key
        self.sync_key_input.setText(generate_sync_key())
        self.lbl_sync_status.setStyleSheet("color: #38BDF8; font-size: 11px;")
        self.lbl_sync_status.setText("New key generated — paste this exact key into your Android app.")

    def _do_push(self):
        if not callable(self.on_sync_push):
            return
        ok, msg = self.on_sync_push(self.sync_key_input.text().strip())
        self.lbl_sync_status.setStyleSheet("color: #34D399; font-size: 11px;" if ok else "color: #FCA5A5; font-size: 11px;")
        self.lbl_sync_status.setText(msg)

    def _do_pull(self):
        if not callable(self.on_sync_pull):
            return
        ok, msg = self.on_sync_pull(self.sync_key_input.text().strip())
        self.lbl_sync_status.setStyleSheet("color: #34D399; font-size: 11px;" if ok else "color: #FCA5A5; font-size: 11px;")
        self.lbl_sync_status.setText(msg)

    def get_values(self) -> dict:
        return {
            "budget_alert_threshold": self.spin_threshold.value(),
            "ai_safespend_strictness": self.combo_strict.currentText(),
            "report_export_path": self.report_export_path,
            "sync_key": self.sync_key_input.text().strip(),
        }


class DocumentStorageDialog(QDialog):
    """Local per-user vault for receipts, tax docs, payslips, and important files."""

    def __init__(self, username: str, parent=None):
        super().__init__(parent)
        self.docs_dir = get_documents_dir(username)
        self.setWindowTitle("Document Storage")
        self.resize(560, 440)
        self.setStyleSheet(DIALOG_STYLE)
        self._build_ui()
        self._refresh_list()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)

        title = QLabel("📁  Document Storage")
        title.setFont(QFont("Segoe UI", 15, QFont.Bold))
        sub = QLabel(f"Store receipts, payslips, tax summaries & important docs locally.\nFolder: {self.docs_dir}")
        sub.setStyleSheet("color: #94A3B8; font-size: 11px;")
        sub.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(sub)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(lambda _: self._open_selected())
        layout.addWidget(self.list_widget, 1)

        btn_row = QHBoxLayout()
        btn_add = QPushButton("+ Add Document")
        btn_add.setFixedHeight(36)
        btn_add.setStyleSheet(
            "background-color: #2563EB; color: #FFFFFF; border: none; border-radius: 8px; padding: 0 14px; font-weight: 700;"
        )
        btn_add.clicked.connect(self._add_document)

        btn_open = QPushButton("Open")
        btn_open.setFixedHeight(36)
        btn_open.setStyleSheet("background-color: #1E293B; color: #F8FAFC; border: 1px solid #334155; border-radius: 8px; padding: 0 14px; font-weight: 600;")
        btn_open.clicked.connect(self._open_selected)

        btn_folder = QPushButton("Open Folder")
        btn_folder.setFixedHeight(36)
        btn_folder.setStyleSheet("background-color: #1E293B; color: #38BDF8; border: 1px solid #293855; border-radius: 8px; padding: 0 14px; font-weight: 600;")
        btn_folder.clicked.connect(self._open_folder)

        btn_del = QPushButton("Delete")
        btn_del.setFixedHeight(36)
        btn_del.setStyleSheet("background-color: #111827; color: #F87171; border: 1px solid rgba(239,68,68,0.45); border-radius: 8px; padding: 0 14px; font-weight: 600;")
        btn_del.clicked.connect(self._delete_selected)

        btn_row.addWidget(btn_add)
        btn_row.addWidget(btn_open)
        btn_row.addWidget(btn_folder)
        btn_row.addStretch()
        btn_row.addWidget(btn_del)
        layout.addLayout(btn_row)

    def _refresh_list(self):
        self.list_widget.clear()
        files = sorted((p for p in self.docs_dir.iterdir() if p.is_file()), key=lambda p: p.name.lower())
        for f in files:
            size_kb = max(1, f.stat().st_size // 1024)
            item = QListWidgetItem(f"📄  {f.name}  ({size_kb} KB)")
            item.setData(Qt.UserRole, f.name)
            self.list_widget.addItem(item)

    def _add_document(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Financial Document(s)",
            "",
            "All Files (*);;Documents (*.pdf *.txt *.csv *.xlsx *.docx);;Images (*.png *.jpg *.jpeg *.webp)",
        )
        for src in paths:
            safe_name = os.path.basename(src)
            dest = self.docs_dir / safe_name
            counter = 1
            while dest.exists():
                stem, ext = os.path.splitext(safe_name)
                dest = self.docs_dir / f"{stem}_{counter}{ext}"
                counter += 1
            shutil.copy2(src, dest)
        self._refresh_list()

    def _selected_path(self) -> Path | None:
        item = self.list_widget.currentItem()
        if not item:
            return None
        name = os.path.basename(str(item.data(Qt.UserRole) or ""))
        path = self.docs_dir / name
        return path if path.is_file() else None

    def _open_selected(self):
        path = self._selected_path()
        if not path:
            return
        if os.name == "nt":
            os.startfile(str(path))
        else:
            webbrowser.open(path.as_uri())

    def _open_folder(self):
        if os.name == "nt":
            os.startfile(str(self.docs_dir))
        else:
            webbrowser.open(self.docs_dir.as_uri())

    def _delete_selected(self):
        path = self._selected_path()
        if not path:
            return
        reply = QMessageBox.question(
            self, "Delete Document", f"Delete '{path.name}' from Document Storage?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            path.unlink(missing_ok=True)
            self._refresh_list()
