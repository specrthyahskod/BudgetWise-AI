import sys
import socket
import threading
import time
import hashlib
import secrets
import json
import os
import re
import sys
import smtplib
from concurrent.futures import ThreadPoolExecutor
import tempfile
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from openpyxl import load_workbook
from utils.excel_manager import EXCEL_FILE as USERS_XLSX_FILE

# Use UTF-8 when the process has console streams (windowed builds may not).
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass

HOST = "127.0.0.1"
PORT = 9999
MAX_REQUEST_BYTES = 4096
RESET_REQUEST_LIMIT = 3
RESET_REQUEST_WINDOW = 15 * 60

SENDER_EMAIL = os.environ.get("BUDGETWISE_SENDER_EMAIL", "")
SENDER_APP_PASSWORD = os.environ.get("BUDGETWISE_SENDER_APP_PASSWORD", "")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if getattr(sys, "frozen", False):
    RESET_DATA_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "BudgetWise AI")
else:
    RESET_DATA_DIR = BASE_DIR
IDI_SESSIONS_FILE = os.path.join(RESET_DATA_DIR, "idi_sessions.json")
_request_lock = threading.Lock()
_sessions_lock = threading.Lock()
_reset_requests = {}


def get_current_timestamp():
    return int(time.time())


def apply_layered_sha256(raw_data: str, iterations: int = 1000) -> str:
    hashed = raw_data.encode('utf-8')
    for _ in range(iterations):
        hashed = hashlib.sha256(hashed).digest()
    return hashed.hex()


def load_idi_sessions():
    if os.path.exists(IDI_SESSIONS_FILE):
        try:
            with open(IDI_SESSIONS_FILE, "r", encoding="utf-8") as f:
                sessions = json.load(f)
                return sessions if isinstance(sessions, dict) else {}
        except Exception:
            return {}
    return {}


def save_idi_sessions(sessions):
    folder = os.path.dirname(IDI_SESSIONS_FILE)
    os.makedirs(folder, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=folder, prefix=".idi-", suffix=".tmp", delete=False
        ) as handle:
            temp_path = handle.name
            json.dump(sessions, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, IDI_SESSIONS_FILE)
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


def send_idi_email(recipient_email: str, token: str) -> bool:
    if not SENDER_EMAIL or not SENDER_APP_PASSWORD:
        return False
    try:
        subject = "BudgetWise AI -- Socket IDI Security Token"
        
        # HTML Email Body
        html_content = f"""
        <html>
            <body style="font-family: Arial, sans-serif; background-color: #0F172A; color: #F8FAFC; padding: 20px;">
                <div style="max-width: 550px; margin: auto; background-color: #1E293B; padding: 25px; border-radius: 12px; border: 1px solid #334155;">
                    <h2 style="color: #60A5FA; margin-top: 0;">BudgetWise AI</h2>
                    <h3 style="color: #F8FAFC;">Password Reset Verification Token</h3>
                    <p style="color: #94A3B8; font-size: 14px;">
                        A password reset request was initiated for your account. Please provide the following 256-bit encrypted session hash code to the administrator or staff intranet portal:
                    </p>
                    
                    <div style="background-color: #0F172A; padding: 15px; border-radius: 8px; border: 1px solid #334155; word-break: break-all; font-family: monospace; font-size: 13px; color: #4ADE80; text-align: center; margin: 20px 0;">
                        {token}
                    </div>

                    <p style="color: #F87171; font-size: 12px; font-weight: bold;">
                        Warning: This security code is valid for exactly 5 minutes (300 seconds).
                    </p>
                    <hr style="border: 0; border-top: 1px solid #334155; margin: 20px 0;">
                    <p style="color: #64748B; font-size: 11px; text-align: center;">
                        If you did not request this reset, please ignore this email.
                    </p>
                </div>
            </body>
        </html>
        """

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"BudgetWise AI <{SENDER_EMAIL}>"
        msg["To"] = recipient_email
        msg.attach(MIMEText(html_content, "html"))

        # Send via Gmail SMTP
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as server:
            server.login(SENDER_EMAIL, SENDER_APP_PASSWORD)
            server.sendmail(SENDER_EMAIL, recipient_email, msg.as_string())

        print("[Email Dispatch] Password reset token sent.")
        return True
    except Exception as e:
        print(f"[Email Error] Failed to dispatch email: {e}")
        return False


