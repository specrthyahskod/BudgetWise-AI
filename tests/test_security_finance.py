import math

import pandas as pd
import pytest
from openpyxl import Workbook, load_workbook

from models.affordability_analyser import AffordabilityAnalytics
from models.fin_math_model import FinancialMathModel
from pages.calculator import _evaluate_arithmetic
from utils import excel_manager


def test_new_password_is_salted_hashed_and_authenticates(tmp_path, monkeypatch):
    path = tmp_path / "users.xlsx"
    monkeypatch.setattr(excel_manager, "EXCEL_FILE", str(path))
    excel_manager.save_user_to_excel("Test Student", "test@example.invalid", "LongPassword!123")
    assert excel_manager.authenticate_user("test@example.invalid", "LongPassword!123")[0]
    assert not excel_manager.authenticate_user("test@example.invalid", "wrong-password")[0]
    workbook = load_workbook(path, read_only=True)
    stored = workbook["Users"].cell(2, 3).value
    workbook.close()
    assert stored.startswith("pbkdf2_sha256$")
    assert stored != "LongPassword!123"


def test_legacy_password_upgrades_after_successful_login(tmp_path, monkeypatch):
    path = tmp_path / "users.xlsx"
    monkeypatch.setattr(excel_manager, "EXCEL_FILE", str(path))
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Users"
    sheet.append(["Full Name", "Email", "Password", "Registration Date"])
    sheet.append(["Legacy Student", "legacy@example.invalid", "OldPassword!123", "2026-01-01"])
    workbook.save(path)
    workbook.close()

    assert excel_manager.authenticate_user("legacy@example.invalid", "OldPassword!123")[0]
    workbook = load_workbook(path, read_only=True)
    stored = workbook["Users"].cell(2, 3).value
    workbook.close()
    assert stored.startswith("pbkdf2_sha256$")


def test_duplicate_email_and_display_name_are_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(excel_manager, "EXCEL_FILE", str(tmp_path / "users.xlsx"))
    excel_manager.save_user_to_excel("First Student", "one@example.invalid", "LongPassword!123")
    with pytest.raises(ValueError, match="email"):
        excel_manager.save_user_to_excel("Second Student", "ONE@example.invalid", "LongPassword!123")
    with pytest.raises(ValueError, match="display name"):
        excel_manager.save_user_to_excel("First Student", "two@example.invalid", "LongPassword!123")


def test_calculator_accepts_arithmetic_and_rejects_code():
    assert _evaluate_arithmetic("2*(3+4)") == 14
    with pytest.raises((ValueError, SyntaxError)):
        _evaluate_arithmetic("__import__('os').system('whoami')")
    with pytest.raises(ZeroDivisionError):
        _evaluate_arithmetic("1/0")


def test_forecast_is_order_independent_and_handles_cycle_end():
    model = FinancialMathModel()
    assert model.calculate_spend_velocity({1: 10, 2: 20}, 2) == model.calculate_spend_velocity({2: 20, 1: 10}, 2)
    forecast = model.forecast_end_of_fortnight(14, 100, 200, {1: 10, 2: 20})
    assert forecast["projected_total_expense"] == 100
    assert forecast["safe_daily_limit"] == 0
    assert forecast["is_solvent"]
    with pytest.raises(ValueError):
        model.forecast_end_of_fortnight(15, 100, 200, {})


def test_affordability_requires_real_history_and_never_invents_wage():
    engine = AffordabilityAnalytics(current_balance=3000)
    empty = pd.DataFrame(columns=["date", "amount"])
    report = engine.evaluate("Laptop", 2200, empty)
    assert report["verdict"] == "LIMITED HISTORY ⚠️"
    assert report["work_hours"] is None
    assert math.isfinite(report["projected_balance"])
