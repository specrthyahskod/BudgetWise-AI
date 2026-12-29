"""BudgetWise AI — Premium Feature Dialogs, Upgrade Prompt & Web Checkout Connector."""

from __future__ import annotations

import csv
import hashlib
import hmac
import json
import os
import re
import sys
import urllib.error
import urllib.request
import webbrowser
from collections import defaultdict
from pathlib import Path

from PyQt5.QtCore import Qt, QDate, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

RECURRING_KEYWORDS = (
    "spotify", "netflix", "prime", "disney", "stan", "binge", "apple music",
    "youtube", "icloud", "google one", "adobe", "notion", "grammarly",
    "gym", "fitness", "f45", "rent", "internet", "wifi", "phone", "mobile",
    "subscription", "membership", "xbox", "playstation", "chegg", "quizlet",
)

BMC_URL = "https://buymeacoffee.com/lunarlord74"
BMC_YEARLY_URL = "https://buymeacoffee.com/lunarlord74/e/618475"
BMC_LIFETIME_URL = "https://buymeacoffee.com/lunarlord74/e/618635"

PREMIUM_FEATURE_NAMES = (
    "Daily Safe Spend",
    "Subscription Radar",
    "Savings Goal",
    "Category Export",
)

DIALOG_STYLE = """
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
        border-radius: 8px;
        padding: 8px 10px;
    }
    QLineEdit:focus { border: 1px solid #38BDF8; }
"""


DEFAULT_PLANS_URL = "https://budgetwiseai.site.je/plans/index.html"


def resolve_plans_url() -> str:
    """Return configured web checkout URL, defaulting to budgetwiseai.site.je/plans/index.html."""
    configured = os.environ.get("BUDGETWISE_PLANS_URL", "").strip()
    return configured or DEFAULT_PLANS_URL


def resolve_payment_api_base() -> str:
    """Return the backend API base URL used for promo redemption and session checks."""
    return os.environ.get("BUDGETWISE_PAYMENT_API", "https://budgetwise-payment-server.onrender.com").rstrip("/")


# SHA-256 digest of the single-use owner redeem code (plaintext is never stored here).
ONE_TIME_REDEEM_HASHES = {
    "2fa8b084163cf2418c5ab208432563de0d0d2e4a2e2c0343b22b10f61249f5df": "Lifetime Owner Access",
}


def verify_redeem_code(code: str, already_redeemed: set[str] | None = None) -> tuple[bool, str, str]:
    """Validate a one-time redeem code by SHA-256 digest.

    Returns (is_valid, plan_label_or_error, code_digest).
    """
    normalized = str(code or "").strip().upper()
    if not re.fullmatch(r"BW-[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{4}", normalized):
        return False, "", ""
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    used = already_redeemed or set()
    if digest in used:
        return False, "This redeem code has already been used.", digest
    for expected_hash, label in ONE_TIME_REDEEM_HASHES.items():
        if hmac.compare_digest(digest, expected_hash):
            return True, label, digest
    return False, "Invalid redeem code.", digest