def generate_idi_token(email: str) -> str:
    if not SENDER_EMAIL or not SENDER_APP_PASSWORD:
        raise RuntimeError("Password reset email is not configured.")
    timestamp = get_current_timestamp()
    salt = secrets.token_hex(16)
    payload = f"{email}:{timestamp}:{salt}"
    
    hash_chain = apply_layered_sha256(payload, iterations=2048)
    token_256bit = hashlib.sha256(f"{hash_chain}:{salt}".encode('utf-8')).hexdigest()
    
    token_digest = hashlib.sha256(token_256bit.encode("ascii")).hexdigest()
    with _sessions_lock:
        sessions = load_idi_sessions()
        active_sessions = {}
        for key, value in sessions.items():
            try:
                if isinstance(value, dict) and int(value.get("expires_at", 0)) > timestamp:
                    active_sessions[key] = value
            except (TypeError, ValueError):
                continue
        sessions = active_sessions
        sessions[token_digest] = {
            "email": email,
            "created_at": timestamp,
            "expires_at": timestamp + 300,
            "status": "ISSUED",
            "hash_chain": hash_chain
        }
        save_idi_sessions(sessions)
    if not send_idi_email(email, token_256bit):
        with _sessions_lock:
            sessions = load_idi_sessions()
            sessions.pop(token_digest, None)
            save_idi_sessions(sessions)
        raise RuntimeError("Unable to send the password reset email.")
    return token_256bit


def update_excel_password(email_or_user: str, new_password: str) -> bool:
    if not os.path.exists(USERS_XLSX_FILE):
        return False
        
    try:
        wb = load_workbook(USERS_XLSX_FILE)
        ws = wb["Users"] if "Users" in wb.sheetnames else wb.active
        
        if ws is None:
            wb.close()
            return False

        user_found = False
        max_row = ws.max_row or 0

        for row in range(2, max_row + 1):
            username_cell = ws.cell(row=row, column=1).value
            email_cell = ws.cell(row=row, column=2).value

            username_val = str(username_cell or "").strip()
            email_val = str(email_cell or "").strip()
            
            if email_or_user.casefold() in [username_val.casefold(), email_val.casefold()]:
                from utils.excel_manager import _hash_password
                ws.cell(row=row, column=3, value=_hash_password(new_password))
                user_found = True
                break
                
        if user_found:
            wb.save(USERS_XLSX_FILE)
            wb.close()
            return True

        wb.close()
    except Exception as e:
        print(f"Error updating Excel: {e}")
        return False
        
    return False


