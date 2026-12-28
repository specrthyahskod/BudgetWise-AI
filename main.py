import os
import sys
import re
import threading
from html import escape
from datetime import datetime

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QStackedWidget, QTextEdit, QLineEdit, QPushButton, QFrame, QMessageBox,
    QProgressDialog, QSystemTrayIcon, QMenu, QAction
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject
import webbrowser
from PyQt5.QtGui import QFont, QPixmap, QBrush, QPalette, QColor, QIcon

from pages.login import Login
from pages.home import home
from pages.remember_pass import remember_pass
from pages.signup import Signup
from pages.reports import FinancialReportPage
from pages.calculator import CalculatorPage

try:
    import session_manager
except ImportError:
    session_manager = None


def get_resource_path(relative_path: str) -> str:
    """Resolves asset paths for local development and PyInstaller onefile bundles."""
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


class AffordabilityChatPanel(QWidget):
    def __init__(self, app_reference):
        super().__init__()
        self.app = app_reference
        self.worker = None
        self.setFixedWidth(420)
        self.setStyleSheet("""
            QWidget {
                background-color: #0F172A;
                color: #F8FAFC;
                font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
            }
            QTextEdit#ChatTranscript {
                background-color: #090D16;
                border: 1px solid #1E293B;
                border-radius: 12px;
                padding: 12px;
                font-size: 13px;
                color: #F1F5F9;
            }
            QLineEdit#QueryInput {
                background-color: #1E293B;
                border: 1.5px solid #334155;
                border-radius: 20px;
                padding: 10px 16px;
                color: #FFFFFF;
                font-size: 13px;
            }
            QLineEdit#QueryInput:focus {
                border: 1.5px solid #38BDF8;
                background-color: #162032;
            }
            QPushButton#SendBtn {
                background-color: #0284C7;
                color: #FFFFFF;
                font-weight: 600;
                font-size: 13px;
                border: none;
                border-radius: 18px;
                padding: 8px 18px;
            }
            QPushButton#SendBtn:hover {
                background-color: #0369A1;
            }
            QPushButton#SendBtn:disabled {
                background-color: #334155;
                color: #64748B;
            }
            QPushButton#CloseBtn {
                background-color: transparent;
                color: #64748B;
                font-size: 16px;
                font-weight: bold;
                border: none;
                border-radius: 14px;
            }
            QPushButton#CloseBtn:hover {
                color: #F8FAFC;
                background-color: #1E293B;
            }
            QPushButton#SuggestionChip {
                background-color: #1E293B;
                color: #94A3B8;
                font-size: 11px;
                border: 1px solid #334155;
                border-radius: 12px;
                padding: 4px 10px;
            }
            QPushButton#SuggestionChip:hover {
                background-color: #334155;
                color: #38BDF8;
                border-color: #38BDF8;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(10)

        # Header Bar
        header = QHBoxLayout()
        
        # Avatar (Cute Mascot if exists, robot emoji fallback)
        avatar_path = get_resource_path(os.path.join("assets", "finola_avatar.png"))
        if os.path.exists(avatar_path):
            avatar_lbl = QLabel()
            pixmap = QPixmap(avatar_path).scaled(32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            avatar_lbl.setPixmap(pixmap)
            header.addWidget(avatar_lbl)
        else:
            icon_lbl = QLabel("🤖")
            icon_lbl.setFont(QFont("Segoe UI", 16))
            header.addWidget(icon_lbl)
        
        title_box = QVBoxLayout()
        title = QLabel("Finola AI")
        title.setFont(QFont("Segoe UI", 12, QFont.Bold))
        title.setStyleSheet("color: #F8FAFC; margin: 0;")
        
        subtitle = QLabel("Local spending estimates from your recorded budget")
        subtitle.setFont(QFont("Segoe UI", 8))
        subtitle.setStyleSheet("color: #38BDF8; margin: 0;")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        
        close_btn = QPushButton("✕")
        close_btn.setObjectName("CloseBtn")
        close_btn.setFixedSize(28, 28)
        close_btn.clicked.connect(self.hide)

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(close_btn)
        main_layout.addLayout(header)

        # Quick Question Suggestion Chips
        chips_layout = QHBoxLayout()
        chips_layout.setSpacing(6)
        chips = [
            ("iPad $400", "Can I buy an iPad for $400 AUD?"),
            ("Groceries $120", "Can I spend $120 on groceries?"),
            ("Headphones $180", "Can I buy headphones for $180 AUD?"),
        ]
        for label, text in chips:
            chip_btn = QPushButton(label)
            chip_btn.setObjectName("SuggestionChip")
            chip_btn.clicked.connect(lambda _, q=text: self.submit_quick_query(q))
            chips_layout.addWidget(chip_btn)
        main_layout.addLayout(chips_layout)

        # Transcript Area
        self.chat_history = QTextEdit()
        self.chat_history.setObjectName("ChatTranscript")
        self.chat_history.setReadOnly(True)
        self.display_welcome_banner()
        main_layout.addWidget(self.chat_history, 1)

        # Bottom Input Field
        input_box = QHBoxLayout()
        input_box.setSpacing(8)
        self.input_field = QLineEdit()
        self.input_field.setObjectName("QueryInput")
        self.input_field.setPlaceholderText("Ask Finola e.g. 'Can I buy an iPad for $400?'...")
        self.input_field.returnPressed.connect(self.process_query)

        self.send_btn = QPushButton("Ask")
        self.send_btn.setObjectName("SendBtn")
        self.send_btn.clicked.connect(self.process_query)

        input_box.addWidget(self.input_field, 1)
        input_box.addWidget(self.send_btn)
        main_layout.addLayout(input_box)

    def display_welcome_banner(self):
        self.chat_history.setHtml("""
        <div style='background-color: #131B2E; border: 1px solid #1E293B; border-radius: 8px; padding: 12px; margin-bottom: 8px;'>
            <div style='color: #38BDF8; font-weight: bold; font-size: 12px; margin-bottom: 4px;'>🧮 Local Spending Estimate</div>
            <div style='color: #94A3B8; font-size: 11px; line-height: 1.45;'>
                I compare a purchase with your recorded balance and transactions on this device.
                <br>&bull; Results are estimates based only on entries you have logged.
                <br>&bull; Visa rules, OCR and automatic support reporting are not available here.
            </div>
        </div>
        """)

    def submit_quick_query(self, query: str):
        self.input_field.setText(query)
        self.process_query()

    def process_query(self):
        query = self.input_field.text().strip()
        if not query:
            return
        if len(query) > 500:
            self.chat_history.append("<div style='color:#FCA5A5'>Please keep the question under 500 characters.</div>")
            return

        # Render user message bubble
        user_bubble = f"""
        <div style='display: flex; justify-content: flex-end; margin: 8px 0;'>
            <div style='background-color: #0284C7; color: #FFFFFF; padding: 8px 14px; border-radius: 14px 14px 2px 14px; font-size: 12px; max-width: 85%;'>
                <b>You:</b> {escape(query)}
            </div>
        </div>
        """
        self.chat_history.append(user_bubble)
        self.input_field.clear()
        explicit_amounts = re.findall(r"\$\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)|\b(\d+(?:,\d{3})*(?:\.\d{1,2})?)\s*(?:AUD|dollars?|bucks)\b", query, re.IGNORECASE)
        amounts = [next(part for part in match if part) for match in explicit_amounts]
        if not amounts:
            plain = re.fullmatch(r"\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)\s*", query)
            amounts = [plain.group(1)] if plain else []
        if len(amounts) != 1:
            message = "Receipt OCR is not available in this build." if "ocr" in query.lower() else "Add one unambiguous price (for example $450 AUD) so I can estimate it."
            self.chat_history.append(f"<div style='color:#FCA5A5'>{escape(message)}</div>")
            return

        cost = float(amounts[0].replace(",", ""))
        if not 0 < cost <= 100_000_000:
            self.chat_history.append("<div style='color:#FCA5A5'>Enter a purchase amount from $0.01 to $100,000,000.</div>")
            return

        home = self.app.home_page
        current_entries = list(getattr(home, "transactions_data", []))
        parsed_rows = []
        income = 0.0
        expenses = 0.0
        for item in current_entries:
            if len(item) <= 4:
                continue
            try:
                amount = float(item[4])
            except (TypeError, ValueError):
                continue
            if item[2] == "Income":
                income += amount
            else:
                expenses += amount
                try:
                    parsed_date = datetime.strptime(str(item[0]), "%Y-%m-%d")
                    parsed_rows.append({"date": parsed_date, "amount": amount})
                except ValueError:
                    continue
        current_balance = float(getattr(home, "total_budget", 0.0)) + income - expenses

        import pandas as pd
        from models.affordability_analyser import AffordabilityAnalytics

        history = pd.DataFrame(parsed_rows, columns=["date", "amount"])
        item_name = re.sub(r"\$?\s*\d+(?:,\d{3})*(?:\.\d{1,2})?", "", query).strip(" ?.,")[:120] or "Purchase"
        report = AffordabilityAnalytics(current_balance=current_balance).evaluate(item_name, cost, history)
        color = "#10B981" if "AFFORDABLE" in report["verdict"] or "CAPITAL APPROVED" in report["verdict"] else ("#EF4444" if "INSUFFICIENT" in report["verdict"] else "#F59E0B")
        work_line = f"• Work hours: {report['work_hours']:.1f} at a verified take-home rate\n" if report["work_hours"] is not None else "• Work hours not estimated; no take-home wage was provided.\n"
        assistant_card = f"""
        <div style='background-color:#131D31;border-left:4px solid {color};padding:12px;margin:8px 0;border-radius:8px'>
          <b style='color:{color}'>{escape(str(report['verdict']))}</b>
          <div style='color:#E2E8F0;margin-top:8px'>{escape(str(report['explanation']))}</div>
          <div style='color:#94A3B8;margin-top:8px'>{escape(str(report['horizon']))}<br>{escape(str(report['detail_metric']))}<br>{work_line}Estimates use recorded entries only and are not financial advice.</div>
        </div>"""
        self.chat_history.append(assistant_card)

class _UpdateSignals(QObject):
    update_available = pyqtSignal(dict)
    download_progress = pyqtSignal(int)
    download_finished = pyqtSignal(str)
    download_failed = pyqtSignal(str)


class BudgetWiseApp(QWidget):
    def __init__(self):
        super().__init__()
        self.afford_btn = None
        self.reset_service_thread = None
        self._update_progress_dlg = None
        self._latest_update_info = None
        self._force_quit = False
        self._tray_notified_once = False
        self.tray_icon = None
        self._update_signals = _UpdateSignals()
        self._update_signals.update_available.connect(self.prompt_update_available)
        self._update_signals.download_progress.connect(self._on_update_progress)
        self._update_signals.download_finished.connect(self._on_update_ready)
        self._update_signals.download_failed.connect(self._on_update_failed)
        self.start_local_reset_service()
        self.init_ui()
        self.setup_system_tray()
        self.start_update_check()
        self.start_anonymous_ping()

    def start_anonymous_ping(self):
        if os.environ.get("BUDGETWISE_DISABLE_ANALYTICS") == "1":
            return

        def worker():
            try:
                from utils.analytics import send_anonymous_ping
                send_anonymous_ping()
            except Exception:
                return

        threading.Thread(target=worker, name="BudgetWiseAnalyticsPing", daemon=True).start()

    def setup_system_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon_path = get_resource_path(os.path.join("assets", "BudgetWise_AI_logo.ico"))
        if not os.path.exists(icon_path):
            icon_path = get_resource_path(os.path.join("assets", "BudgetWise_AI_logo.png"))

        self.tray_icon = QSystemTrayIcon(QIcon(icon_path), self)
        self.tray_icon.setToolTip("BudgetWise AI")

        menu = QMenu()
        open_action = QAction("Open BudgetWise AI", self)
        open_action.triggered.connect(self.restore_from_tray)
        update_action = QAction("Check for Updates", self)
        update_action.triggered.connect(self.start_update_check)
        quit_action = QAction("Quit BudgetWise AI", self)
        quit_action.triggered.connect(self.quit_completely)

        menu.addAction(open_action)
        menu.addAction(update_action)
        menu.addSeparator()
        menu.addAction(quit_action)

        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.restore_from_tray()

    def restore_from_tray(self):
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def quit_completely(self):
        self._force_quit = True
        if self.tray_icon is not None:
            self.tray_icon.hide()
        QApplication.quit()

    def closeEvent(self, event):
        if not self._force_quit and self.tray_icon is not None and self.tray_icon.isVisible():
            event.ignore()
            self.hide()
            if not self._tray_notified_once:
                self._tray_notified_once = True
                self.tray_icon.showMessage(
                    "BudgetWise AI",
                    "Still running in the background. Click the tray icon to reopen or right-click to quit.",
                    QSystemTrayIcon.Information,
                    3000,
                )
            return
        super().closeEvent(event)

    def start_update_check(self):
        if os.environ.get("BUDGETWISE_DISABLE_UPDATE_CHECK") == "1":
            return

        def worker():
            try:
                from utils.updater import check_for_update
                info = check_for_update()
                if info:
                    self._update_signals.update_available.emit(info)
            except Exception:
                return

        threading.Thread(target=worker, name="BudgetWiseUpdateCheck", daemon=True).start()

    def prompt_update_available(self, info: dict):
        self._latest_update_info = info
        latest = info.get("latest_version", "")
        url = info.get("release_url", "https://github.com/specrthyahskod/BudgetWise-AI/releases/latest")
        can_auto_install = bool(
            getattr(sys, "frozen", False)
            and info.get("installer_url")
            and info.get("checksum_url")
        )

        msg = QMessageBox(self)
        msg.setWindowTitle("Update Available")
        msg.setIcon(QMessageBox.Information)
        if can_auto_install:
            msg.setText(f"BudgetWise AI v{latest} is available.")
            msg.setInformativeText("Install automatically now? The update is SHA-256 verified before running.")
            install_btn = msg.addButton("Install Update", QMessageBox.AcceptRole)
            view_btn = msg.addButton("View Release", QMessageBox.ActionRole)
            msg.addButton("Later", QMessageBox.RejectRole)
            msg.exec_()
            clicked = msg.clickedButton()
            if clicked == install_btn:
                self._start_auto_update(info)
            elif clicked == view_btn:
                webbrowser.open(url)
        else:
            msg.setText(f"BudgetWise AI v{latest} is available.")
            msg.setInformativeText("Would you like to open the release page?")
            open_btn = msg.addButton("Open Release", QMessageBox.AcceptRole)
            msg.addButton("Later", QMessageBox.RejectRole)
            msg.exec_()
            if msg.clickedButton() == open_btn:
                webbrowser.open(url)

    def _start_auto_update(self, info: dict):
        self._update_progress_dlg = QProgressDialog(
            "Downloading & verifying update…", None, 0, 100, self
        )
        self._update_progress_dlg.setWindowTitle("BudgetWise AI Updater")
        self._update_progress_dlg.setWindowModality(Qt.WindowModal)
        self._update_progress_dlg.setAutoClose(False)
        self._update_progress_dlg.setMinimumDuration(0)
        self._update_progress_dlg.setValue(0)
        self._update_progress_dlg.show()

        def download_worker():
            try:
                from utils.updater import download_and_verify_update
                path = download_and_verify_update(
                    info,
                    progress_callback=lambda pct: self._update_signals.download_progress.emit(pct),
                )
                self._update_signals.download_finished.emit(path)
            except Exception as exc:
                self._update_signals.download_failed.emit(str(exc))

        threading.Thread(target=download_worker, name="BudgetWiseUpdateDownload", daemon=True).start()

    def _on_update_progress(self, pct: int):
        if self._update_progress_dlg is not None:
            self._update_progress_dlg.setValue(pct)

    def _on_update_ready(self, installer_path: str):
        if self._update_progress_dlg is not None:
            self._update_progress_dlg.close()
            self._update_progress_dlg = None
        try:
            from utils.updater import launch_silent_installer
            launch_silent_installer(installer_path)
            QApplication.quit()
        except Exception as exc:
            self._on_update_failed(f"Could not launch updater: {exc}")

    def _on_update_failed(self, error_text: str):
        if self._update_progress_dlg is not None:
            self._update_progress_dlg.close()
            self._update_progress_dlg = None
        url = (self._latest_update_info or {}).get(
            "release_url", "https://github.com/specrthyahskod/BudgetWise-AI/releases/latest"
        )
        reply = QMessageBox.warning(
            self,
            "Auto-Update Failed",
            f"{error_text}\n\nOpen the GitHub Releases page instead?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if reply == QMessageBox.Yes:
            webbrowser.open(url)

    def start_local_reset_service(self):
        if os.environ.get("BUDGETWISE_DISABLE_LOCAL_RESET_SERVER") == "1":
            return

        def serve():
            try:
                from backend.socket_idi_server import start_socket_idi_server
                start_socket_idi_server()
            except OSError:
                # Another BudgetWise instance may already own the loopback port.
                return

        self.reset_service_thread = threading.Thread(
            target=serve, name="BudgetWisePasswordReset", daemon=True
        )
        self.reset_service_thread.start()

    def init_ui(self):
        self.setWindowTitle("BudgetWise AI")
        self.resize(1150, 750)

        logo_path = get_resource_path(os.path.join("assets", "BudgetWise_AI_logo.png"))
        if os.path.exists(logo_path):
            self.setWindowIcon(QIcon(logo_path))

        self.main_layout = QVBoxLayout()
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.header_container = QWidget()
        header_layout = QVBoxLayout(self.header_container)
        header_layout.setContentsMargins(15, 10, 15, 5)

        self.title = QLabel("💰 BudgetWise AI")
        self.title.setFont(QFont("Segoe UI", 24, QFont.Bold))
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setStyleSheet("color: #F8FAFC; background: transparent;")

        self.subtitle = QLabel("Your AI-powered student finance companion")
        self.subtitle.setFont(QFont("Segoe UI", 11))
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.subtitle.setStyleSheet("color: #94A3B8; background: transparent;")

        header_layout.addWidget(self.title)
        header_layout.addWidget(self.subtitle)

        self.stacked_widget = QStackedWidget()
        self.stacked_widget.setStyleSheet("background: transparent;")

        self.login_widget = Login()
        self.home_page = home()
        self.reset_page = remember_pass()
        self.signup_page = Signup()
        self.report_page = FinancialReportPage()
        self.calc_page = CalculatorPage()

        self.stacked_widget.addWidget(self.login_widget)
        self.stacked_widget.addWidget(self.home_page)
        self.stacked_widget.addWidget(self.reset_page)
        self.stacked_widget.addWidget(self.signup_page)
        self.stacked_widget.addWidget(self.report_page)
        self.stacked_widget.addWidget(self.calc_page)

        self.login_widget.login_successful.connect(self.on_login_success)
        self.login_widget.demo_requested.connect(self.on_demo_login)
        self.login_widget.forgot_password_requested.connect(lambda: self.switch_page(2))
        self.login_widget.signup_requested.connect(lambda: self.switch_page(3))
        self.reset_page.back_to_login_requested.connect(lambda: self.switch_page(0))
        self.signup_page.back_to_login_requested.connect(lambda: self.switch_page(0))
        self.signup_page.signup_successful.connect(self.on_login_success)

        self.home_page.open_report_signal.connect(self.show_report_page)
        self.report_page.back_btn.clicked.connect(lambda: self.switch_page(1))

        self.home_page.open_calculator_signal.connect(lambda: self.switch_page(5))
        self.calc_page.back_btn.clicked.connect(lambda: self.switch_page(1))

        self.home_page.logout_signal.connect(self.handle_logout)

        self.footer_container = QWidget()
        footer_layout = QVBoxLayout(self.footer_container)
        footer_layout.setContentsMargins(10, 5, 10, 10)
        footer_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        copyright_label = QLabel("© 2026 BudgetWise AI. All Rights Reserved to Oak Technologies. High school capstone project.")
        copyright_label.setFont(QFont("Segoe UI", 8))
        copyright_label.setStyleSheet("color: #64748B; font-weight: bold; background: transparent;")

        footer_layout.addWidget(copyright_label)

        self.content_container = QWidget()
        self.content_container.setStyleSheet("background: transparent;")
        self.content_layout = QHBoxLayout(self.content_container)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(0)
        self.content_layout.addWidget(self.stacked_widget, 1)

        # Attach Finola Sidebar
        self.affordability_sidebar = AffordabilityChatPanel(self)
        self.affordability_sidebar.hide()
        self.content_layout.addWidget(self.affordability_sidebar)

        self.main_layout.addWidget(self.header_container)
        self.main_layout.addWidget(self.content_container, 1)
        self.main_layout.addWidget(self.footer_container)

        self.setLayout(self.main_layout)
        self.setup_affordability_sidebar_button()

        # Auto-login only when the user explicitly opted into "Remember me".
        saved_session = session_manager.load_session() if session_manager else {}
        remembered_user = str(saved_session.get("username") or "").strip()
        if (
            saved_session.get("logged_in")
            and saved_session.get("remember_me")
            and remembered_user
        ):
            self.on_login_success(remembered_user, from_session=True)
        else:
            if session_manager:
                session_manager.clear_session()
            self.switch_page(0)

    def setup_affordability_sidebar_button(self):
        if not isinstance(self.home_page, QWidget):
            return

        sig = getattr(self.home_page, "open_affordability_signal", None)
        if sig is not None and hasattr(sig, "connect"):
            try:
                sig.disconnect()
            except Exception:
                pass
            sig.connect(self.toggle_affordability_chat)

        if self.afford_btn is not None:
            return

        all_buttons = self.home_page.findChildren(QPushButton)
        for btn in all_buttons:
            text = btn.text().lower()
            if "calc" in text or "upgrade" in text or "report" in text:
                all_layouts = self.home_page.findChildren(QVBoxLayout)
                for layout in all_layouts:
                    if layout.indexOf(btn) != -1:
                        self.afford_btn = QPushButton("Talk to Finola 💬")
                        self.afford_btn.setFont(btn.font())
                        self.afford_btn.setStyleSheet(btn.styleSheet())
                        self.afford_btn.clicked.connect(self.toggle_affordability_chat)
                        layout.insertWidget(layout.indexOf(btn) + 1, self.afford_btn)
                        return

    def toggle_affordability_chat(self):
        if hasattr(self, "affordability_sidebar"):
            if self.affordability_sidebar.isVisible():
                self.affordability_sidebar.hide()
            else:
                self.affordability_sidebar.show()
                self.affordability_sidebar.input_field.setFocus()

    def apply_window_background(self, is_logged_in):
        palette = self.palette()
        if is_logged_in:
            palette.setColor(QPalette.Window, QColor("#0F172A"))
        else:
            image_path = get_resource_path(os.path.join("assets", "background.png"))
            if os.path.exists(image_path):
                pixmap = QPixmap(image_path)
                scaled_pixmap = pixmap.scaled(
                    self.size(),
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                palette.setBrush(QPalette.Window, QBrush(scaled_pixmap))
            else:
                palette.setColor(QPalette.Window, QColor("#0F172A"))

        self.setPalette(palette)
        self.setAutoFillBackground(True)

    def resizeEvent(self, a0):
        current_idx = self.stacked_widget.currentIndex()
        self.apply_window_background(current_idx in [1, 4, 5])
        super().resizeEvent(a0)

    def switch_page(self, index):
        is_dashboard_view = index in [1, 4, 5]
        if is_dashboard_view:
            self.header_container.hide()
            self.footer_container.hide()
        else:
            self.header_container.show()
            self.footer_container.show()

        self.apply_window_background(is_dashboard_view)
        self.stacked_widget.setCurrentIndex(index)
        if hasattr(self, "affordability_sidebar") and not is_dashboard_view:
            self.affordability_sidebar.hide()

    def on_login_success(self, username, from_session: bool = False):
        if session_manager and not from_session:
            if self.login_widget.should_remember():
                session_manager.save_session(username, remember_me=True)
            else:
                session_manager.clear_session()
        self.home_page.set_username(username)
        self.setup_affordability_sidebar_button()
        self.switch_page(1)

    def on_demo_login(self):
        self.home_page.load_demo_mode()
        self.setup_affordability_sidebar_button()
        self.switch_page(1)

    def show_report_page(self):
        self.report_page.set_user_context(self.home_page.username)
        budget, transactions = self.home_page.get_report_data()
        self.report_page.update_report(budget, transactions)
        self.switch_page(4)

    def handle_logout(self):
        if session_manager:
            session_manager.clear_session()

        if hasattr(self.login_widget, "reset_fields"):
            self.login_widget.reset_fields()
        if hasattr(self, "affordability_sidebar"):
            self.affordability_sidebar.hide()
        self.switch_page(0)


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith(".rcd"):
        from tools.rcd_complier import RCDViewerWindow
        viewer = RCDViewerWindow(target_filepath=sys.argv[1])
        viewer.show()
        sys.exit(app.exec_())

    window = BudgetWiseApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
