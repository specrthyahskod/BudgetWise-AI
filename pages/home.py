import os
import sys
import webbrowser
import math
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QPushButton,
    QDialog, QLineEdit, QComboBox, QDateEdit, QMessageBox, QCalendarWidget,
    QMenu, QFileDialog, QInputDialog
)
from PyQt5.QtCore import Qt, QDate, pyqtSignal, QSize
from PyQt5.QtGui import QFont, QColor, QTextCharFormat, QPixmap, QIcon, QPainter, QPainterPath

from utils.manager import ThemeManager
from utils.user_data_manager import UserDataManager
from utils.excel_manager import update_user_password
from models.ai_engine import StudentAIEngine
from utils.currency_service import load_country_currency_data
from pages.onboarding import StudentOnboardingWizard
from widgets.study_dialog import StudyShiftMatrixDialog
from widgets.student_tax import TaxCalculator

try:
    import session_manager
except ImportError:
    session_manager = None

ai_engine = StudentAIEngine()

COUNTRY_DATA = load_country_currency_data()

VISA_WORK_LIMITS = {
    "Australia": {"weekly": None, "fortnightly": 48.0, "visa_type": "Subclass 500 standard limit while study is in session"},
}

def resolve_country_limit(country_name):
    c_str = str(country_name).lower()
    if "australia" in c_str:
        return "Australia", VISA_WORK_LIMITS["Australia"]
    return country_name, {"weekly": None, "fortnightly": None, "visa_type": "Visa-specific conditions are not modeled by this app"}


def normalize_country_name(country_name):
    """Repair double-encoded/mojibake country strings by matching valid COUNTRY_DATA keys."""
    if not COUNTRY_DATA:
        return "India 🇮🇳"
    raw = str(country_name or "").strip()
    if raw in COUNTRY_DATA:
        return raw
    # Keep leading ASCII letters/spaces (e.g. 'India' from 'India ÃƒÆ’...')
    import re
    ascii_match = re.match(r"^[A-Za-z][A-Za-z\s\-]*", raw)
    prefix = ascii_match.group(0).strip().casefold() if ascii_match else ""
    if prefix:
        for key in COUNTRY_DATA:
            if key.casefold().startswith(prefix):
                return key
    if "India 🇮🇳" in COUNTRY_DATA:
        return "India 🇮🇳"
    return next(iter(COUNTRY_DATA))

def calculate_ewma(samples, alpha=0.35):
    if not samples:
        return 0.0
    ewma = samples[0]
    for sample in samples[1:]:
        ewma = (alpha * sample) + ((1 - alpha) * ewma)
    return ewma