def _csv_safe(value):
    """Neutralize spreadsheet formula injection in exported CSV cells."""
    text = str(value if value is not None else "")
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _get_anonymous_client_id() -> str:
    """Derive a stable anonymous hash for promo deduplication."""
    import platform
    raw = f"{platform.node()}:{os.path.expanduser('~')}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def redeem_promo_online(code: str, timeout: float = 5.0) -> tuple[bool, str]:
    """Redeem a limited-seat promo code (e.g. NEW2027, first 500 users) via the server."""
    normalized = str(code or "").strip().upper()
    if not normalized or len(normalized) > 64:
        return False, "Enter a valid promo code."

    url = f"{resolve_payment_api_base()}/api/redeem-code"
    payload = json.dumps({"code": normalized, "client_id": _get_anonymous_client_id()}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("status") == "SUCCESS":
                return True, str(data.get("plan") or "Premium Student")
            return False, str(data.get("message") or "Could not redeem promo code.")
    except urllib.error.HTTPError as err:
        try:
            body = json.loads(err.read().decode("utf-8"))
            return False, str(body.get("message") or "Invalid or expired promo code.")
        except Exception:
            return False, "Invalid or expired promo code."
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return False, "Promo verification server is unreachable. Check your connection or BUDGETWISE_PAYMENT_API."


def verify_checkout_session(session_id: str, timeout: float = 5.0) -> tuple[bool, str]:
    """Verify a Stripe Checkout session ID with the configured payment server."""
    session_id = str(session_id or "").strip()
    if not re.fullmatch(r"cs_(test|live)_[A-Za-z0-9_]+", session_id):
        return False, "Enter a valid Stripe checkout session ID (starts with cs_test_ or cs_live_)."

    url = f"{resolve_payment_api_base()}/api/checkout-session/{session_id}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return False, "Could not verify that checkout session."
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return False, "Payment verification server is unreachable. Start the server (npm start) or check BUDGETWISE_PAYMENT_API."

    if str(data.get("payment_status", "")).lower() != "paid":
        return False, "That checkout session is not marked as paid yet."

    plan_label = str(data.get("plan") or "Premium")
    return True, plan_label


def _compute_cycle_metrics(total_budget: float, transactions: list, fortnight_start_date: QDate):
    income = sum(float(i[4]) for i in transactions if len(i) > 4 and i[2] == "Income")
    expenses = sum(float(i[4]) for i in transactions if len(i) > 4 and i[2] != "Income")
    remaining = (float(total_budget) + income) - expenses
    days_elapsed = max(0, fortnight_start_date.daysTo(QDate.currentDate()))
    days_left = max(1, 14 - min(days_elapsed, 13))
    return income, expenses, remaining, days_left


class UpgradePlanDialog(QDialog):
    """Minimal upgrade dialog listing Premium feature names, checkout link, and license activation."""

    premium_activated = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Upgrade to BudgetWise AI Premium")
        self.setFixedWidth(440)
        self.setStyleSheet(DIALOG_STYLE)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        title = QLabel("⭐  Upgrade Plan")
        title.setFont(QFont("Segoe UI", 16, QFont.Bold))
        layout.addWidget(title)

        price = QLabel("Premium Student: <b>$1.99 USD/yr</b>  ·  Lifetime: <b>$5 USD once</b>")
        price.setStyleSheet("color: #34D399; font-size: 12px;")
        layout.addWidget(price)

        card = QFrame()
        card.setStyleSheet("QFrame { background-color: #0D1424; border: 1px solid #1E293B; border-radius: 12px; }")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 14, 16, 14)
        card_layout.setSpacing(9)

        for name in PREMIUM_FEATURE_NAMES:
            row = QLabel(f"✓  {name}")
            row.setFont(QFont("Segoe UI", 11, QFont.Bold))
            row.setStyleSheet("color: #E2E8F0;")
            card_layout.addWidget(row)

        layout.addWidget(card)

        btn_web = QPushButton("Upgrade via Buy Me a Coffee — $1.99/yr →")
        btn_web.setFixedHeight(40)
        btn_web.setStyleSheet(
            "QPushButton { background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #2563EB,stop:1 #10B981);"
            "color: #FFFFFF; border: none; border-radius: 9px; font-weight: 700; font-size: 13px; }"
            "QPushButton:hover { background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #3B82F6,stop:1 #34D399); }"
        )
        btn_web.clicked.connect(lambda: webbrowser.open(BMC_YEARLY_URL))
        layout.addWidget(btn_web)

        btn_bmc = QPushButton("☕  Lifetime Supporter — $5 once")
        btn_bmc.setFixedHeight(36)
        btn_bmc.setStyleSheet(
            "QPushButton { background-color: #FFDD00; color: #090E1A; border: none;"
            "border-radius: 9px; font-weight: 800; }"
            "QPushButton:hover { background-color: #FDE047; }"
        )
        btn_bmc.clicked.connect(lambda: webbrowser.open(BMC_LIFETIME_URL))
        layout.addWidget(btn_bmc)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #1E293B; border: none; margin: 4px 0;")
        layout.addWidget(sep)

        act_lbl = QLabel("Have a promo or redeem code from Buy Me a Coffee?")
        act_lbl.setStyleSheet("color: #94A3B8; font-size: 11px;")
        layout.addWidget(act_lbl)

        act_row = QHBoxLayout()
        self.session_input = QLineEdit()
        self.session_input.setPlaceholderText("NEW2027  or  BW-XXXX-XXXX-XXXX")
        btn_activate = QPushButton("Activate")
        btn_activate.setFixedHeight(36)
        btn_activate.setStyleSheet(
            "QPushButton { background-color: #1E293B; color: #38BDF8; border: 1px solid #38BDF8;"
            "border-radius: 8px; padding: 0 14px; font-weight: 700; }"
        )
        btn_activate.clicked.connect(self._on_activate)
        act_row.addWidget(self.session_input, 1)
        act_row.addWidget(btn_activate)
        layout.addLayout(act_row)

        self.status_lbl = QLabel("")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setStyleSheet("color: #FCA5A5; font-size: 11px;")
        layout.addWidget(self.status_lbl)

    def _on_activate(self):
        raw = self.session_input.text().strip()
        if raw.upper().startswith("BW-"):
            from utils.user_data_manager import UserDataManager
            dm = UserDataManager()
            all_accounts = dm.load_data()
            used = set(all_accounts.get("_redeemed_codes", []))
            ok, message, digest = verify_redeem_code(raw, used)
            if not ok:
                self.status_lbl.setStyleSheet("color: #FCA5A5; font-size: 11px;")
                self.status_lbl.setText(message or "Invalid redeem code.")
                return
            used.add(digest)
            all_accounts["_redeemed_codes"] = sorted(used)
            dm.save_data(all_accounts)
            self.status_lbl.setStyleSheet("color: #34D399; font-size: 11px;")
            self.status_lbl.setText(f"Activated: {message}")
            self.premium_activated.emit(message)
            self.accept()
            return

        if raw.startswith("cs_"):
            ok, message = verify_checkout_session(raw)
        else:
            ok, message = redeem_promo_online(raw)
        if not ok:
            self.status_lbl.setStyleSheet("color: #FCA5A5; font-size: 11px;")
            self.status_lbl.setText(message)
            return
        self.status_lbl.setStyleSheet("color: #34D399; font-size: 11px;")
        self.status_lbl.setText(f"Activated: {message}")
        self.premium_activated.emit(message)
        self.accept()


