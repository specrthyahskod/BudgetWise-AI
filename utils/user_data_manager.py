import json
import os
import tempfile
import sys
from copy import deepcopy

class UserDataManager:
    def __init__(self, filepath="user_data.json"):
        if os.path.isabs(filepath):
            self.filepath = filepath
        elif getattr(sys, "frozen", False):
            app_data_dir = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".budgetwise")
            self.filepath = os.path.join(app_data_dir, "BudgetWise AI", filepath)
        else:
            self.filepath = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", filepath))
        self.default_data = {
            "username": "Student",
            "hourly_wage": 26.44,
            "fortnight_hours": 48.0,
            "emergency_vault": 300.00,
            "selected_country": "India 🇮🇳",
            "transactions": [],
            "history": []
        }

    def load_data(self):
        if not os.path.exists(self.filepath):
            self.save_data(self.default_data)
            return deepcopy(self.default_data)

        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else deepcopy(self.default_data)
        except Exception:
            return deepcopy(self.default_data)

    def save_data(self, data):
        if not isinstance(data, dict):
            raise ValueError("User data must be a JSON object.")
        folder = os.path.dirname(self.filepath)
        os.makedirs(folder, exist_ok=True)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=folder, prefix=".budgetwise-", suffix=".tmp", delete=False
            ) as handle:
                temp_path = handle.name
                json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, self.filepath)
        finally:
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)