class WorkCalendarDialog(QDialog):
    def __init__(self, work_days, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Work Shift Calendar")
        self.setFixedSize(420, 500)
        self.setStyleSheet("background-color: #0F172A; color: #F8FAFC;")
        self.work_days = set(work_days)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("📅 Work Shift Tracker")
        title.setFont(QFont("Segoe UI", 13, QFont.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(False)
        self.calendar.setMaximumDate(QDate.currentDate())
        self.calendar.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.calendar.setStyleSheet("""
            QCalendarWidget {
                background-color: #1E293B;
                border: 1px solid #334155;
                border-radius: 10px;
            }
            QCalendarWidget QWidget#qt_calendar_navigationbar {
                background-color: #0F172A;
                border-bottom: 1px solid #334155;
            }
            QCalendarWidget QToolButton {
                color: #F8FAFC;
                background-color: transparent;
                font-weight: bold;
                border-radius: 4px;
            }
            QCalendarWidget QToolButton:hover { background-color: #334155; }
            QCalendarWidget QMenu { background-color: #1E293B; color: #F8FAFC; }
            QCalendarWidget QSpinBox { color: #F8FAFC; background-color: #0F172A; }
            QCalendarWidget QTableView {
                background-color: #1E293B;
                color: #F8FAFC;
                selection-background-color: #2563EB;
                gridline-color: #334155;
            }
            QCalendarWidget QHeaderView::section {
                background-color: #0F172A;
                color: #94A3B8;
                font-weight: bold;
                border: none;
                padding: 4px;
            }
        """)

        self.highlight_format = QTextCharFormat()
        self.highlight_format.setBackground(QColor("#16A34A"))
        self.highlight_format.setForeground(QColor("#FFFFFF"))
        self.normal_format = QTextCharFormat()

        self.status_label = QLabel("")
        self.status_label.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self.status_label.setStyleSheet("color: #60A5FA;")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_toggle = QPushButton("Mark / Unmark Date Worked")
        btn_toggle.setFixedHeight(38)
        btn_toggle.setStyleSheet("background-color: #2563EB; color: white; font-weight: bold; border-radius: 6px; border: none;")
        btn_toggle.clicked.connect(self.toggle_selected_date)

        btn_save = QPushButton("Save & Update Budget")
        btn_save.setFixedHeight(38)
        btn_save.setStyleSheet("background-color: #16A34A; color: white; font-weight: bold; border-radius: 6px; border: none;")
        btn_save.clicked.connect(self.accept)

        layout.addWidget(title)
        layout.addWidget(self.calendar)
        layout.addWidget(btn_toggle)
        layout.addWidget(self.status_label)
        layout.addWidget(btn_save)

        self.setLayout(layout)
        self.apply_calendar_highlights()

    def apply_calendar_highlights(self):
        for date_str in self.work_days:
            qdate = QDate.fromString(date_str, "yyyy-MM-dd")
            self.calendar.setDateTextFormat(qdate, self.highlight_format)
        self.status_label.setText(f"Shifts Logged in Fortnight: {len(self.work_days)} / 14 Days")

    def toggle_selected_date(self):
        selected_qdate = self.calendar.selectedDate()
        if selected_qdate > QDate.currentDate():
            QMessageBox.warning(self, "Future Date Not Allowed", "You cannot log work shifts for future dates.")
            return
        date_str = selected_qdate.toString("yyyy-MM-dd")
        if date_str in self.work_days:
            self.work_days.remove(date_str)
            self.calendar.setDateTextFormat(selected_qdate, self.normal_format)
        else:
            if len(self.work_days) >= 14:
                QMessageBox.information(
                    self,
                    "New Fortnight Starting",
                    "You have completed your 14-day work cycle.\nMarking this 15th shift will finalize the previous fortnight and start a new cycle."
                )
            self.work_days.add(date_str)
            self.calendar.setDateTextFormat(selected_qdate, self.highlight_format)
        self.status_label.setText(f"Shifts Logged in Fortnight: {len(self.work_days)} / 14 Days")

    def get_work_days(self):
        return list(self.work_days)

class EmergencyFundDialog(QDialog):
    def __init__(self, current_fund, remaining_savings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Emergency Vault")
        self.setFixedSize(410, 420)
        self.current_fund = float(current_fund)
        self.remaining_savings = float(remaining_savings)
        self.is_locked = self.remaining_savings >= 500.0
        self.setStyleSheet("""
            QDialog {
                background-color: #090E1A;
                color: #F1F5F9;
                font-family: 'Segoe UI', Arial, sans-serif;
            }
            QLabel { color: #F1F5F9; background: transparent; border: none; }
            QLineEdit {
                background-color: #0D1424;
                color: #F8FAFC;
                border: 1px solid #293855;
                border-radius: 10px;
                padding: 0 12px;
                font-size: 14px;
                font-weight: 600;
            }
            QLineEdit:focus { border: 1px solid #38BDF8; }
        """)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)

        header_row = QHBoxLayout()
        title = QLabel("🛡️  Emergency Vault")
        title.setFont(QFont("Segoe UI", 15, QFont.Bold))
        lock_pill = QLabel("🔒 Locked" if self.is_locked else "🔓 Unlocked")
        lock_pill.setStyleSheet(
            "background-color: rgba(245, 158, 11, 0.14); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.4);"
            "border-radius: 12px; padding: 4px 10px; font-size: 11px; font-weight: 700;"
            if self.is_locked
            else "background-color: rgba(16, 185, 129, 0.14); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.4);"
            "border-radius: 12px; padding: 4px 10px; font-size: 11px; font-weight: 700;"
        )
        header_row.addWidget(title)
        header_row.addStretch()
        header_row.addWidget(lock_pill)
        layout.addLayout(header_row)

        card = QFrame()
        card.setStyleSheet(
            "QFrame { background-color: #0D1424; border: 1px solid #1E293B;"
            "border-top: 3px solid #10B981; border-radius: 14px; }"
        )
        c_lyt = QVBoxLayout(card)
        c_lyt.setContentsMargins(18, 16, 18, 16)
        c_lyt.setSpacing(4)

        lbl_cap = QLabel("VAULT BALANCE")
        lbl_cap.setFont(QFont("Segoe UI", 8, QFont.Bold))
        lbl_cap.setStyleSheet("color: #64748B; letter-spacing: 0.6px;")

        lbl_bal = QLabel(f"${self.current_fund:,.2f}")
        lbl_bal.setFont(QFont("Segoe UI", 26, QFont.Bold))
        lbl_bal.setStyleSheet("color: #34D399;")

        self.info_label = QLabel(f"Fortnight Savings: <b>${self.remaining_savings:,.2f}</b>  ·  Withdraw unlocks below $500")
        self.info_label.setStyleSheet("color: #94A3B8; font-size: 11px;")

        c_lyt.addWidget(lbl_cap)
        c_lyt.addWidget(lbl_bal)
        c_lyt.addWidget(self.info_label)
        layout.addWidget(card)

        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("Enter amount ($ AUD)")
        self.amount_input.setFixedHeight(40)
        layout.addWidget(self.amount_input)

        chips = QHBoxLayout()
        chips.setSpacing(8)
        for quick_val in (25, 50, 100, 200):
            chip = QPushButton(f"${quick_val}")
            chip.setFixedHeight(30)
            chip.setStyleSheet("""
                QPushButton {
                    background-color: #111827; color: #CBD5E1;
                    border: 1px solid #293855; border-radius: 8px; font-weight: 600; font-size: 12px;
                }
                QPushButton:hover { border-color: #38BDF8; color: #38BDF8; }
            """)
            chip.clicked.connect(lambda _, v=quick_val: self.amount_input.setText(str(v)))
            chips.addWidget(chip)
        layout.addLayout(chips)

        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: #FCA5A5; font-size: 11px; font-weight: 600;")
        layout.addWidget(self.status_label)

        btn_deposit = QPushButton("Deposit to Vault")
        btn_deposit.setFixedHeight(40)
        btn_deposit.setStyleSheet("""
            QPushButton {
                background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #059669,stop:1 #10B981);
                color: #FFFFFF; font-weight: 700; border-radius: 10px; border: none; font-size: 13px;
            }
            QPushButton:hover {
                background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #10B981,stop:1 #34D399);
            }
        """)
        btn_deposit.clicked.connect(self.deposit)

        btn_withdraw = QPushButton("Withdraw Emergency Funds")
        btn_withdraw.setFixedHeight(38)
        btn_withdraw.setStyleSheet("""
            QPushButton {
                background-color: #111827; color: #F87171;
                font-weight: 700; border-radius: 10px; border: 1px solid rgba(239, 68, 68, 0.45);
            }
            QPushButton:hover { background-color: rgba(239, 68, 68, 0.14); border-color: #EF4444; }
        """)
        btn_withdraw.clicked.connect(self.withdraw)

        layout.addWidget(btn_deposit)
        layout.addWidget(btn_withdraw)

    def _parse_amount(self):
        raw = self.amount_input.text().strip().replace("$", "").replace(",", "")
        try:
            val = float(raw)
        except ValueError:
            self.status_label.setText("Enter a valid numeric amount.")
            return None
        if not math.isfinite(val) or not 0 < val <= 1_000_000:
            self.status_label.setText("Amount must be between $0.01 and $1,000,000.")
            return None
        self.status_label.setText("")
        return val

    def deposit(self):
        val = self._parse_amount()
        if val is None:
            return
        self.current_fund += val
        self.accept()

    def withdraw(self):
        if self.remaining_savings >= 500.0:
            QMessageBox.warning(
                self,
                "🔒 Vault Locked!",
                f"Emergency withdrawal is locked!\n\nYour fortnight savings (${self.remaining_savings:.2f}) is $500 or more. The Emergency Fund can ONLY be touched when savings fall below $500 AUD.",
            )
            return
        val = self._parse_amount()
        if val is None:
            return
        if val > self.current_fund:
            self.status_label.setText("Cannot withdraw more than current vault balance.")
            return
        self.current_fund -= val
        self.accept()

    def get_fund(self):
        return self.current_fund

class CurrencyConverterDialog(QDialog):
    def __init__(self, selected_country, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Personalized AUD Currency Converter")
        self.setFixedSize(340, 300)
        self.selected_country = selected_country
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        title = QLabel("🔀 AUD Converter")
        title.setFont(QFont("Segoe UI", 12, QFont.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.aud_input = QLineEdit()
        self.aud_input.setPlaceholderText("Amount in AUD ($)")
        self.aud_input.setFixedHeight(34)

        self.country_combo = QComboBox()
        country_keys = list(COUNTRY_DATA.keys())
        self.country_combo.addItems(country_keys)
        self.country_combo.setCurrentText(self.selected_country)
        self.country_combo.setFixedHeight(34)

        self.result_label = QLabel("Converted: ---")
        self.result_label.setFont(QFont("Segoe UI", 11, QFont.Bold))
        self.result_label.setStyleSheet("color: #2563EB;")
        self.result_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.result_label.setWordWrap(True)

        calc_btn = QPushButton("Convert")
        calc_btn.setFixedHeight(36)
        calc_btn.setStyleSheet("background-color: #2563EB; color: white; font-weight: bold; border-radius: 6px; border: none;")
        calc_btn.clicked.connect(self.calculate_conversion)

        layout.addWidget(title)
        layout.addWidget(QLabel("Select Country Currency:"))
        layout.addWidget(self.country_combo)
        layout.addWidget(self.aud_input)
        layout.addWidget(calc_btn)
        layout.addWidget(self.result_label)

        self.setLayout(layout)

    def calculate_conversion(self):
        aud_text = self.aud_input.text().strip()
        if aud_text == "":
            self.result_label.setText("Enter a valid number!")
            return
        try:
            aud = float(aud_text)
            if not math.isfinite(aud) or not 0 <= aud <= 100_000_000:
                raise ValueError
            c_name = self.country_combo.currentText()
            info = COUNTRY_DATA[c_name]
            rate = info["rate"]
            currency_code = info["currency"]
            converted = aud * rate
            if not math.isfinite(converted):
                raise ValueError
            symbol = currency_code.rsplit("(", 1)[-1].rstrip(")")
            if info["rate_source"] == "Live exchange-rate feed":
                note = f"Live feed rate, updated {info['rate_updated_at']}."
            elif info["rate_source"] == "Cached exchange-rate feed":
                note = f"Cached feed rate, last updated {info['rate_updated_at']}."
            else:
                note = "Using a bundled reference rate because a live rate is unavailable."
            self.result_label.setText(f"Converted: {symbol}{converted:,.2f}\n{note}")
        except Exception:
            self.result_label.setText("Enter a valid number!")

class VisaWorkTrackerDialog(QDialog):
    def __init__(self, hourly_wage, hours_worked, country_name="Australia", parent=None):
        super().__init__(parent)
        self.hourly_wage = float(hourly_wage)
        self.hours_worked = float(hours_worked)
        self.resolved_name, self.country_limit_info = resolve_country_limit(country_name)
        
        self.weekly_limit = self.country_limit_info["weekly"]
        self.fortnightly_limit = self.country_limit_info["fortnightly"]
        self.visa_type = self.country_limit_info["visa_type"]

        self.setWindowTitle(f"Student Visa Work Limits — {self.resolved_name}")
        self.setFixedSize(380, 320)
        self.setStyleSheet("background-color: #0F172A; color: #F8FAFC;")
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        title = QLabel(f"⏱️ {self.resolved_name} Visa Work Limits")
        title.setFont(QFont("Segoe UI", 12, QFont.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        if self.fortnightly_limit is not None:
            subtitle_text = f"Standard reference: up to {self.fortnightly_limit:.0f} hours per fortnight while study is in session. Exceptions and breaks apply.\n{self.visa_type}"
        else:
            subtitle_text = f"No automated limit check is available for this destination. Verify your own visa conditions.\n{self.visa_type}"
        subtitle = QLabel(subtitle_text)
        subtitle.setFont(QFont("Segoe UI", 8))
        subtitle.setStyleSheet("color: #94A3B8;")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setWordWrap(True)

        self.w1_input = QLineEdit()
        self.w1_input.setPlaceholderText("First 7-day period hours")
        self.w1_input.setText(str(round(self.hours_worked / 2.0, 1)))
        self.w1_input.setFixedHeight(34)

        self.w2_input = QLineEdit()
        self.w2_input.setPlaceholderText("Second 7-day period hours")
        self.w2_input.setText(str(round(self.hours_worked / 2.0, 1)))
        self.w2_input.setFixedHeight(34)

        self.status_label = QLabel(f"Hourly pay reference: ${self.hourly_wage:.2f}/hr")
        self.status_label.setFont(QFont("Segoe UI", 9, QFont.Bold))
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        check_btn = QPushButton("Check Work Hours")
        check_btn.setFixedHeight(36)
        check_btn.setStyleSheet("background-color: #16A34A; color: white; font-weight: bold; border-radius: 6px; border: none;")
        check_btn.clicked.connect(self.check_compliance)

        close_btn = QPushButton("Done")
        close_btn.setFixedHeight(34)
        close_btn.clicked.connect(self.accept)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.w1_input)
        layout.addWidget(self.w2_input)
        layout.addWidget(check_btn)
        layout.addWidget(self.status_label)
        layout.addWidget(close_btn)

        self.setLayout(layout)

    def check_compliance(self):
        w1_text = self.w1_input.text().strip()
        w2_text = self.w2_input.text().strip()
        
        try:
            w1 = float(w1_text) if w1_text != "" else 0.0
            w2 = float(w2_text) if w2_text != "" else 0.0
            if not all(math.isfinite(value) and 0 <= value <= 168 for value in (w1, w2)):
                raise ValueError
        except ValueError:
            self.status_label.setText("Enter valid hours from 0 to 168 for each 7-day period.")
            return

        self.hours_worked = w1 + w2
        earnings = self.hours_worked * self.hourly_wage

        weekly_breach = self.weekly_limit is not None and (w1 > self.weekly_limit or w2 > self.weekly_limit)
        fortnightly_breach = self.fortnightly_limit is not None and self.hours_worked > self.fortnightly_limit

        if weekly_breach or fortnightly_breach:
            self.status_label.setText(
                f"❌ Above the configured reference limit.\nLogged {self.hours_worked:.1f} hours. Estimated gross pay: ${earnings:,.2f}"
            )
            self.status_label.setStyleSheet("color: #DC2626; font-weight: bold;")
        else:
            if self.fortnightly_limit is None:
                self.status_label.setText(f"No visa determination available. Logged: {self.hours_worked:.1f} hrs. Estimated gross pay: ${earnings:,.2f}")
                self.status_label.setStyleSheet("color: #F59E0B; font-weight: bold;")
            else:
                rem = self.fortnightly_limit - self.hours_worked
                self.status_label.setText(f"Within the configured reference cap: {self.hours_worked:.1f} hrs ({rem:.1f} hrs remaining). Verify visa conditions.\nEstimated gross pay: ${earnings:,.2f}")
                self.status_label.setStyleSheet("color: #16A34A; font-weight: bold;")

    def get_hours(self):
        return self.hours_worked

class SetWageDialog(QDialog):
    def __init__(self, current_wage, current_shift_hours, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Set Wage & Shift Details")
        self.setFixedSize(300, 220)
        self.init_ui(current_wage, current_shift_hours)

    def init_ui(self, current_wage, current_shift_hours):
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        title = QLabel("Input Work Details")
        title.setFont(QFont("Segoe UI", 12, QFont.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(title)
        layout.addWidget(QLabel("Hourly Wage (AUD):"))
        self.wage_input = QLineEdit()
        self.wage_input.setText(str(current_wage))
        self.wage_input.setFixedHeight(34)
        layout.addWidget(self.wage_input)

        layout.addWidget(QLabel("Hours Worked Per Shift:"))
        self.hours_input = QLineEdit()
        self.hours_input.setText(str(current_shift_hours))
        self.hours_input.setFixedHeight(34)
        layout.addWidget(self.hours_input)

        save_btn = QPushButton("Save Details")
        save_btn.setFixedHeight(34)
        save_btn.setStyleSheet("background-color: #2563EB; color: white; font-weight: bold; border-radius: 6px; border: none;")
        save_btn.clicked.connect(self.validate_and_accept)
        layout.addWidget(save_btn)

        self.setLayout(layout)

    def validate_and_accept(self):
        try:
            wage = float(self.wage_input.text().strip())
            hours = float(self.hours_input.text().strip())
            if not math.isfinite(wage) or not 1 <= wage <= 10_000 or not math.isfinite(hours) or not 1 <= hours <= 24:
                raise ValueError
        except ValueError:
            QMessageBox.warning(self, "Invalid work details", "Enter a wage from $1 to $10,000 and shift length from 1 to 24 hours.")
            return
        self.accept()

    def get_details(self):
        w_text = self.wage_input.text().strip()
        h_text = self.hours_input.text().strip()
        try:
            w = float(w_text)
        except Exception:
            w = 26.44

        try:
            h = float(h_text)
        except Exception:
            h = 6.0

        return w, h

class AddTransactionDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("AI-Assisted Transaction Log")
        self.setFixedSize(340, 400)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("Add Transaction")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.date_input = QDateEdit()
        self.date_input.setDate(QDate.currentDate())
        self.date_input.setMaximumDate(QDate.currentDate())
        self.date_input.setCalendarPopup(True)
        self.date_input.setFixedHeight(34)

        self.desc_input = QLineEdit()
        self.desc_input.setMaxLength(200)
        self.desc_input.setPlaceholderText("Description (e.g. Coles Groceries)")
        self.desc_input.setFixedHeight(34)
        self.desc_input.textChanged.connect(self.auto_predict_category)

        self.category_combo = QComboBox()
        self.category_combo.addItems(["Food", "Education", "Transport", "Shopping", "Entertainment", "Income"])
        self.category_combo.setFixedHeight(34)

        self.ai_badge = QLabel("🤖 AI Category Predictor: Active")
        self.ai_badge.setStyleSheet("color: #2563EB; font-size: 11px; font-weight: bold;")

        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("Amount ($)")
        self.amount_input.setFixedHeight(34)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #DC2626; font-size: 11px;")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save Transaction")
        save_btn.setStyleSheet("background-color: #2563EB; color: white; font-weight: bold; border: none;")
        save_btn.clicked.connect(self.validate_and_accept)

        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)

        layout.addWidget(title)
        layout.addWidget(QLabel("Date:"))
        layout.addWidget(self.date_input)
        layout.addWidget(QLabel("Description:"))
        layout.addWidget(self.desc_input)
        layout.addWidget(self.ai_badge)
        layout.addWidget(QLabel("Category:"))
        layout.addWidget(self.category_combo)
        layout.addWidget(QLabel("Amount ($):"))
        layout.addWidget(self.amount_input)
        layout.addWidget(self.error_label)
        layout.addLayout(btn_layout)

        self.setLayout(layout)

    def auto_predict_category(self, text):
        if len(text.strip()) > 2:
            predicted = str(ai_engine.predict_category(text.strip()))
            idx = self.category_combo.findText(predicted)
            if idx != -1:
                self.category_combo.setCurrentIndex(idx)
                self.ai_badge.setText(f"🤖 AI Predicted Category: {predicted}")

    def validate_and_accept(self):
        desc = self.desc_input.text().strip()
        amount_str = self.amount_input.text().strip()

        if desc == "" or amount_str == "":
            self.error_label.setText("Please fill in all fields.")
            return

        try:
            val = float(amount_str)
            if not math.isfinite(val) or not 0 < val <= 100_000_000:
                self.error_label.setText("Amount must be between $0.01 and $100,000,000.")
                return
        except Exception:
            self.error_label.setText("Enter a valid numeric amount.")
            return

        if self.date_input.date() > QDate.currentDate():
            self.error_label.setText("Future dates are not allowed.")
            return

        self.accept()

    def get_data(self):
        date_str = self.date_input.date().toString("yyyy-MM-dd")
        desc = self.desc_input.text().strip()
        category = self.category_combo.currentText()
        val = float(self.amount_input.text().strip())
        formatted_amount = f"+${val:.2f}" if category == "Income" else f"-${val:.2f}"
        return date_str, desc, category, formatted_amount, val


class home(QWidget):
    open_report_signal = pyqtSignal()
    open_calculator_signal = pyqtSignal()
    logout_signal = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data_manager = UserDataManager()
        
        self.username = "Student"
        self.hourly_wage = 26.44
        self.hours_per_shift = 6.0
        self.work_days = []
        self.total_budget = 0.0
        self.emergency_vault = 300.00
        self.selected_country = "India 🇮🇳"
        self.profile_pic_path = ""
        self.fortnight_start_date = QDate.currentDate()
        self.transactions_data = []
        self.history_data = []
        self.budget_alert_threshold = 80
        self.ai_strictness = "Standard (EWMA Balanced)"
        self.report_export_path = os.path.join(os.path.expanduser("~"), "Desktop")
        self.is_demo_mode = False
        self.is_premium = False
        self.premium_plan = ""
        self.sync_key = ""

        self.init_ui()

    def set_username(self, username):
        self.is_demo_mode = False
        self.username = username
        all_accounts = self.data_manager.load_data()
        legacy_credentials_removed = False
        for account in all_accounts.values():
            if isinstance(account, dict) and "password" in account:
                account.pop("password", None)
                legacy_credentials_removed = True
        if legacy_credentials_removed:
            self.data_manager.save_data(all_accounts)
        
        if self.username in all_accounts:
            user_info = all_accounts[self.username]
            has_configured_profile = (
                user_info.get("onboarding_completed", False) or 
                bool(user_info.get("work_days")) or 
                bool(user_info.get("transactions"))
            )

            if not has_configured_profile:
                self.launch_onboarding_wizard()
                return

            user_info["onboarding_completed"] = True
            self.hourly_wage = user_info.get("hourly_wage", 26.44)
            self.hours_per_shift = user_info.get("hours_per_shift", 6.0)
            self.work_days = user_info.get("work_days", [])
            self.emergency_vault = user_info.get("emergency_vault", 300.00)
            self.selected_country = normalize_country_name(user_info.get("selected_country", "India 🇮🇳"))
            user_info["selected_country"] = self.selected_country
            self.profile_pic_path = user_info.get("profile_pic", "")
            self.transactions_data = user_info.get("transactions", [])
            self.history_data = user_info.get("history", [])
            self.budget_alert_threshold = user_info.get("budget_alert_threshold", 80)
            self.ai_strictness = user_info.get("ai_safespend_strictness", "Standard (EWMA Balanced)")
            self.report_export_path = user_info.get("report_export_path", os.path.join(os.path.expanduser("~"), "Desktop"))
            self.is_premium = bool(user_info.get("is_premium", False))
            self.premium_plan = str(user_info.get("premium_plan", ""))
            self.sync_key = str(user_info.get("sync_key", ""))
            fn_date_str = user_info.get("fortnight_start_date", "")
            if fn_date_str:
                self.fortnight_start_date = QDate.fromString(fn_date_str, "yyyy-MM-dd")
            else:
                self.fortnight_start_date = QDate.currentDate()
            self.data_manager.save_data(all_accounts)
        else:
            self.launch_onboarding_wizard()
            return

        self.welcome_label.setText(f"Welcome back, {self.username}! 👋")
        
        idx = self.sidebar_country_combo.findText(self.selected_country)
        if idx != -1:
            self.sidebar_country_combo.setCurrentIndex(idx)
        country_short = self.selected_country.split(" ")[0]
        self.btn_currency_ref.setText(f"🔀 AUD Converter · {country_short}")
        
        resolved_name, limit_info = resolve_country_limit(self.selected_country)
        limit_label = f"{limit_info['fortnightly']:.0f}h/14d" if limit_info["fortnightly"] is not None else "visa check"
        short_name = str(resolved_name).split(" ")[0]
        self.btn_visa_ref.setText(f"⏱️ {short_name} Work · {limit_label}")

        self.update_avatar_display()
        self.update_premium_sidebar()
        self.populate_table()
        self.recalculate_totals()
        self.check_and_handle_fortnight_cycle()

    def load_demo_mode(self):
        """Populate in-memory sample student data without writing to disk."""
        today = QDate.currentDate()
        self.is_demo_mode = True
        self.username = "Demo Student"
        self.hourly_wage = 26.44
        self.hours_per_shift = 6.0
        self.work_days = [
            today.addDays(-offset).toString("yyyy-MM-dd")
            for offset in (6, 5, 3, 2, 1)
        ]
        self.emergency_vault = 450.00
        self.selected_country = "India 🇮🇳"
        self.profile_pic_path = ""
        self.fortnight_start_date = today.addDays(-6)
        self.history_data = []
        self.transactions_data = [
            [today.addDays(-6).toString("yyyy-MM-dd"), "Coles Supermarket Groceries", "Food", "-$64.20", 64.20],
            [today.addDays(-5).toString("yyyy-MM-dd"), "Metro Train & Opal Top-up", "Transport", "-$28.00", 28.00],
            [today.addDays(-4).toString("yyyy-MM-dd"), "Campus Bookstore Textbook", "Education", "-$52.50", 52.50],
            [today.addDays(-3).toString("yyyy-MM-dd"), "Tutoring Session Payout", "Income", "+$90.00", 90.00],
            [today.addDays(-2).toString("yyyy-MM-dd"), "Domino's Pizza Dinner", "Food", "-$22.00", 22.00],
            [today.addDays(-1).toString("yyyy-MM-dd"), "Spotify Student Plan", "Entertainment", "-$6.99", 6.99],
        ]

        self.welcome_label.setText("Demo Mode — Sample Student Data (not saved) 👋")
        idx = self.sidebar_country_combo.findText(self.selected_country)
        if idx != -1:
            self.sidebar_country_combo.setCurrentIndex(idx)
        country_short = normalize_country_name(self.selected_country).split(" ")[0]
        self.btn_currency_ref.setText(f"🔀 AUD Converter · {country_short}")

        resolved_name, limit_info = resolve_country_limit(self.selected_country)
        limit_label = f"{limit_info['fortnightly']:.0f}h/14d" if limit_info["fortnightly"] is not None else "visa check"
        short_name = str(resolved_name).split(" ")[0]
        self.btn_visa_ref.setText(f"⏱️ {short_name} Work · {limit_label}")

        self.update_avatar_display()
        self.populate_table()
        self.recalculate_totals()

    def generate_report_text(self, budget, transactions, cycle_label):
        total_income = sum(item[4] for item in transactions if item[2] == "Income")
        total_expenses = sum(item[4] for item in transactions if item[2] != "Income")
        net_savings = (budget + total_income) - total_expenses
        
        lines = []
        lines.append("=" * 65)
        lines.append(f"          BUDGETWISE AI — FINANCIAL STATEMENT REPORT")
        lines.append("=" * 65)
        lines.append(f"User Account       : {self.username}")
        lines.append(f"Statement Cycle    : {cycle_label}")
        lines.append(f"Generated On       : {QDate.currentDate().toString('yyyy-MM-dd')}")
        lines.append(f"Base Hourly Wage   : ${self.hourly_wage:.2f} / hr")
        lines.append(f"Shift Duration     : {self.hours_per_shift:.1f} hrs/shift")
        lines.append("-" * 65)
        lines.append(f"Accrued Work Budget: ${budget:>12.2f}")
        lines.append(f"Additional Income  : ${total_income:>12.2f}")
        lines.append(f"Total Expenditure  : ${total_expenses:>12.2f}")
        lines.append(f"Net Cycle Savings  : ${net_savings:>12.2f}")
        lines.append(f"Emergency Vault    : ${self.emergency_vault:>12.2f}")
        lines.append("=" * 65)
        lines.append(f"{'DATE':<12} | {'CATEGORY':<14} | {'AMOUNT':<10} | {'DESCRIPTION'}")
        lines.append("-" * 65)
        
        if not transactions:
            lines.append("No transactions recorded for this period.")
        else:
            for item in transactions:
                d_str = str(item[0])
                desc = str(item[1])
                cat = str(item[2])
                amt_str = str(item[3])
                lines.append(f"{d_str:<12} | {cat:<14} | {amt_str:<10} | {desc}")
                
        lines.append("=" * 65)
        lines.append("              BudgetWise AI Finance Companion © 2026")
        lines.append("=" * 65)
        return "\n".join(lines)

    def export_report_file(self, target_folder, budget, transactions, cycle_label):
        try:
            if not os.path.exists(target_folder):
                os.makedirs(target_folder, exist_ok=True)
            timestamp_str = QDate.currentDate().toString("yyyyMMdd")
            filename = f"BudgetWise_Report_{self.username}_{timestamp_str}.txt"
            full_path = os.path.join(target_folder, filename)
            
            counter = 1
            while os.path.exists(full_path):
                filename = f"BudgetWise_Report_{self.username}_{timestamp_str}_{counter}.txt"
                full_path = os.path.join(target_folder, filename)
                counter += 1
                
            content = self.generate_report_text(budget, transactions, cycle_label)
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(content)
            return full_path
        except Exception:
            return ""

    def download_current_week_report(self):
        dest_folder = QFileDialog.getExistingDirectory(self, "Select Download Folder", self.report_export_path)
        if not dest_folder:
            return
            
        today = QDate.currentDate()
        week_ago = today.addDays(-7)
        
        current_week_txs = []
        for item in self.transactions_data:
            tx_qdate = QDate.fromString(str(item[0]), "yyyy-MM-dd")
            if tx_qdate.toPyDate() >= week_ago.toPyDate():
                current_week_txs.append(item)
                
        cycle_lbl = f"Current Week ({week_ago.toString('yyyy-MM-dd')} to {today.toString('yyyy-MM-dd')})"
        saved_file = self.export_report_file(dest_folder, self.total_budget, current_week_txs, cycle_lbl)
        
        if saved_file:
            QMessageBox.information(self, "Report Downloaded", f"Current week's financial statement exported to:\n\n{saved_file}")
        else:
            QMessageBox.warning(self, "Export Failed", "Unable to save report file to selected path.")

    def check_and_handle_fortnight_cycle(self, incoming_work_days=None):
        eval_days = incoming_work_days if incoming_work_days is not None else self.work_days
        if len(eval_days) >= 15:
            sorted_dates = sorted(eval_days)
            first_14_shifts = sorted_dates[:14]
            carryover_shifts = sorted_dates[14:]

            fortnight_14_budget = 14 * self.hours_per_shift * self.hourly_wage
            total_expenses = sum(item[4] for item in self.transactions_data if item[2] != "Income")
            total_income = sum(item[4] for item in self.transactions_data if item[2] == "Income")
            rem_savings = (fortnight_14_budget + total_income) - total_expenses
            
            vault_added = max(rem_savings, 0.0)
            self.emergency_vault += vault_added

            cycle_label = f"Completed Fortnight Cycle ({self.fortnight_start_date.toString('yyyy-MM-dd')} to {QDate.currentDate().toString('yyyy-MM-dd')})"
            exported_loc = self.export_report_file(self.report_export_path, fortnight_14_budget, self.transactions_data, cycle_label)

            self.history_data = []
            self.transactions_data = []
            self.work_days = list(carryover_shifts)
            
            if carryover_shifts:
                self.fortnight_start_date = QDate.fromString(carryover_shifts[0], "yyyy-MM-dd")
            else:
                self.fortnight_start_date = QDate.currentDate()

            self.populate_table()
            self.recalculate_totals()
            self.save_state()
            
            export_msg = f"\n• Statement Exported: {exported_loc}" if exported_loc else ""
            QMessageBox.information(
                self,
                "🔄 Fortnight Cycle Completed",
                f"14-day work cycle finalized upon logging shift #15!\n\n"
                f"• Net Savings Transferred to Vault: ${vault_added:,.2f}\n"
                f"• Current Vault Balance: ${self.emergency_vault:,.2f}\n"
                f"• Financial Report Page reset for new cycle.{export_msg}\n\n"
                f"Active cycle reset with remaining active shifts: {len(self.work_days)}"
            )

    def launch_onboarding_wizard(self):
        wizard = StudentOnboardingWizard(self.username, self)
        if wizard.exec_() == QDialog.Accepted:
            profile = wizard.get_configured_profile()
            
            self.hourly_wage = profile["hourly_wage"]
            self.hours_per_shift = profile["hours_per_shift"]
            self.emergency_vault = profile["emergency_vault"]
            self.selected_country = profile["origin_country"]
            self.budget_alert_threshold = profile.get("budget_alert_threshold", 80)
            self.ai_strictness = profile.get("ai_safespend_strictness", "Standard (EWMA Balanced)")
            self.report_export_path = profile.get("report_export_path", os.path.join(os.path.expanduser("~"), "Desktop"))
            self.fortnight_start_date = QDate.currentDate()
            
            all_accounts = self.data_manager.load_data()
            curr_user = all_accounts.get(self.username, {})
            curr_user.update(profile)
            curr_user["username"] = self.username
            curr_user["fortnight_start_date"] = self.fortnight_start_date.toString("yyyy-MM-dd")
            curr_user["report_export_path"] = self.report_export_path
            curr_user["onboarding_completed"] = True
            all_accounts[self.username] = curr_user
            self.data_manager.save_data(all_accounts)

            self.set_username(self.username)

    def save_state(self):
        if self.is_demo_mode:
            return
        all_accounts = self.data_manager.load_data()
        all_accounts[self.username] = {
            "username": self.username,
            "hourly_wage": self.hourly_wage,
            "hours_per_shift": self.hours_per_shift,
            "emergency_vault": self.emergency_vault,
            "selected_country": self.selected_country,
            "profile_pic": self.profile_pic_path,
            "work_days": self.work_days,
            "transactions": self.transactions_data,
            "history": self.history_data,
            "fortnight_start_date": self.fortnight_start_date.toString("yyyy-MM-dd"),
            "budget_alert_threshold": self.budget_alert_threshold,
            "ai_safespend_strictness": self.ai_strictness,
            "report_export_path": self.report_export_path,
            "is_premium": self.is_premium,
            "premium_plan": self.premium_plan,
            "sync_key": self.sync_key,
            "onboarding_completed": True
        }
        self.data_manager.save_data(all_accounts)

    def init_ui(self):
        self.setObjectName("HomeMainWidget")
        self.setStyleSheet("QWidget#HomeMainWidget { background-color: #0F172A; }")

        root_layout = QHBoxLayout()
        root_layout.setContentsMargins(15, 15, 15, 15)
        root_layout.setSpacing(15)

        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(232)
        self.sidebar.setStyleSheet("""
            QFrame {
                background-color: #0D1424;
                border-radius: 16px;
                border: 1px solid #1E293B;
            }
            QLabel { color: #E2E8F0; background: transparent; border: none; }
            QPushButton {
                background-color: transparent;
                color: #CBD5E1;
                border: 1px solid transparent;
                border-radius: 9px;
                text-align: left;
                padding: 0 12px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #162036;
                color: #F8FAFC;
                border-color: #293855;
            }
        """)

        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(14, 20, 14, 16)
        sidebar_layout.setSpacing(6)

        sb_title = QLabel("BudgetWise AI")
        sb_title.setFont(QFont("Segoe UI", 13, QFont.Bold))
        sb_title.setStyleSheet("color: #F8FAFC; padding: 0 6px;")

        sb_sub = QLabel("WORKSPACE & TOOLS")
        sb_sub.setFont(QFont("Segoe UI", 8, QFont.Bold))
        sb_sub.setStyleSheet("color: #64748B; padding: 0 6px 8px 6px; letter-spacing: 0.6px;")

        btn_reports = QPushButton("📊  Financial Reports")
        btn_reports.setFixedHeight(38)
        btn_reports.clicked.connect(self.open_report_signal.emit)

        btn_calc = QPushButton("🧮  Calculator")
        btn_calc.setFixedHeight(38)
        btn_calc.clicked.connect(self.open_calculator_signal.emit)

        btn_calendar = QPushButton("📅  Work Calendar")
        btn_calendar.setFixedHeight(38)
        btn_calendar.clicked.connect(self.open_work_calendar_dialog)

        btn_vault = QPushButton("🛡️  Emergency Vault")
        btn_vault.setFixedHeight(38)
        btn_vault.clicked.connect(self.open_emergency_vault_dialog)

        btn_set_wage = QPushButton("💵  Set Wage && Shift")
        btn_set_wage.setFixedHeight(38)
        btn_set_wage.clicked.connect(self.open_set_wage_dialog)

        btn_upgrade = QPushButton("⭐  Upgrade Plan")
        self.btn_upgrade = btn_upgrade
        btn_upgrade.setFixedHeight(38)
        btn_upgrade.setStyleSheet("""
            QPushButton {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #D97706, stop:1 #B45309);
                color: #FFFFFF;
                border: 1px solid #F59E0B;
                border-radius: 9px;
                text-align: left;
                padding: 0 12px;
                font-weight: 700;
                margin-top: 6px;
            }
            QPushButton:hover {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #F59E0B, stop:1 #D97706);
                border-color: #FCD34D;
            }
        """)
        btn_upgrade.clicked.connect(self.open_upgrade_dialog)

        btn_reset_fn = QPushButton("🔄  Reset Fortnight")
        btn_reset_fn.setFixedHeight(38)
        btn_reset_fn.clicked.connect(lambda: self.trigger_fortnight_reset(is_auto=False))

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: #1E293B; border: none; margin: 8px 0;")

        country_label = QLabel("ORIGIN COUNTRY")
        country_label.setFont(QFont("Segoe UI", 8, QFont.Bold))
        country_label.setStyleSheet("color: #64748B; padding: 2px 4px; letter-spacing: 0.6px;")

        self.sidebar_country_combo = QComboBox()
        country_keys = list(COUNTRY_DATA.keys())
        self.sidebar_country_combo.addItems(country_keys)
        self.sidebar_country_combo.setCurrentText(self.selected_country)
        self.sidebar_country_combo.setFixedHeight(36)
        self.sidebar_country_combo.setStyleSheet("""
            QComboBox {
                background-color: #111827;
                color: #F8FAFC;
                border: 1px solid #293855;
                border-radius: 8px;
                padding: 0 10px;
                font-weight: 600;
            }
            QComboBox:hover { border-color: #38BDF8; }
        """)
        self.sidebar_country_combo.currentTextChanged.connect(self.on_country_changed)

        sidebar_layout.addWidget(sb_title)
        sidebar_layout.addWidget(sb_sub)
        sidebar_layout.addWidget(btn_reports)
        sidebar_layout.addWidget(btn_calc)
        sidebar_layout.addWidget(btn_calendar)
        sidebar_layout.addWidget(btn_vault)
        sidebar_layout.addWidget(btn_set_wage)
        sidebar_layout.addWidget(btn_reset_fn)
        sidebar_layout.addWidget(btn_upgrade)

        # Dynamically shown once the user activates Premium
        self.premium_sidebar_frame = QWidget()
        self.premium_sidebar_frame.setStyleSheet("background: transparent; border: none;")
        p_layout = QVBoxLayout(self.premium_sidebar_frame)
        p_layout.setContentsMargins(0, 4, 0, 0)
        p_layout.setSpacing(6)

        p_hdr = QLabel("PREMIUM TOOLS")
        p_hdr.setFont(QFont("Segoe UI", 8, QFont.Bold))
        p_hdr.setStyleSheet("color: #34D399; padding: 2px 4px; letter-spacing: 0.6px;")
        p_layout.addWidget(p_hdr)

        for label, handler in (
            ("💸  Daily Safe Spend", self.open_safe_spend_dialog),
            ("🔁  Subscription Radar", self.open_subscription_radar_dialog),
            ("🎯  Savings Goal", self.open_savings_goal_dialog),
            ("📊  Category Export", self.open_category_export_dialog),
        ):
            p_btn = QPushButton(label)
            p_btn.setFixedHeight(36)
            p_btn.clicked.connect(handler)
            p_layout.addWidget(p_btn)

        self.premium_sidebar_frame.hide()
        sidebar_layout.addWidget(self.premium_sidebar_frame)
        sidebar_layout.addWidget(divider)
        sidebar_layout.addWidget(country_label)
        sidebar_layout.addWidget(self.sidebar_country_combo)
        sidebar_layout.addStretch()

        btn_feedback = QPushButton("💬 Send Feedback")
        btn_feedback.setFixedHeight(34)
        btn_feedback.setToolTip("Suggest a feature or report a bug")
        btn_feedback.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #94A3B8;
                border: 1px solid #334155;
                border-radius: 6px;
                text-align: left;
                padding-left: 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1E293B;
                color: #38BDF8;
                border-color: #38BDF8;
            }
        """)
        btn_feedback.clicked.connect(
            lambda: webbrowser.open("https://github.com/specrthyahskod/BudgetWise-AI/issues/new/choose")
        )
        sidebar_layout.addWidget(btn_feedback)

        self.content_widget = QWidget()
        self.content_widget.setStyleSheet("background-color: #090E1A;")

        main_layout = QVBoxLayout(self.content_widget)
        main_layout.setContentsMargins(4, 0, 0, 0)
        main_layout.setSpacing(14)

        header_bar = QHBoxLayout()
        welcome_card = QFrame()
        welcome_card.setFixedHeight(78)
        welcome_card.setStyleSheet("""
            QFrame {
                background-color: #0D1424;
                border: 1px solid #1E293B;
                border-radius: 16px;
            }
        """)

        welcome_layout = QHBoxLayout(welcome_card)
        welcome_layout.setContentsMargins(15, 8, 15, 8)
        welcome_layout.setSpacing(12)

        self.logo_label = QLabel()
        self.logo_label.setFixedSize(45, 45)
        self.logo_label.setStyleSheet("background: transparent; border: none;")
        
        logo_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "BudgetWise_AI_logo.png")
        if os.path.exists(logo_path):
            pix = QPixmap(logo_path).scaled(45, 45, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.logo_label.setPixmap(pix)

        text_container = QVBoxLayout()
        text_container.setSpacing(2)

        self.welcome_label = QLabel(f"Welcome back, {self.username}! 👋")
        self.welcome_label.setFont(QFont("Segoe UI", 15, QFont.Bold))
        self.welcome_label.setStyleSheet("color: #F8FAFC; background: transparent; border: none;")

        self.sub_label = QLabel("Fortnightly Cycle Active")
        self.sub_label.setFont(QFont("Segoe UI", 9))
        self.sub_label.setStyleSheet("color: #94A3B8; background: transparent; border: none;")

        text_container.addWidget(self.welcome_label)
        text_container.addWidget(self.sub_label)

        self.avatar_btn = QPushButton("👤")
        self.avatar_btn.setFixedSize(42, 42)
        self.avatar_btn.setStyleSheet("""
            QPushButton {
                background-color: #334155;
                color: #F8FAFC;
                border: 2px solid #64748B;
                border-radius: 21px;
                font-size: 18px;
            }
            QPushButton:hover {
                background-color: #2563EB;
                border-color: #60A5FA;
            }
        """)
        self.avatar_btn.clicked.connect(self.show_user_menu)

        welcome_layout.addWidget(self.logo_label)
        welcome_layout.addLayout(text_container, 1)
        welcome_layout.addWidget(self.avatar_btn)
        header_bar.addWidget(welcome_card, 1)

        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(15)

        self.budget_box, self.lbl_budget_val, self.lbl_budget_sub = self.create_metric_card(
            "Accrued Budget", f"${self.total_budget:.2f}",
            f"{len(self.work_days)} / 14 days worked @ ${self.hourly_wage:.2f}/hr",
            "rgba(59, 130, 246, 0.4)", "#60A5FA"
        )
        self.expenses_box, self.lbl_expenses_val, self.lbl_expenses_sub = self.create_metric_card(
            "Fortnight Expenses", "$0.00", "0.0% of Budget",
            "rgba(239, 68, 68, 0.4)", "#F87171"
        )
        self.savings_box, self.lbl_savings_val, self.lbl_savings_sub = self.create_metric_card(
            "Remaining Balance", f"${self.total_budget:.2f}", "100.0% Remaining",
            "rgba(34, 197, 94, 0.4)", "#4ADE80"
        )

        cards_layout.addWidget(self.budget_box)
        cards_layout.addWidget(self.expenses_box)
        cards_layout.addWidget(self.savings_box)

        tools_frame = QFrame()
        tools_frame.setFixedHeight(58)
        tools_frame.setStyleSheet("""
            QFrame {
                background-color: #0D1424;
                border: 1px solid #1E293B;
                border-radius: 14px;
            }
        """)
        tools_layout = QHBoxLayout(tools_frame)
        tools_layout.setContentsMargins(16, 8, 16, 8)
        tools_layout.setSpacing(10)

        tools_title = QLabel("TOOLS")
        tools_title.setFont(QFont("Segoe UI", 8, QFont.Bold))
        tools_title.setStyleSheet("color: #64748B; letter-spacing: 0.6px; padding-right: 4px;")

        tool_btn_style = """
            QPushButton {
                background-color: #111827;
                color: #E2E8F0;
                border: 1px solid #293855;
                border-radius: 9px;
                padding: 7px 14px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #16233D;
                color: #F8FAFC;
                border-color: #38BDF8;
            }
        """

        country_short = normalize_country_name(self.selected_country).split(" ")[0]
        btn_currency = QPushButton(f"🔀 AUD Converter · {country_short}")
        self.btn_currency_ref = btn_currency
        btn_currency.setStyleSheet(tool_btn_style)
        btn_currency.clicked.connect(self.open_currency_converter)

        resolved_name, limit_info = resolve_country_limit(self.selected_country)
        limit_label = f"{limit_info['fortnightly']:.0f}h/14d" if limit_info["fortnightly"] is not None else "visa check"
        short_name = str(resolved_name).split(" ")[0]
        btn_visa = QPushButton(f"⏱️ {short_name} Work · {limit_label}")
        self.btn_visa_ref = btn_visa
        btn_visa.setStyleSheet(tool_btn_style)
        btn_visa.clicked.connect(self.open_visa_tracker)

        btn_matrix = QPushButton("🧠 Study/Work Matrix")
        btn_matrix.setStyleSheet(tool_btn_style)
        btn_matrix.clicked.connect(self.open_study_matrix)

        btn_tax = QPushButton("🏛️ Tax Calculator")
        btn_tax.setStyleSheet(tool_btn_style)
        btn_tax.clicked.connect(self.open_tax_calculator)

        tools_layout.addWidget(tools_title)
        tools_layout.addWidget(btn_currency)
        tools_layout.addWidget(btn_visa)
        tools_layout.addWidget(btn_matrix)
        tools_layout.addWidget(btn_tax)
        tools_layout.addStretch()

        table_container = QFrame()
        table_container.setStyleSheet("""
            QFrame {
                background-color: #0D1424;
                border: 1px solid #1E293B;
                border-radius: 16px;
            }
        """)
        container_layout = QVBoxLayout(table_container)
        container_layout.setContentsMargins(18, 16, 18, 18)
        container_layout.setSpacing(12)

        t_header_layout = QHBoxLayout()
        tbl_title = QLabel("💳  Fortnight Transactions")
        tbl_title.setFont(QFont("Segoe UI", 12, QFont.Bold))
        tbl_title.setStyleSheet("color: #F8FAFC;")

        self.add_btn = QPushButton("+ Add Transaction")
        self.add_btn.setFixedHeight(36)
        self.add_btn.setStyleSheet("""
            QPushButton {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #0284C7);
                color: #FFFFFF;
                font-weight: 700;
                border-radius: 9px;
                border: none;
                padding: 0 18px;
            }
            QPushButton:hover {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #0EA5E9);
            }
        """)
        self.add_btn.clicked.connect(self.open_add_transaction_dialog)

        t_header_layout.addWidget(tbl_title)
        t_header_layout.addStretch()
        t_header_layout.addWidget(self.add_btn)

        self.transactions_table = QTableWidget()
        self.transactions_table.setColumnCount(4)
        self.transactions_table.setHorizontalHeaderLabels(["DATE", "DESCRIPTION", "CATEGORY", "AMOUNT"])
        self.transactions_table.setAlternatingRowColors(True)
        self.transactions_table.setShowGrid(False)
        self.transactions_table.verticalHeader().setDefaultSectionSize(44)
        self.transactions_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.transactions_table.setEditTriggers(QTableWidget.NoEditTriggers)

        header = self.transactions_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.transactions_table.verticalHeader().setVisible(False)

        container_layout.addLayout(t_header_layout)
        container_layout.addWidget(self.transactions_table)

        main_layout.addLayout(header_bar)

        self.date_banner = QLabel(QDate.currentDate().toString("dddd, d MMMM yyyy"))
        self.date_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.date_banner.setFont(QFont("Segoe UI", 9, QFont.Bold))
        self.date_banner.setStyleSheet(
            "color: #94A3B8; background: transparent; border: none; padding: 0; margin: 0; letter-spacing: 0.4px;"
        )
        main_layout.addWidget(self.date_banner)

        main_layout.addLayout(cards_layout)
        main_layout.addWidget(tools_frame)
        main_layout.addWidget(table_container, 1)

        root_layout.addWidget(self.sidebar)
        root_layout.addWidget(self.content_widget, 1)

        self.setLayout(root_layout)
        ThemeManager.apply_dark_theme(self)

    def update_avatar_display(self):
        if self.profile_pic_path and os.path.exists(self.profile_pic_path):
            source = QPixmap(self.profile_pic_path)
            if not source.isNull():
                size = 40
                scaled = source.scaled(
                    size, size,
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
                # Center-crop to square before masking to a circle.
                x_off = max(0, (scaled.width() - size) // 2)
                y_off = max(0, (scaled.height() - size) // 2)
                cropped = scaled.copy(x_off, y_off, size, size)

                circular = QPixmap(size, size)
                circular.fill(Qt.transparent)
                painter = QPainter(circular)
                painter.setRenderHint(QPainter.Antialiasing, True)
                path = QPainterPath()
                path.addEllipse(0, 0, size, size)
                painter.setClipPath(path)
                painter.drawPixmap(0, 0, cropped)
                painter.end()

                self.avatar_btn.setText("")
                self.avatar_btn.setIcon(QIcon(circular))
                self.avatar_btn.setIconSize(QSize(size, size))
                return
        self.avatar_btn.setIcon(QIcon())
        self.avatar_btn.setText("👤")

    def show_user_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #1E293B;
                color: #F8FAFC;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 4px;
            }
            QMenu::item {
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: 600;
            }
            QMenu::item:selected {
                background-color: #2563EB;
                color: white;
            }
        """)

        action_settings = menu.addAction("⚙️ Settings")
        action_docs = menu.addAction("📁 Document Storage")
        menu.addSeparator()
        action_change_pfp = menu.addAction("📷 Change Profile Picture")
        action_change_pass = menu.addAction("🔑 Change Password")
        menu.addSeparator()
        action_logout = menu.addAction("🚪 Logout")

        selected_action = menu.exec_(self.avatar_btn.mapToGlobal(self.avatar_btn.rect().bottomLeft()))

        if selected_action == action_settings:
            self.open_settings_dialog()
        elif selected_action == action_docs:
            self.open_document_storage_dialog()
        elif selected_action == action_change_pfp:
            self.change_profile_picture()
        elif selected_action == action_change_pass:
            self.change_password()
        elif selected_action == action_logout:
            self.logout()

    def _sync_push_to_cloud(self, sync_key: str):
        from utils.sync_service import normalize_to_canonical, push_sync_snapshot
        self.sync_key = str(sync_key or "").strip()
        payload = {
            "schema": "budgetwise.sync.v1",
            "username": self.username,
            "hourly_wage": self.hourly_wage,
            "hours_per_shift": self.hours_per_shift,
            "emergency_vault": self.emergency_vault,
            "selected_country": self.selected_country,
            "work_days": self.work_days,
            "current_balance": self.total_budget,
            "transactions": normalize_to_canonical(self.transactions_data),
        }
        ok, msg = push_sync_snapshot(self.sync_key, payload)
        if ok:
            self.save_state()
        return ok, msg

    def _sync_pull_from_cloud(self, sync_key: str):
        from utils.sync_service import canonical_to_desktop_rows, pull_sync_snapshot
        self.sync_key = str(sync_key or "").strip()
        ok, data = pull_sync_snapshot(self.sync_key)
        if not ok:
            return False, str(data)
        payload = data.get("payload") or {}
        if isinstance(payload.get("transactions"), list):
            self.transactions_data = canonical_to_desktop_rows(payload["transactions"])
        if "hourly_wage" in payload:
            try:
                self.hourly_wage = float(payload["hourly_wage"])
            except (TypeError, ValueError):
                pass
        if "emergency_vault" in payload:
            try:
                self.emergency_vault = float(payload["emergency_vault"])
            except (TypeError, ValueError):
                pass
        if isinstance(payload.get("work_days"), list):
            self.work_days = payload["work_days"]
        self.populate_table()
        self.recalculate_totals()
        self.save_state()
        return True, f"Pulled {len(self.transactions_data)} transactions ({data.get('updated_at', '')})"

    def open_settings_dialog(self):
        from widgets.settings_docs import SettingsDialog
        dlg = SettingsDialog(
            budget_alert_threshold=self.budget_alert_threshold,
            ai_strictness=self.ai_strictness,
            report_export_path=self.report_export_path,
            sync_key=self.sync_key,
            on_open_documents=self.open_document_storage_dialog,
            on_sync_push=self._sync_push_to_cloud,
            on_sync_pull=self._sync_pull_from_cloud,
            parent=self,
        )
        if dlg.exec_() == QDialog.Accepted:
            vals = dlg.get_values()
            self.budget_alert_threshold = vals["budget_alert_threshold"]
            self.ai_strictness = vals["ai_safespend_strictness"]
            self.report_export_path = vals["report_export_path"]
            self.sync_key = vals.get("sync_key", self.sync_key)
            self.save_state()

    def open_document_storage_dialog(self):
        from widgets.settings_docs import DocumentStorageDialog
        DocumentStorageDialog(self.username, parent=self).exec_()

    def change_profile_picture(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select Profile Picture", "", "Image Files (*.png *.jpg *.jpeg *.bmp)"
        )
        if file_path:
            self.profile_pic_path = file_path
            self.update_avatar_display()
            self.save_state()

    def change_password(self):
        new_pass, ok = QInputDialog.getText(
            self, "Change Password", "Enter your new password:", QLineEdit.Password
        )
        new_pass = new_pass.strip()
        if ok and len(new_pass) >= 10 and len(new_pass) <= 256:
            if update_user_password(self.username, new_pass):
                QMessageBox.information(self, "Success", "Password updated successfully.")
            else:
                QMessageBox.warning(self, "Unable to update", "The account record could not be found.")
        elif ok:
            QMessageBox.warning(self, "Invalid password", "Use a password between 10 and 256 characters.")

    def logout(self):
        box = QMessageBox.question(
            self, "Logout", "Are you sure you want to log out?",
            QMessageBox.Yes | QMessageBox.No
        )
        if box == QMessageBox.Yes:
            self.save_state()
            self.logout_signal.emit()

    def create_metric_card(self, title, amount, subtitle, border_color, text_color):
        card = QFrame()
        card.setFixedHeight(130)
        card.setStyleSheet(f"""
            QFrame {{
                background-color: #0D1424;
                border: 1px solid #1E293B;
                border-top: 3px solid {text_color};
                border-radius: 14px;
            }}
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 16)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        lbl_title = QLabel(title.upper())
        lbl_title.setFont(QFont("Segoe UI", 9, QFont.Bold))
        lbl_title.setStyleSheet("color: #64748B; background: transparent; border: none; letter-spacing: 0.6px;")

        lbl_amount = QLabel(amount)
        lbl_amount.setFont(QFont("Segoe UI", 26, QFont.Bold))
        lbl_amount.setStyleSheet(f"color: {text_color}; background: transparent; border: none;")

        lbl_sub = QLabel(subtitle)
        lbl_sub.setFont(QFont("Segoe UI", 9))
        lbl_sub.setStyleSheet("color: #94A3B8; background: transparent; border: none;")

        layout.addWidget(lbl_title)
        layout.addWidget(lbl_amount)
        layout.addWidget(lbl_sub)
        return card, lbl_amount, lbl_sub

    def populate_table(self):
        self.transactions_table.setRowCount(len(self.transactions_data))
        for row_idx, item in enumerate(self.transactions_data):
            date_item = QTableWidgetItem(item[0])
            desc_item = QTableWidgetItem(item[1])
            cat_item = QTableWidgetItem(item[2])
            amount_item = QTableWidgetItem(item[3])

            amount_item.setForeground(QColor("#22C55E") if item[2] == "Income" else QColor("#EF4444"))
            self.transactions_table.setItem(row_idx, 0, date_item)
            self.transactions_table.setItem(row_idx, 1, desc_item)
            self.transactions_table.setItem(row_idx, 2, cat_item)
            self.transactions_table.setItem(row_idx, 3, amount_item)

    def recalculate_totals(self):
        total_expenses = sum(item[4] for item in self.transactions_data if item[2] != "Income")
        total_income = sum(item[4] for item in self.transactions_data if item[2] == "Income")

        self.total_budget = len(self.work_days) * self.hours_per_shift * self.hourly_wage
        effective_budget = self.total_budget + total_income
        total_savings = effective_budget - total_expenses

        expense_pct = (total_expenses / effective_budget * 100) if effective_budget > 0 else 0.0
        savings_pct = (total_savings / effective_budget * 100) if effective_budget > 0 else 0.0

        self.lbl_budget_val.setText(f"${effective_budget:,.2f}")
        self.lbl_budget_sub.setText(f"{len(self.work_days)} / 14 days worked @ ${self.hourly_wage:.2f}/hr")
        self.lbl_expenses_val.setText(f"${total_expenses:,.2f}")
        self.lbl_expenses_sub.setText(f"{expense_pct:.1f}% of Budget")
        self.lbl_savings_val.setText(f"${total_savings:,.2f}")
        self.lbl_savings_sub.setText(f"{savings_pct:.1f}% Remaining")

    def run_ai_safespend_check(self, proposed_amount):
        if not math.isfinite(float(proposed_amount)) or proposed_amount <= 0:
            return False, "Enter a valid positive transaction amount."
        total_expenses = sum(item[4] for item in self.transactions_data if item[2] != "Income")
        total_income = sum(item[4] for item in self.transactions_data if item[2] == "Income")
        effective_budget = self.total_budget + total_income
        current_savings = max(effective_budget - total_expenses, 0.0)

        alert_pct = float(self.budget_alert_threshold)
        threshold_ratio = alert_pct / 100.0

        if current_savings > 0:
            spend_ratio = proposed_amount / current_savings
            if spend_ratio >= threshold_ratio:
                pct = spend_ratio * 100.0
                warning_msg = (
                    f"⚠️ High-Impact Expense Alert!\n\n"
                    f"• Proposed Amount: ${proposed_amount:.2f}\n"
                    f"• Current Available Savings: ${current_savings:.2f}\n"
                    f"• Depletion Ratio: {pct:.1f}% of remaining balance\n\n"
                    f"This transaction exceeds your configured threshold of {alert_pct:.0f}% of available fortnight savings."
                )
                return False, warning_msg

        new_total_expenses = total_expenses + proposed_amount
        if effective_budget > 0:
            overall_spend_pct = (new_total_expenses / effective_budget) * 100.0
            if overall_spend_pct >= alert_pct:
                warning_msg = (
                    f"⚠️ Budget Threshold Exceeded!\n\n"
                    f"• Proposed Expense: ${proposed_amount:.2f}\n"
                    f"• Cumulative Spend: ${new_total_expenses:.2f} / ${effective_budget:.2f}\n"
                    f"• Budget Consumption: {overall_spend_pct:.1f}%\n\n"
                    f"This expense pushes total spending beyond your {alert_pct:.0f}% budget limit."
                )
                return False, warning_msg

        today = QDate.currentDate()
        t_current = max(min(self.fortnight_start_date.daysTo(today), 14), 1)
        t_target = 14.0

        daily_expenses_map = {}
        for item in self.transactions_data:
            if item[2] != "Income":
                tx_date = QDate.fromString(item[0], "yyyy-MM-dd")
                day_idx = max(self.fortnight_start_date.daysTo(tx_date), 1)
                daily_expenses_map[day_idx] = daily_expenses_map.get(day_idx, 0.0) + item[4]

        alpha_val = 0.35
        if "Strict" in self.ai_strictness:
            alpha_val = 0.50
        elif "Relaxed" in self.ai_strictness:
            alpha_val = 0.20

        daily_samples = [daily_expenses_map.get(d, 0.0) for d in range(1, t_current + 1)]
        v_ewma = calculate_ewma(daily_samples, alpha=alpha_val)

        time_remaining = t_target - t_current
        e_projected = new_total_expenses + (v_ewma * time_remaining)

        if e_projected > effective_budget:
            deficit = e_projected - effective_budget
            safe_daily_limit = max((effective_budget - new_total_expenses) / max(time_remaining, 1), 0.0)
            
            warning_msg = (
                f"⚠️ Overspending Alert!\n\n"
                f"• Average Daily Pace: ${v_ewma:.2f}/day\n"
                f"• Estimated Total Fortnight Spend: ${e_projected:.2f}\n"
                f"• Projected Shortfall: ${deficit:.2f}\n\n"
                f"Suggested Daily Spend Limit: ${safe_daily_limit:.2f}/day"
            )
            return False, warning_msg

        return True, ""

    def open_add_transaction_dialog(self):
        dialog = AddTransactionDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            new_entry = dialog.get_data()
            if new_entry is None:
                return

            cat = new_entry[2]
            val = new_entry[4]

            if cat != "Income":
                safe, warning_msg = self.run_ai_safespend_check(val)
                if not safe:
                    box = QMessageBox.warning(
                        self, 
                        "Smart Budget Alert", 
                        f"{warning_msg}\n\nDo you still want to log this expense?",
                        QMessageBox.Yes | QMessageBox.No
                    )
                    if box == QMessageBox.No:
                        return

            self.transactions_data.insert(0, new_entry)
            self.populate_table()
            self.recalculate_totals()
            self.save_state()

    def open_work_calendar_dialog(self):
        dlg = WorkCalendarDialog(self.work_days, self)
        if dlg.exec_() == QDialog.Accepted:
            updated_work_days = dlg.get_work_days()
            if len(updated_work_days) >= 15:
                self.check_and_handle_fortnight_cycle(incoming_work_days=updated_work_days)
            else:
                self.work_days = updated_work_days
                self.recalculate_totals()
                self.save_state()

    def open_emergency_vault_dialog(self):
        total_expenses = sum(item[4] for item in self.transactions_data if item[2] != "Income")
        total_income = sum(item[4] for item in self.transactions_data if item[2] == "Income")
        rem_savings = (self.total_budget + total_income) - total_expenses

        dlg = EmergencyFundDialog(self.emergency_vault, rem_savings, self)
        if dlg.exec_() == QDialog.Accepted:
            self.emergency_vault = dlg.get_fund()
            self.save_state()

    def open_set_wage_dialog(self):
        dlg = SetWageDialog(self.hourly_wage, self.hours_per_shift, self)
        if dlg.exec_() == QDialog.Accepted:
            self.hourly_wage, self.hours_per_shift = dlg.get_details()
            self.recalculate_totals()
            self.save_state()

    def open_study_matrix(self):
        dlg = StudyShiftMatrixDialog(len(self.work_days), self.hours_per_shift, self)
        dlg.exec_()

    def open_tax_calculator(self):
        total_hours = len(self.work_days) * self.hours_per_shift
        dlg = TaxCalculator(
            hourly_wage=self.hourly_wage,
            hours_worked_fn=total_hours,
            country_name=self.selected_country,
            parent=self
        )
        dlg.exec_()

    def update_premium_sidebar(self):
        if hasattr(self, "premium_sidebar_frame"):
            self.premium_sidebar_frame.setVisible(self.is_premium)
        if hasattr(self, "btn_upgrade"):
            if self.is_premium:
                self.btn_upgrade.setText("✓  Premium Active")
                self.btn_upgrade.setStyleSheet("""
                    QPushButton {
                        background-color: rgba(16, 185, 129, 0.14);
                        color: #34D399;
                        border: 1px solid rgba(16, 185, 129, 0.45);
                        border-radius: 9px;
                        text-align: left;
                        padding: 0 12px;
                        font-weight: 700;
                        margin-top: 6px;
                    }
                """)
            else:
                self.btn_upgrade.setText("⭐  Upgrade Plan")

    def on_premium_activated(self, plan_label: str):
        self.is_premium = True
        self.premium_plan = str(plan_label or "Premium")
        self.update_premium_sidebar()
        self.save_state()

    def open_upgrade_dialog(self):
        from widgets.premium_dialog import UpgradePlanDialog
        dlg = UpgradePlanDialog(parent=self)
        dlg.premium_activated.connect(self.on_premium_activated)
        dlg.exec_()

    def open_safe_spend_dialog(self):
        from widgets.premium_dialog import SafeSpendDialog
        SafeSpendDialog(
            total_budget=self.total_budget,
            transactions=self.transactions_data,
            fortnight_start_date=self.fortnight_start_date,
            parent=self,
        ).exec_()

    def open_subscription_radar_dialog(self):
        from widgets.premium_dialog import SubscriptionRadarDialog
        SubscriptionRadarDialog(transactions=self.transactions_data, parent=self).exec_()

    def open_savings_goal_dialog(self):
        from widgets.premium_dialog import SavingsGoalDialog
        SavingsGoalDialog(
            total_budget=self.total_budget,
            transactions=self.transactions_data,
            hourly_wage=self.hourly_wage,
            hours_per_shift=self.hours_per_shift,
            emergency_vault=self.emergency_vault,
            fortnight_start_date=self.fortnight_start_date,
            parent=self,
        ).exec_()

    def open_category_export_dialog(self):
        from widgets.premium_dialog import CategoryExportDialog
        CategoryExportDialog(transactions=self.transactions_data, parent=self).exec_()

    def open_currency_converter(self):
        dlg = CurrencyConverterDialog(self.selected_country, self)
        dlg.exec_()

    def open_visa_tracker(self):
        total_hours = len(self.work_days) * self.hours_per_shift
        dlg = VisaWorkTrackerDialog(
            hourly_wage=self.hourly_wage,
            hours_worked=total_hours,
            country_name=self.selected_country,
            parent=self
        )
        dlg.exec_()

    def on_country_changed(self, text):
        self.selected_country = normalize_country_name(text)
        country_short = self.selected_country.split(" ")[0]
        self.btn_currency_ref.setText(f"🔀 AUD Converter · {country_short}")

        resolved_name, limit_info = resolve_country_limit(self.selected_country)
        limit_label = f"{limit_info['fortnightly']:.0f}h/14d" if limit_info["fortnightly"] is not None else "visa check"
        short_name = str(resolved_name).split(" ")[0]
        self.btn_visa_ref.setText(f"⏱️ {short_name} Work · {limit_label}")
        self.save_state()

    def trigger_fortnight_reset(self, is_auto=False):
        total_expenses = sum(item[4] for item in self.transactions_data if item[2] != "Income")
        total_income = sum(item[4] for item in self.transactions_data if item[2] == "Income")
        rem_savings = (self.total_budget + total_income) - total_expenses

        if rem_savings > 0:
            self.emergency_vault += rem_savings

        cycle_label = f"Fortnight Reset ({self.fortnight_start_date.toString('yyyy-MM-dd')} to {QDate.currentDate().toString('yyyy-MM-dd')})"
        self.export_report_file(self.report_export_path, self.total_budget, self.transactions_data, cycle_label)

        self.history_data = []
        self.transactions_data = []
        self.work_days = []
        self.total_budget = 0.0
        self.fortnight_start_date = QDate.currentDate()
        self.populate_table()
        self.recalculate_totals()
        self.save_state()

    def get_report_data(self):
        all_transactions = self.history_data + self.transactions_data
        return self.total_budget, all_transactions