class SafeSpendDialog(QDialog):
    """Standalone Daily Safe Spend calculator and simulator."""

    def __init__(self, *, total_budget: float, transactions: list, fortnight_start_date: QDate, parent=None):
        super().__init__(parent)
        _, _, self.remaining_balance, self.days_left = _compute_cycle_metrics(
            total_budget, transactions, fortnight_start_date
        )
        self.setWindowTitle("Daily Safe Spend")
        self.setFixedWidth(460)
        self.setStyleSheet(DIALOG_STYLE)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)

        safe_daily = max(0.0, self.remaining_balance / self.days_left)
        color = "#10B981" if safe_daily >= 25 else ("#F59E0B" if safe_daily >= 10 else "#EF4444")
        status = "Comfortable" if safe_daily >= 25 else ("Tight" if safe_daily >= 10 else "Critical")

        title = QLabel("💸  Daily Safe Spend")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        big = QLabel(f"${safe_daily:,.2f} / day")
        big.setFont(QFont("Segoe UI", 28, QFont.Bold))
        big.setStyleSheet(f"color: {color};")

        info = QLabel(
            f"Status: <b>{status}</b>  ·  Remaining: <b>${self.remaining_balance:,.2f}</b>  ·  "
            f"Days left: <b>{self.days_left}</b>"
        )
        info.setStyleSheet("color: #CBD5E1; font-size: 12px;")

        sim_row = QHBoxLayout()
        self.sim_input = QLineEdit()
        self.sim_input.setPlaceholderText("If I spend today ($) e.g. 35.00")
        btn_sim = QPushButton("Simulate")
        btn_sim.setFixedHeight(36)
        btn_sim.setStyleSheet(
            "background-color: #1E293B; color: #38BDF8; border: 1px solid #38BDF8;"
            "border-radius: 8px; padding: 0 16px; font-weight: 700;"
        )
        btn_sim.clicked.connect(self._simulate)
        sim_row.addWidget(self.sim_input, 1)
        sim_row.addWidget(btn_sim)

        self.sim_result = QLabel("Enter any purchase amount to preview your new daily limit.")
        self.sim_result.setWordWrap(True)
        self.sim_result.setStyleSheet(
            "background-color: #0D1424; border: 1px solid #1E293B; border-radius: 10px; padding: 12px; color: #94A3B8;"
        )

        layout.addWidget(title)
        layout.addWidget(big)
        layout.addWidget(info)
        layout.addLayout(sim_row)
        layout.addWidget(self.sim_result)

    def _simulate(self):
        try:
            amt = float(self.sim_input.text().strip().replace("$", "").replace(",", ""))
            if amt < 0:
                raise ValueError
        except ValueError:
            self.sim_result.setText("Enter a valid non-negative dollar amount (e.g. 25.00).")
            return
        after = self.remaining_balance - amt
        new_daily = max(0.0, after / self.days_left)
        if after < 0:
            self.sim_result.setText(f"⚠️ Spending ${amt:,.2f} pushes your cycle balance to -${abs(after):,.2f}.")
        else:
            self.sim_result.setText(
                f"After spending ${amt:,.2f}, you have ${after:,.2f} left — ${new_daily:,.2f}/day for {self.days_left} day(s)."
            )


