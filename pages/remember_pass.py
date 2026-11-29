import socket
import json
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont


class remember_pass(QWidget):
    back_to_login_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(12)

        heading = QLabel("Reset Password")
        heading.setFont(QFont("Segoe UI", 20, QFont.Bold))
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading.setStyleSheet("color: #111827;")

        sub_heading = QLabel("Request a one-time reset token by email, then enter it below to choose a new password.")
        sub_heading.setFont(QFont("Segoe UI", 10))
        sub_heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub_heading.setStyleSheet("color: #4B5563;")
        sub_heading.setWordWrap(True)
        sub_heading.setFixedWidth(280)

        self.email_input = QLineEdit()
        self.email_input.setMaxLength(254)
        self.email_input.setPlaceholderText("Registered Email Address")
        self.email_input.setFixedWidth(280)
        self.email_input.setFixedHeight(38)
        self.email_input.setStyleSheet("background-color: white; border-radius: 5px; padding: 5px; border: 1px solid #D1D5DB;")

        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("64-character token from email")
        self.token_input.setMaxLength(64)
        self.token_input.setFixedWidth(280)
        self.token_input.setFixedHeight(38)
        self.token_input.setVisible(False)
        self.token_input.setStyleSheet("background-color: white; border-radius: 5px; padding: 5px; border: 1px solid #D1D5DB;")

        self.new_password_input = QLineEdit()
        self.new_password_input.setPlaceholderText("New password (10–256 characters)")
        self.new_password_input.setMaxLength(256)
        self.new_password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_password_input.setFixedWidth(280)
        self.new_password_input.setFixedHeight(38)
        self.new_password_input.setVisible(False)
        self.new_password_input.setStyleSheet("background-color: white; border-radius: 5px; padding: 5px; border: 1px solid #D1D5DB;")

        self.send_btn = QPushButton("Send Reset Token")
        self.send_btn.setFixedWidth(280)
        self.send_btn.setFixedHeight(40)
        self.send_btn.setStyleSheet("""
            QPushButton {
                background-color: #2563EB;
                color: white;
                font-weight: bold;
                border-radius: 5px;
                border: none;
            }
            QPushButton:hover {
                background-color: #1D4ED8;
            }
        """)
        self.send_btn.clicked.connect(self.handle_send_request)

        self.reset_btn = QPushButton("Set New Password")
        self.reset_btn.setFixedWidth(280)
        self.reset_btn.setFixedHeight(40)
        self.reset_btn.clicked.connect(self.handle_password_reset)
        self.reset_btn.setVisible(False)

        self.back_btn = QPushButton("← Back to Login")
        self.back_btn.setFixedWidth(280)
        self.back_btn.setFlat(True)
        self.back_btn.setStyleSheet("""
            QPushButton {
                color: #2563EB;
                border: none;
                font-size: 12px;
                background: transparent;
                font-weight: 600;
            }
            QPushButton:hover {
                text-decoration: underline;
            }
        """)
        self.back_btn.clicked.connect(self.on_back_clicked)

        self.status_label = QLabel("")
        self.status_label.setFixedWidth(280)
        self.status_label.setWordWrap(True)
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(heading)
        layout.addWidget(sub_heading)
        layout.addWidget(self.email_input)
        layout.addWidget(self.token_input)
        layout.addWidget(self.new_password_input)
        layout.addWidget(self.send_btn)
        layout.addWidget(self.reset_btn)
        layout.addWidget(self.status_label)
        layout.addWidget(self.back_btn)

        self.setLayout(layout)

    def handle_send_request(self):
        email = self.email_input.text().strip()

        if not email or "@" not in email:
            self.status_label.setText("Please enter a valid email address.")
            self.status_label.setStyleSheet("color: #DC2626; font-weight: bold;")
            return

        try:
            payload = {
                "action": "REQUEST_IDI_LINK",
                "email": email
            }
            with socket.create_connection(("127.0.0.1", 9999), timeout=5.0) as client:
                client.sendall(json.dumps(payload).encode("utf-8") + b"\n")
                response = json.loads(client.recv(4096).decode("utf-8"))

            if response.get("status") == "SUCCESS":
                self.status_label.setText(
                    "If the account exists and email is configured, a reset token will arrive shortly. It expires in 5 minutes."
                )
                self.status_label.setStyleSheet("color: #16A34A; font-weight: bold;")
                self.token_input.setVisible(True)
                self.new_password_input.setVisible(True)
                self.reset_btn.setVisible(True)
                self.send_btn.setEnabled(False)
            else:
                self.status_label.setText(response.get("message", "Request failed."))
                self.status_label.setStyleSheet("color: #DC2626; font-weight: bold;")

        except Exception:
            self.status_label.setText("Intranet Socket IDI Server Offline.")
            self.status_label.setStyleSheet("color: #DC2626; font-weight: bold;")

    def handle_password_reset(self):
        token = self.token_input.text().strip()
        new_password = self.new_password_input.text()
        if len(token) != 64 or not all(char in "0123456789abcdefABCDEF" for char in token):
            self.status_label.setText("Enter the 64-character token from your email.")
            self.status_label.setStyleSheet("color: #DC2626; font-weight: bold;")
            return
        if not 10 <= len(new_password) <= 256:
            self.status_label.setText("Use a password between 10 and 256 characters.")
            self.status_label.setStyleSheet("color: #DC2626; font-weight: bold;")
            return

        try:
            payload = {"action": "VERIFY_AND_RESET", "token": token, "new_password": new_password}
            with socket.create_connection(("127.0.0.1", 9999), timeout=5.0) as client:
                client.sendall(json.dumps(payload).encode("utf-8") + b"\n")
                response = json.loads(client.recv(4096).decode("utf-8"))
            if response.get("status") == "SUCCESS":
                self.status_label.setText("Password updated. Return to sign in with your new password.")
                self.status_label.setStyleSheet("color: #16A34A; font-weight: bold;")
                self.token_input.clear()
                self.new_password_input.clear()
            else:
                self.status_label.setText(response.get("message", "Reset failed. Request a new token."))
                self.status_label.setStyleSheet("color: #DC2626; font-weight: bold;")
        except Exception:
            self.status_label.setText("Password reset service is offline.")
            self.status_label.setStyleSheet("color: #DC2626; font-weight: bold;")

    def on_back_clicked(self):
        self.email_input.clear()
        self.token_input.clear()
        self.new_password_input.clear()
        self.token_input.setVisible(False)
        self.new_password_input.setVisible(False)
        self.reset_btn.setVisible(False)
        self.send_btn.setEnabled(True)
        self.status_label.setText("")
        self.back_to_login_requested.emit()
