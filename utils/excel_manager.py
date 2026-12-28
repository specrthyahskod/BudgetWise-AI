import os
import hashlib
import hmac
import secrets
import sys
from datetime import datetime
from openpyxl import Workbook, load_workbook

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.environ.get("BUDGETWISE_USERS_FILE"):
    EXCEL_FILE = os.path.abspath(os.environ["BUDGETWISE_USERS_FILE"])
elif getattr(sys, "frozen", False):
    APP_DATA_DIR = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".budgetwise")
    EXCEL_FILE = os.path.join(APP_DATA_DIR, "BudgetWise AI", "users.xlsx")
else:
    EXCEL_FILE = os.path.join(PROJECT_ROOT, "users.xlsx")
PASSWORD_ROUNDS = 310_000


def _hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ROUNDS)
    return f"pbkdf2_sha256${PASSWORD_ROUNDS}${salt.hex()}${digest.hex()}"


def _password_matches(stored, password):
    if stored.startswith("pbkdf2_sha256$"):
        try:
            _, rounds, salt_hex, digest_hex = stored.split("$")
            rounds = int(rounds)
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(digest_hex)
            if not 100_000 <= rounds <= 1_000_000 or len(salt) != 16 or len(expected) != 32:
                return False
            digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
            return hmac.compare_digest(digest.hex(), digest_hex)
        except (ValueError, TypeError):
            return False
    # Upgrade legacy plain-text records after a successful login.
    return hmac.compare_digest(stored.encode("utf-8"), password.encode("utf-8"))


def save_user_to_excel(fullname, email, password):
    os.makedirs(os.path.dirname(EXCEL_FILE), exist_ok=True)
    if not os.path.exists(EXCEL_FILE):
        wb = Workbook()
        ws = wb.active
        if ws is None:
            ws = wb.create_sheet(title="Users")
        else:
            ws.title = "Users"
        ws.append(["Full Name", "Email", "Password", "Registration Date"])
        wb.save(EXCEL_FILE)

    wb = load_workbook(EXCEL_FILE)
    try:
        ws = wb["Users"]
        normalized_email = str(email).strip().casefold()
        normalized_name = fullname.strip().casefold()
        for row in ws.iter_rows(min_row=2, values_only=True):
            existing_name = str(row[0] or "").strip().casefold() if row else ""
            existing_email = str(row[1] or "").strip().casefold() if len(row) > 1 else ""
            if existing_email == normalized_email:
                raise ValueError("An account with this email already exists.")
            if existing_name == normalized_name:
                raise ValueError("That display name is already in use. Choose another name.")
        registration_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ws.append([fullname.strip(), normalized_email, _hash_password(password), registration_date])
        wb.save(EXCEL_FILE)
    finally:
        wb.close()


def authenticate_user(username_or_email, password):
    if not os.path.exists(EXCEL_FILE):
        return False, "No registered users found. Please sign up first."

    wb = load_workbook(EXCEL_FILE)
    try:
        if "Users" not in wb.sheetnames:
            return False, "No registered users found. Please sign up first."

        ws = wb["Users"]

        for row_index, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not row or len(row) < 3:
                continue

            db_fullname, db_email, db_password = str(row[0] or ""), str(row[1] or ""), str(row[2] or "")

            if username_or_email.lower() in (db_fullname.lower(), db_email.lower()):
                if _password_matches(db_password, password):
                    if not db_password.startswith("pbkdf2_sha256$"):
                        ws.cell(row=row_index, column=3, value=_hash_password(password))
                        wb.save(EXCEL_FILE)
                    return True, db_fullname
                else:
                    return False, "Incorrect password."

        return False, "User account not found."
    finally:
        wb.close()


def update_user_password(username_or_email, new_password, filepath=None):
    target_file = filepath or EXCEL_FILE
    if not os.path.exists(target_file):
        return False
    wb = load_workbook(target_file)
    try:
        if "Users" not in wb.sheetnames:
            return False
        ws = wb["Users"]
        lookup = str(username_or_email).strip().casefold()
        for row_index in range(2, ws.max_row + 1):
            fullname = str(ws.cell(row_index, 1).value or "").strip().casefold()
            email = str(ws.cell(row_index, 2).value or "").strip().casefold()
            if lookup in (fullname, email):
                ws.cell(row=row_index, column=3, value=_hash_password(new_password))
                wb.save(target_file)
                return True
        return False
    finally:
        wb.close()