class SubscriptionRadarDialog(QDialog):
    """Standalone recurring-expense & subscription leak detector."""

    def __init__(self, *, transactions: list, parent=None):
        super().__init__(parent)
        self.transactions = list(transactions or [])
        self.setWindowTitle("Subscription Radar")
        self.setFixedWidth(480)
        self.setStyleSheet(DIALOG_STYLE)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(10)

        found = []
        for item in self.transactions:
            if len(item) <= 4 or item[2] == "Income":
                continue
            desc = str(item[1])
            if any(kw in desc.lower() for kw in RECURRING_KEYWORDS):
                found.append((desc, float(item[4])))

        title = QLabel(f"🔁  Subscription Radar ({len(found)} found)")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        layout.addWidget(title)

        if not found:
            empty = QLabel(
                "No recurring-style expenses detected in this cycle.\n"
                "Spotify, Netflix, Gym, Rent, and Phone plans are flagged automatically."
            )
            empty.setWordWrap(True)
            empty.setStyleSheet("color: #94A3B8; background-color: #0D1424; border: 1px solid #1E293B; border-radius: 10px; padding: 14px;")
            layout.addWidget(empty)
        else:
            est_annual = 0.0
            for desc, amt in found[:8]:
                yearly = amt * 12.0
                est_annual += yearly
                row = QLabel(f"<b>{desc}</b>  —  ${amt:,.2f}  <span style='color:#F59E0B;'>(~${yearly:,.0f}/yr if monthly)</span>")
                row.setStyleSheet("background-color: #0D1424; border: 1px solid #1E293B; border-radius: 8px; padding: 10px 12px;")
                layout.addWidget(row)
            total_lbl = QLabel(f"Estimated annual total if monthly: <b>${est_annual:,.2f}/yr</b>")
            total_lbl.setStyleSheet("color: #38BDF8; margin-top: 4px;")
            layout.addWidget(total_lbl)


