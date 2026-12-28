"""
BudgetWise Record Viewer (.rcd)
Opens and displays financial records when you double-click an .rcd file.
"""

import os
import sys
import json
import csv
from pathlib import Path

# Find the project root folder so imports work from any folder
CURRENT_FILE = Path(__file__).resolve()
PROJECT_ROOT = CURRENT_FILE.parent if (CURRENT_FILE.parent / "models").exists() else CURRENT_FILE.parent.parent

# Add project root to python path
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QFileDialog, QMessageBox, QFrame
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QColor

# Import the rcd file manager
from models.rcd_format import RCDFileManager, InvalidRCDFileError

# Try to import the user manager to find saved folder paths
try:
    from utils.user_data_manager import UserDataManager
except ImportError:
    UserDataManager = None


class RCDViewerWindow(QMainWindow):
    def __init__(self, target_filepath: str | None = None):
        super().__init__()
        self.current_filepath: str | None = target_filepath
        self.unpacked_data = None
        
        # Default save path is Desktop
        self.user_storage_path = os.path.join(os.path.expanduser("~"), "Desktop")
        self._load_user_storage_preference()

        self.setWindowTitle("BudgetWise Record Viewer (.rcd)")
        self.resize(880, 640)
        self.init_ui()

        # If a file was passed when opening the app, load it now
        if self.current_filepath:
            self.load_rcd_file(self.current_filepath)

    def _load_user_storage_preference(self):
        # Look for the user's custom save folder saved in user settings
        if UserDataManager:
            try:
                manager = UserDataManager()
                all_data = manager.load_data()
                if isinstance(all_data, dict) and all_data:
                    first_user = next(iter(all_data.values()))
                    if isinstance(first_user, dict):
                        self.user_storage_path = first_user.get("report_export_path", self.user_storage_path)
            except Exception:
                pass

    def init_ui(self):
        # Window styling
        self.setStyleSheet("""
            QMainWindow {
                background-color: #0F172A;
            }
            QWidget {
                color: #F8FAFC;
                font-family: 'Segoe UI', Arial, sans-serif;
            }
            QPushButton {
                background-color: #1E293B;
                color: #F8FAFC;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 8px 16px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #334155;
                border-color: #38BDF8;
            }
            QPushButton#PrimaryBtn {
                background-color: #0284C7;
                border: none;
            }
            QPushButton#PrimaryBtn:hover {
                background-color: #0369A1;
            }
        """)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(16)

        # Top header area
        top_bar = QHBoxLayout()
        title_box = QVBoxLayout()

        self.title_lbl = QLabel("📁 BudgetWise Financial Archive Reader")
        self.title_lbl.setFont(QFont("Segoe UI", 16, QFont.Bold))
        self.title_lbl.setStyleSheet("color: #38BDF8;")

        self.file_path_lbl = QLabel("No file loaded. Click 'Open Other .rcd' to choose a file.")
        self.file_path_lbl.setFont(QFont("Segoe UI", 9))
        self.file_path_lbl.setStyleSheet("color: #94A3B8;")

        title_box.addWidget(self.title_lbl)
        title_box.addWidget(self.file_path_lbl)
        top_bar.addLayout(title_box)
        top_bar.addStretch()

        # Buttons at top right
        open_btn = QPushButton("Open Other .rcd")
        open_btn.clicked.connect(self.browse_file)
        top_bar.addWidget(open_btn)

        self.export_btn = QPushButton("Export to JSON / CSV")
        self.export_btn.setObjectName("PrimaryBtn")
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self.decompile_current_archive)
        top_bar.addWidget(self.export_btn)

        main_layout.addLayout(top_bar)

        # Four status cards in a row
        metrics_layout = QHBoxLayout()
        metrics_layout.setSpacing(12)

        self.card_status, self.lbl_status = self._create_metric_card("INTEGRITY STATUS", "UNCHECKED", "#94A3B8")
        self.card_user, self.lbl_user = self._create_metric_card("RECORD OWNER", "—", "#38BDF8")
        self.card_period, self.lbl_period = self._create_metric_card("STATEMENT WINDOW", "—", "#F8FAFC")
        self.card_spent, self.lbl_spent = self._create_metric_card("TOTAL RECORD SPEND", "$0.00", "#F87171")

        metrics_layout.addWidget(self.card_status)
        metrics_layout.addWidget(self.card_user)
        metrics_layout.addWidget(self.card_period)
        metrics_layout.addWidget(self.card_spent)
        main_layout.addLayout(metrics_layout)

        # Table container
        table_frame = QFrame()
        table_frame.setStyleSheet("background-color: #1E293B; border-radius: 10px; border: 1px solid #334155;")
        table_layout = QVBoxLayout(table_frame)
        table_layout.setContentsMargins(12, 12, 12, 12)

        table_heading = QLabel("Decrypted Ledger Entries")
        table_heading.setFont(QFont("Segoe UI", 11, QFont.Bold))
        table_heading.setStyleSheet("color: #E2E8F0; border: none; background: transparent;")
        table_layout.addWidget(table_heading)

        # Transactions table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Date", "Category", "Description", "Amount"])
        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #0F172A;
                color: #F8FAFC;
                gridline-color: #334155;
                border: 1px solid #334155;
                border-radius: 6px;
            }
            QHeaderView::section {
                background-color: #1E293B;
                color: #94A3B8;
                font-weight: bold;
                padding: 6px;
                border: none;
            }
        """)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)

        table_layout.addWidget(self.table)
        main_layout.addWidget(table_frame, 1)

    def _create_metric_card(self, title: str, initial_val: str, text_color: str):
        # Helper to make a simple small info box
        card = QFrame()
        card.setFixedHeight(75)
        card.setStyleSheet("background-color: #1E293B; border-radius: 8px; border: 1px solid #334155;")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl_t = QLabel(title)
        lbl_t.setFont(QFont("Segoe UI", 8, QFont.Bold))
        lbl_t.setStyleSheet("color: #94A3B8; border: none; background: transparent;")

        lbl_v = QLabel(initial_val)
        lbl_v.setFont(QFont("Segoe UI", 13, QFont.Bold))
        lbl_v.setStyleSheet(f"color: {text_color}; border: none; background: transparent;")

        layout.addWidget(lbl_t)
        layout.addWidget(lbl_v)
        return card, lbl_v

    def browse_file(self):
        # Open file picker starting in the user's preferred folder
        path, _ = QFileDialog.getOpenFileName(
            self, "Open BudgetWise Record", self.user_storage_path, "BudgetWise Records (*.rcd);;All Files (*)"
        )
        if path:
            self.load_rcd_file(path)

    def load_rcd_file(self, filepath: str):
        abs_path = os.path.abspath(filepath)
        self.current_filepath = abs_path
        self.file_path_lbl.setText(abs_path)

        if not os.path.exists(abs_path):
            QMessageBox.warning(self, "File Not Found", f"Cannot find archive:\n{abs_path}")
            return

        try:
            # Read and unpack the rcd file
            data = RCDFileManager.unpack_file(abs_path)
            self.unpacked_data = data

            # Update status badges
            self.lbl_status.setText("VERIFIED ✅")
            self.lbl_status.setStyleSheet("color: #10B981; border: none; background: transparent;")

            self.lbl_user.setText(data.get("user", "Unknown"))
            
            period = data.get("period", {})
            self.lbl_period.setText(f"{period.get('start', '?')} → {period.get('end', '?')}")

            summary = data.get("summary", {})
            total_spent = summary.get("total_expenses", summary.get("weekly_expenses", 0.0))
            currency = summary.get("currency", "AUD")
            self.lbl_spent.setText(f"${float(total_spent):,.2f} {currency}")

            # Fill in the table rows
            records = data.get("records", [])
            self.table.setRowCount(len(records))
            for idx, r in enumerate(records):
                date_item = QTableWidgetItem(str(r.get("date", "")))
                cat_item = QTableWidgetItem(str(r.get("category", "")))
                desc_item = QTableWidgetItem(str(r.get("description", "")))
                
                amt = float(r.get("amount", 0.0))
                amt_item = QTableWidgetItem(f"${amt:,.2f}")
                amt_item.setForeground(QColor("#F87171") if cat_item.text().lower() != "income" else QColor("#4ADE80"))

                self.table.setItem(idx, 0, date_item)
                self.table.setItem(idx, 1, cat_item)
                self.table.setItem(idx, 2, desc_item)
                self.table.setItem(idx, 3, amt_item)

            self.export_btn.setEnabled(True)

        except InvalidRCDFileError as e:
            # The archive checksum detects accidental corruption, not malicious edits.
            self.lbl_status.setText("CHECKSUM MISMATCH ❌")
            self.lbl_status.setStyleSheet("color: #EF4444; border: none; background: transparent;")
            self.table.setRowCount(0)
            self.export_btn.setEnabled(False)
            QMessageBox.critical(
                self,
                "Archive Integrity Check Failed",
                f"The selected archive could not be validated:\n\n{e}\n\n"
                "A checksum mismatch can indicate an incomplete or corrupted file. The checksum is not a digital signature and cannot prove who created or modified an archive."
            )
        except Exception as e:
            QMessageBox.critical(self, "Read Error", f"Unable to open .rcd archive:\n{e}")

    def decompile_current_archive(self):
        # Lets the user save the data as a normal JSON or CSV file
        if not self.unpacked_data or not self.current_filepath:
            return

        default_base = os.path.splitext(self.current_filepath)[0] + ".json"

        save_path, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Decompile Financial Archive",
            default_base,
            "JSON Format (*.json);;CSV Format (*.csv)"
        )
        if not save_path:
            return

        try:
            if save_path.lower().endswith(".csv") or "CSV" in selected_filter:
                with open(save_path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(["date", "category", "description", "amount"])
                    for r in self.unpacked_data.get("records", []):
                        row_vals = [r.get("date"), r.get("category"), r.get("description"), r.get("amount")]
                        safe_vals = [
                            ("'" + str(v)) if str(v or "")[:1] in ("=", "+", "-", "@", "\t", "\r") else v
                            for v in row_vals
                        ]
                        writer.writerow(safe_vals)
            else:
                with open(save_path, "w", encoding="utf-8") as f:
                    json.dump(self.unpacked_data, f, indent=2, ensure_ascii=False)

            QMessageBox.information(self, "Decompile Successful", f"File saved as:\n{save_path}")
        except Exception as e:
            QMessageBox.warning(self, "Export Failed", f"Could not save file:\n{e}")


def main():
    os.chdir(str(PROJECT_ROOT))
    app = QApplication(sys.argv)
    
    # Check if a file path was passed in when double-clicking
    file_to_open = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].lower().endswith(".rcd") else None
    
    window = RCDViewerWindow(file_to_open)
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