def handle_socket_client(client_socket, address):
    try:
        request_deadline = time.monotonic() + 5.0
        data = bytearray()
        while len(data) <= MAX_REQUEST_BYTES:
            remaining = request_deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Request timed out.")
            client_socket.settimeout(remaining)
            chunk = client_socket.recv(min(1024, MAX_REQUEST_BYTES + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if b"\n" in chunk:
                break
        if len(data) > MAX_REQUEST_BYTES:
            raise ValueError("Request is too large.")
        raw_message = bytes(data).split(b"\n", 1)[0].decode("utf-8")
        if not raw_message:
            client_socket.close()
            return
            
        packet = json.loads(raw_message)
        action = packet.get("action")
        response = {"status": "ERROR", "message": "Invalid Request"}
        
        if action == "REQUEST_IDI_LINK":
            email = str(packet.get("email") or "").strip()
            if email and len(email) <= 254 and re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
                now = get_current_timestamp()
                with _request_lock:
                    attempts = [stamp for stamp in _reset_requests.get(email.casefold(), []) if now - stamp < RESET_REQUEST_WINDOW]
                    if len(attempts) >= RESET_REQUEST_LIMIT:
                        response = {"status": "FAILED", "message": "Too many reset requests. Try again later."}
                        client_socket.sendall(json.dumps(response).encode("utf-8"))
                        return
                    attempts.append(now)
                    _reset_requests[email.casefold()] = attempts
                    if len(_reset_requests) > 1000:
                        for address, stamps in list(_reset_requests.items()):
                            if not stamps or now - stamps[-1] >= RESET_REQUEST_WINDOW:
                                _reset_requests.pop(address, None)
                # Only issue tokens for accounts in the local user store.
                if not os.path.exists(USERS_XLSX_FILE):
                    raise ValueError("Account not found.")
                wb = load_workbook(USERS_XLSX_FILE, read_only=True, data_only=True)
                try:
                    ws = wb["Users"] if "Users" in wb.sheetnames else wb.active
                    known_email = any(str(ws.cell(row=r, column=2).value or "").strip().casefold() == email.casefold()
                                      for r in range(2, (ws.max_row or 1) + 1))
                finally:
                    wb.close()
                if known_email and SENDER_EMAIL and SENDER_APP_PASSWORD:
                    try:
                        generate_idi_token(email)
                    except RuntimeError:
                        pass
                response = {
                    "status": "SUCCESS",
                    "action": "IDI_DISPATCHED",
                    "expires_in": 300,
                    "message": "If the account exists and email is configured, a reset token will be sent."
                }
                
        elif action == "VERIFY_AND_RESET":
            token = packet.get("token")
            new_password = packet.get("new_password")
            if not isinstance(new_password, str) or len(new_password) < 10 or len(new_password) > 256:
                raise ValueError("Password must be between 10 and 256 characters.")
            
            token_key = hashlib.sha256(token.encode("ascii", errors="ignore")).hexdigest() if isinstance(token, str) else ""
            # Accept legacy raw-token keys only for their remaining short expiry window.
            current_time = get_current_timestamp()
            with _sessions_lock:
                sessions = load_idi_sessions()
                session_key = token_key if token_key in sessions else token
                if isinstance(session_key, str) and session_key in sessions:
                    session = sessions[session_key]
                    if current_time >= session["expires_at"]:
                        session["status"] = "EXPIRED"
                        save_idi_sessions(sessions)
                        response = {"status": "FAILED", "message": "Reset token expired. Request a new token."}
                    elif session["status"] == "USED":
                        response = {"status": "FAILED", "message": "Reset token has already been used."}
                    else:
                        success = update_excel_password(session["email"], new_password)
                        if success:
                            session["status"] = "USED"
                            save_idi_sessions(sessions)
                            response = {"status": "SUCCESS", "action": "PASSWORD_RESET_COMPLETE", "message": "Password updated."}
                        else:
                            response = {"status": "FAILED", "message": "Account record not found."}
                else:
                    response = {"status": "FAILED", "message": "Invalid or expired reset token."}

        client_socket.sendall(json.dumps(response).encode('utf-8'))
    except Exception as e:
        print(f"[Reset Service] Request failed ({type(e).__name__}).")
        err_res = {"status": "ERROR", "message": "Request could not be completed."}
        try:
            client_socket.sendall(json.dumps(err_res).encode('utf-8'))
        except OSError:
            pass
    finally:
        client_socket.close()


def start_socket_idi_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(5)
    
    print(f"[Socket IDI Daemon Active] Listening on {HOST}:{PORT}")
    
    active_clients = threading.BoundedSemaphore(16)
    with ThreadPoolExecutor(max_workers=8, thread_name_prefix="idi-client") as executor:
        while True:
            client_sock, addr = server.accept()
            if not active_clients.acquire(blocking=False):
                client_sock.close()
                continue

            def serve(sock=client_sock, peer=addr):
                try:
                    handle_socket_client(sock, peer)
                finally:
                    active_clients.release()

            executor.submit(serve)


if __name__ == "__main__":
    start_socket_idi_server()