class SavingsGoalDialog(QDialog):
    """Standalone savings goal progress & shifts-needed planner."""

    def __init__(
        self,
        *,
        total_budget: float,
        transactions: list,
        hourly_wage: float,
        hours_per_shift: float,
        emergency_vault: float,
        fortnight_start_date: QDate,
        parent=None,
    ):
        super().__init__(parent)
        _, _, self.remaining_balance, _ = _compute_cycle_metrics(
            total_budget, transactions, fortnight_start_date
        )
        self.hourly_wage = max(float(hourly_wage), 0.0)
        self.hours_per_shift = max(float(hours_per_shift), 0.0)
        self.emergency_vault = max(float(emergency_vault), 0.0)

        self.setWindowTitle("Savings Goal")
        self.setFixedWidth(480)
        self.setStyleSheet(DIALOG_STYLE)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)

        title = QLabel("🎯  Savings Goal")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        layout.addWidget(title)

        form = QHBoxLayout()
        self.goal_name = QLineEdit("Flight Home")
        self.goal_amount = QLineEdit("900")
        self.goal_amount.setFixedWidth(120)
        btn_calc = QPushButton("Calculate")
        btn_calc.setFixedHeight(36)
        btn_calc.setStyleSheet(
            "background-color: #1E293B; color: #34D399; border: 1px solid #10B981;"
            "border-radius: 8px; padding: 0 14px; font-weight: 700;"
        )
        btn_calc.clicked.connect(self._update_goal)
        form.addWidget(self.goal_name, 1)
        form.addWidget(self.goal_amount)
        form.addWidget(btn_calc)
        layout.addLayout(form)

        self.goal_bar = QProgressBar()
        self.goal_bar.setRange(0, 100)
        self.goal_bar.setFixedHeight(18)
        self.goal_bar.setStyleSheet(
            "QProgressBar { background-color: #0D1424; border: 1px solid #1E293B; border-radius: 9px; text-align: center; color: #F8FAFC; font-weight: 700; }"
            "QProgressBar::chunk { background-color: #10B981; border-radius: 8px; }"
        )
        self.goal_summary = QLabel("")
        self.goal_summary.setWordWrap(True)
        self.goal_summary.setStyleSheet("background-color: #0D1424; border: 1px solid #1E293B; border-radius: 10px; padding: 14px; color: #E2E8F0;")

        layout.addWidget(self.goal_bar)
        layout.addWidget(self.goal_summary)
        self._update_goal()

    def _update_goal(self):
        try:
            target = float(self.goal_amount.text().strip().replace("$", "").replace(",", ""))
            if target <= 0:
                raise ValueError
        except ValueError:
            self.goal_summary.setText("Enter a positive goal amount (e.g. 900).")
            return
        name = self.goal_name.text().strip() or "Savings Goal"
        available = self.emergency_vault + max(0.0, self.remaining_balance)
        pct = min(100, int((available / target) * 100))
        shortfall = max(0.0, target - available)
        shift_pay = self.hourly_wage * self.hours_per_shift
        shifts_text = (
            f" (~<b>{shortfall / shift_pay:.1f} shift(s)</b> at ${self.hourly_wage:.2f}/hr × {self.hours_per_shift:.1f}h)"
            if shift_pay > 0 and shortfall > 0
            else ""
        )
        self.goal_bar.setValue(pct)
        if shortfall == 0:
            self.goal_summary.setText(f"✅ Enough saved (${available:,.2f}) to cover <b>{name}</b> (${target:,.2f})!")
        else:
            self.goal_summary.setText(
                f"Progress toward <b>{name}</b>: ${available:,.2f} / ${target:,.2f} ({pct}%)\n"
                f"Remaining needed: <b>${shortfall:,.2f}</b>{shifts_text}"
            )


class CategoryExportDialog(QDialog):
    """Standalone category spending breakdown and CSV exporter."""

    def __init__(self, *, transactions: list, parent=None):
        super().__init__(parent)
        self.transactions = list(transactions or [])
        self.setWindowTitle("Category Export")
        self.setFixedWidth(460)
        self.setStyleSheet(DIALOG_STYLE)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(10)

        title = QLabel("📊  Category Export")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        layout.addWidget(title)

        totals = defaultdict(float)
        for item in self.transactions:
            if len(item) > 4 and item[2] != "Income":
                totals[str(item[2])] += float(item[4])

        if not totals:
            lbl = QLabel("No expenses logged in this cycle yet.")
            lbl.setStyleSheet("color: #94A3B8;")
            layout.addWidget(lbl)
        else:
            grand = sum(totals.values()) or 1.0
            for cat, amt in sorted(totals.items(), key=lambda kv: kv[1], reverse=True):
                pct = (amt / grand) * 100.0
                row = QLabel(f"<b>{cat}</b>  —  ${amt:,.2f}  <span style='color:#38BDF8;'>({pct:.1f}%)</span>")
                row.setStyleSheet("background-color: #0D1424; border: 1px solid #1E293B; border-radius: 8px; padding: 8px 12px;")
                layout.addWidget(row)

        btn_export = QPushButton("📄  Export Current Cycle to CSV")
        btn_export.setFixedHeight(38)
        btn_export.setStyleSheet("background-color: #1E293B; color: #F8FAFC; border: 1px solid #334155; border-radius: 8px; font-weight: 700; margin-top: 6px;")
        btn_export.clicked.connect(self._export_csv)
        layout.addWidget(btn_export)

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Transactions CSV", "budgetwise_cycle.csv", "CSV Files (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["Date", "Description", "Category", "Formatted", "Amount"])
            for item in self.transactions:
                writer.writerow([_csv_safe(col) for col in item[:5]])
        QMessageBox.information(self, "Export Complete", f"Saved CSV to:\n{path}")
