import flet as ft
import math
import json
import re
from datetime import datetime, timedelta

from rcd_format import RCDFileManager


def get_fortnight_index(date_str: str) -> str:
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    date_value = dt.date()
    # Home Affairs defines a fortnight as 14 days starting on Monday.
    anchor = datetime(1970, 1, 5).date()
    start = date_value - timedelta(days=(date_value - anchor).days % 14)
    # Use the actual start date: ordinal fortnight numbers can shift at New Year.
    return start.isoformat()


def parse_purchase_amount(query: str):
    if not isinstance(query, str) or len(query) > 500:
        return None
    number = r"(\d+(?:,\d{3})*(?:\.\d{1,2})?)"
    explicit = re.compile(
        rf"(?:\$\s*|\b(?:AUD|dollars?|bucks)\s*){number}|{number}\s*(?:AUD|dollars?|bucks)\b",
        re.IGNORECASE,
    )
    explicit_matches = [next(group for group in match.groups() if group) for match in explicit.finditer(query)]
    if explicit_matches:
        if len(explicit_matches) != 1:
            return None
        return float(explicit_matches[0].replace(",", ""))
    plain_number = re.fullmatch(rf"\s*{number}\s*", query)
    if not plain_number:
        return None
    return float(plain_number.group(1).replace(",", ""))


def classify_expense(desc: str) -> str:
    lower = desc.lower()
    if any(k in lower for k in ["woolworths", "coles", "groceries", "market", "food", "aldi"]):
        return "Groceries"
    if any(k in lower for k in ["train", "bus", "opal", "transport", "uber", "fuel"]):
        return "Transport"
    if any(k in lower for k in ["recharge", "airtel", "wifi", "bill", "rent", "utilities"]):
        return "Utilities"
    if any(k in lower for k in ["restaurant", "bistro", "cafe", "dining", "coffee", "meal"]):
        return "Dining"
    if any(k in lower for k in ["book", "stationery", "tuition", "lab", "academic", "exam"]):
        return "Academic"
    return "Entertainment"


async def main(page: ft.Page):
    page.title = "BudgetWise AI - Mobile Financial Companion"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 16
    page.scroll = None

    auth_state = {"logged_in": False, "username": "Demo Student"}
    preferences = ft.SharedPreferences()
    current_balance = 2850.00
    weekly_budget = 500.00

    today = datetime.now()
    transactions = [
        {"date": (today - timedelta(days=1)).strftime("%Y-%m-%d"), "category": "Groceries", "description": "Woolworths Supermarket", "amount": 84.50},
        {"date": (today - timedelta(days=3)).strftime("%Y-%m-%d"), "category": "Transport", "description": "Opal Card Top-up", "amount": 35.00},
        {"date": (today - timedelta(days=5)).strftime("%Y-%m-%d"), "category": "Utilities", "description": "Airtel / Mobile Recharge", "amount": 45.00},
        {"date": (today - timedelta(days=7)).strftime("%Y-%m-%d"), "category": "Dining", "description": "Campus Bistro Meal", "amount": 22.00},
        {"date": (today - timedelta(days=9)).strftime("%Y-%m-%d"), "category": "Academic", "description": "Stationery & Textbooks", "amount": 62.50},
        {"date": (today - timedelta(days=16)).strftime("%Y-%m-%d"), "category": "Groceries", "description": "Coles Groceries", "amount": 92.20},
        {"date": (today - timedelta(days=18)).strftime("%Y-%m-%d"), "category": "Transport", "description": "Metro Transport Pass", "amount": 60.00},
        {"date": (today - timedelta(days=22)).strftime("%Y-%m-%d"), "category": "Entertainment", "description": "Weekend Cinema", "amount": 42.00},
        {"date": (today - timedelta(days=26)).strftime("%Y-%m-%d"), "category": "Academic", "description": "Reference Books", "amount": 55.00}
    ]

    # Keep the mobile ledger on this device. This is demo/local storage, not account sync.
    saved_ledger = await preferences.get("budgetwise.mobile.ledger.v1")
    if isinstance(saved_ledger, str) and len(saved_ledger) <= 8 * 1024 * 1024:
        try:
            saved = json.loads(saved_ledger)
            if not isinstance(saved, dict):
                raise ValueError("Saved mobile ledger must be an object.")
            saved_transactions = saved.get("transactions")
            saved_balance = float(saved.get("current_balance"))
            saved_weekly_budget = float(saved.get("weekly_budget", weekly_budget))
            valid_categories = {"Groceries", "Transport", "Dining", "Utilities", "Academic", "Entertainment"}
            valid_transactions = (
                isinstance(saved_transactions, list) and len(saved_transactions) <= 5000
                and all(
                    isinstance(t, dict)
                    and isinstance(t.get("date"), str)
                    and datetime.strptime(t["date"], "%Y-%m-%d")
                    and isinstance(t.get("description"), str) and 0 < len(t["description"]) <= 200
                    and t.get("category") in valid_categories
                    and math.isfinite(float(t.get("amount"))) and 0 < float(t["amount"]) <= 1_000_000
                    for t in saved_transactions
                )
            )
            if (
                valid_transactions
                and math.isfinite(saved_balance) and -100_000_000 <= saved_balance <= 100_000_000
                and math.isfinite(saved_weekly_budget) and 0 < saved_weekly_budget <= 10_000_000
            ):
                transactions = saved_transactions
                current_balance = saved_balance
                weekly_budget = saved_weekly_budget
        except (ValueError, TypeError, json.JSONDecodeError):
            pass

    # ---------------- 1. AUTH VIEW ----------------
    auth_title = ft.Text("BudgetWise Demo", size=22, weight=ft.FontWeight.BOLD, color=ft.Colors.LIGHT_BLUE_400)
    auth_subtitle = ft.Text("Sample ledger stored on this device. Account sign-in and cloud sync are not available in this build. Do not enter a real password.", size=12, color=ft.Colors.GREY_400, text_align=ft.TextAlign.CENTER)
    username_field = ft.TextField(label="Display name (optional)", value="Demo Student", prefix_icon=ft.Icons.PERSON)
    auth_error_lbl = ft.Text("", size=12, color=ft.Colors.RED_400)

    submit_auth_text = ft.Text("Continue with demo data", size=14, weight=ft.FontWeight.BOLD)

    def handle_auth_submit(e):
        user = (username_field.value or "Demo Student").strip()[:50] or "Demo Student"
        auth_state["logged_in"] = True
        auth_state["username"] = user
        header_user_tag.value = f"Demo: {user}"
        switch_to_app()

    submit_auth_btn = ft.ElevatedButton(
        content=submit_auth_text,
        on_click=handle_auth_submit,
        bgcolor=ft.Colors.BLUE_700,
        color=ft.Colors.WHITE,
        height=45
    )
    auth_card = ft.Container(
        content=ft.Column(
            [
                ft.Icon(ft.Icons.ACCOUNT_BALANCE_WALLET, size=48, color=ft.Colors.LIGHT_BLUE_400),
                auth_title,
                auth_subtitle,
                auth_error_lbl,
                username_field,
                submit_auth_btn,
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=10
        ),
        padding=20,
        bgcolor=ft.Colors.BLUE_GREY_900,
        border_radius=12
    )
    auth_view = ft.Container(content=auth_card, alignment=ft.Alignment(0, 0), padding=8, expand=True, visible=True)

    def resize_auth(e=None):
        available = page.width or 400
        field_width = max(200, min(380, available - 96))
        username_field.width = field_width
        auth_subtitle.width = field_width
        submit_auth_btn.width = field_width
        auth_card.width = field_width + 40
        if e is not None:
            page.update()

    resize_auth()
    page.on_resize = resize_auth

    # ---------------- 2. DASHBOARD VIEW ----------------
    card_balance_val = ft.Text(f"${current_balance:,.2f} AUD", size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.LIGHT_BLUE_400)
    card_spent_val = ft.Text("$0.00 AUD", size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.RED_400)
    card_safespend_val = ft.Text("$0.00/day", size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.GREEN_400)

    def calculate_dashboard_metrics():
        today_date = datetime.now().date()
        week_start = (today_date - timedelta(days=today_date.weekday())).isoformat()
        week_end = today_date.isoformat()
        week_spent = sum(t["amount"] for t in transactions if week_start <= t["date"] <= week_end)
        remaining = weekly_budget - week_spent
        days_left = max(1, 7 - datetime.now().weekday())
        daily_safespend = max(0.0, remaining / days_left) if remaining > 0 else 0.0
        return week_spent, remaining, daily_safespend

    def update_metric_cards():
        s, r, ss = calculate_dashboard_metrics()
        card_balance_val.value = f"${current_balance:,.2f} AUD"
        card_spent_val.value = f"${s:,.2f} AUD"
        card_safespend_val.value = f"${ss:,.2f}/day"

    metrics_row = ft.Row(
        controls=[
            ft.Container(
                content=ft.Column(
                    [
                        ft.Text("BALANCE", size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.GREY_400),
                        card_balance_val
                    ],
                    spacing=4
                ),
                bgcolor=ft.Colors.BLUE_GREY_900,
                padding=16,
                border_radius=8,
                expand=1
            ),
            ft.Container(
                content=ft.Column(
                    [
                        ft.Text("WEEKLY SPENT", size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.GREY_400),
                        card_spent_val
                    ],
                    spacing=4
                ),
                bgcolor=ft.Colors.BLUE_GREY_900,
                padding=16,
                border_radius=8,
                expand=1
            ),
            ft.Container(
                content=ft.Column(
                    [
                        ft.Text("SAFESPEND", size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.GREY_400),
                        card_safespend_val
                    ],
                    spacing=4
                ),
                bgcolor=ft.Colors.BLUE_GREY_900,
                padding=16,
                border_radius=8,
                expand=1
            )
        ],
        spacing=12
    )

    ledger_rows_column = ft.Column(spacing=2, scroll=ft.ScrollMode.AUTO, expand=True)

    def refresh_ledger():
        ledger_rows_column.controls.clear()
        for t in sorted(transactions, key=lambda tx: tx["date"], reverse=True):
            row_item = ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(t["date"], size=11),
                                ft.Text(t["category"], size=12, weight=ft.FontWeight.W_500, expand=True),
                                ft.Text(f"-${t['amount']:,.2f}", size=12, color=ft.Colors.RED_400, weight=ft.FontWeight.BOLD),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.Text(t["description"], size=12, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                    ],
                    spacing=4,
                ),
                padding=ft.Padding(10, 8, 10, 8),
                bgcolor=ft.Colors.BLUE_GREY_900,
                border_radius=4
            )
            ledger_rows_column.controls.append(row_item)
        update_metric_cards()
        refresh_reports()

    tx_desc = ft.TextField(label="Transaction Note", hint_text="e.g. Woolworths groceries or Opal card", expand=3, max_length=200)
    tx_amt = ft.TextField(label="Cost (AUD)", keyboard_type=ft.KeyboardType.NUMBER, expand=1)
    tx_cat = ft.Dropdown(
        label="Category",
        options=[
            ft.dropdown.Option("Auto Categorize"),
            ft.dropdown.Option("Groceries"),
            ft.dropdown.Option("Transport"),
            ft.dropdown.Option("Dining"),
            ft.dropdown.Option("Utilities"),
            ft.dropdown.Option("Academic"),
            ft.dropdown.Option("Entertainment")
        ],
        value="Auto Categorize",
        expand=2
    )

    tx_feedback = ft.Text("", size=11, color=ft.Colors.RED_300)
    balance_input = ft.TextField(
        label="Current balance (AUD)",
        value=f"{current_balance:.2f}",
        keyboard_type=ft.KeyboardType.NUMBER,
        expand=1,
    )
    budget_input = ft.TextField(
        label="Weekly budget (AUD)",
        value=f"{weekly_budget:.2f}",
        keyboard_type=ft.KeyboardType.NUMBER,
        expand=1,
    )
    settings_feedback = ft.Text("Saved on this device only.", size=11, color=ft.Colors.GREY_400)

    async def persist_ledger():
        await preferences.set(
            "budgetwise.mobile.ledger.v1",
            json.dumps(
                {
                    "current_balance": current_balance,
                    "weekly_budget": weekly_budget,
                    "transactions": transactions,
                },
                ensure_ascii=False,
            ),
        )

    async def save_settings_click(e):
        nonlocal current_balance, weekly_budget
        try:
            new_balance = float(balance_input.value or "")
            new_budget = float(budget_input.value or "")
            if not math.isfinite(new_balance) or not -100_000_000 <= new_balance <= 100_000_000:
                raise ValueError("Current balance must be between -$100,000,000 and $100,000,000.")
            if not math.isfinite(new_budget) or not 0 < new_budget <= 10_000_000:
                raise ValueError("Weekly budget must be between $0.01 and $10,000,000.")

            current_balance = new_balance
            weekly_budget = new_budget
            settings_feedback.value = "Budget settings saved on this device."
            settings_feedback.color = ft.Colors.GREEN_400
            refresh_ledger()
            await persist_ledger()
            page.update()
        except ValueError as err:
            settings_feedback.value = str(err) if str(err) else "Enter valid numbers for both settings."
            settings_feedback.color = ft.Colors.RED_300
            page.update()
        except Exception:
            settings_feedback.value = "Could not save settings on this device. Try again."
            settings_feedback.color = ft.Colors.RED_300
            page.update()

    save_settings_btn = ft.ElevatedButton("Save setup", on_click=save_settings_click)

    async def add_tx_click(e):
        try:
            val = float(tx_amt.value or 0.0)
            desc = (tx_desc.value or "").strip()
            if not math.isfinite(val) or not 0 < val <= 1_000_000:
                tx_feedback.value = "Enter an amount from $0.01 to $1,000,000."
                page.update()
                return
            if not desc or len(desc) > 200:
                tx_feedback.value = "Add a note with 1–200 characters."
                page.update()
                return

            chosen_cat = tx_cat.value
            if not chosen_cat or chosen_cat == "Auto Categorize":
                chosen_cat = classify_expense(desc)

            new_entry = {
                "date": datetime.now().strftime("%Y-%m-%d"),
                "category": chosen_cat,
                "description": desc,
                "amount": val
            }
            transactions.append(new_entry)
            nonlocal current_balance
            current_balance -= val
            tx_feedback.value = ""

            tx_desc.value = ""
            tx_amt.value = ""
            tx_cat.value = "Auto Categorize"
            balance_input.value = f"{current_balance:.2f}"
            refresh_ledger()
            await persist_ledger()
            page.update()
        except (TypeError, ValueError):
            tx_feedback.value = "Enter a valid amount."
            page.update()
        except Exception:
            tx_feedback.value = "Could not save this transaction on this device."
            page.update()

    add_tx_btn = ft.ElevatedButton(
        content=ft.Text("Log Transaction"),
        icon=ft.Icons.ADD_CARD,
        on_click=add_tx_click,
        bgcolor=ft.Colors.BLUE_700,
        color=ft.Colors.WHITE
    )

    ledger_header = ft.Container(
        content=ft.Row(
            [
                ft.Text("Recent transactions", weight=ft.FontWeight.BOLD, size=13),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN
        ),
        padding=ft.Padding(10, 10, 10, 10),
        bgcolor=ft.Colors.BLUE_GREY_900,
        border_radius=6
    )

    ledger_container = ft.Container(
        content=ft.Column(
            [
                ledger_header,
                ledger_rows_column
            ],
            expand=True,
            spacing=4
        ),
        bgcolor=ft.Colors.BLACK,
        padding=8,
        border_radius=8,
        expand=True
    )

    dashboard_view = ft.Column(
        controls=[
            ft.Text("Financial Health & Velocity Ledger", size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.LIGHT_BLUE_300),
            metrics_row,
            ft.Text("Planning setup", size=14, weight=ft.FontWeight.BOLD),
            ft.Row([balance_input, budget_input, save_settings_btn], wrap=True),
            settings_feedback,
            ft.Row([tx_desc, tx_amt, tx_cat, add_tx_btn], wrap=True),
            tx_feedback,
            ledger_container
        ],
        spacing=12,
        expand=True,
        visible=False
    )

    # ---------------- 3. CALCULATOR VIEW ----------------
    calc_wage_input = ft.TextField(label="Contract Hourly Wage ($)", value="28.50", keyboard_type=ft.KeyboardType.NUMBER, expand=1)
    calc_hours_input = ft.TextField(label="Fortnight Hours Worked", value="44", keyboard_type=ft.KeyboardType.NUMBER, expand=1)
    calc_weeks_input = ft.TextField(label="Semester Runway (Weeks)", value="18", keyboard_type=ft.KeyboardType.NUMBER, expand=1)
    calc_output_text = ft.Text(size=12, weight=ft.FontWeight.W_500)

    def execute_advanced_calculator(e):
        try:
            w = float(calc_wage_input.value or 0.0)
            h = float(calc_hours_input.value or 0.0)
            weeks = float(calc_weeks_input.value or 0.0)
            if not all(math.isfinite(v) for v in (w, h, weeks)) or not 0 < w <= 10_000 or not 0 <= h <= 168 or not 1 <= weeks <= 52:
                raise ValueError("Use a wage up to $10,000/hr, 0–168 hours/fortnight, and a 1–52 week runway.")

            is_visa_compliant = h <= 48
            visa_badge = "Within standard 48-hour check" if is_visa_compliant else "Above standard 48-hour check"
            gross_fn = w * h
            annual_gross = gross_fn * 26
            # 2026–27 Australian resident rates; excludes Medicare levy, offsets,
            # non-resident rates and individual circumstances. ATO source:
            # https://www.ato.gov.au/tax-rates-and-codes/tax-rates-australian-residents
            if annual_gross <= 18_200:
                annual_tax = 0.0
            elif annual_gross <= 45_000:
                annual_tax = (annual_gross - 18_200) * 0.15
            elif annual_gross <= 135_000:
                annual_tax = 4_020 + (annual_gross - 45_000) * 0.30
            elif annual_gross <= 190_000:
                annual_tax = 31_020 + (annual_gross - 135_000) * 0.37
            else:
                annual_tax = 51_370 + (annual_gross - 190_000) * 0.45
            tax_withheld = annual_tax / 26
            net_fn = gross_fn - tax_withheld
            # General super guarantee rate is 12% from 1 July 2025 (ATO).
            super_fn = gross_fn * 0.12

            total_projected_net = (net_fn / 2) * weeks

            calc_output_text.value = (
                f"=== PLANNING ESTIMATE (AUD) ===\n"
                f"• Standard student-visa hours check: {visa_badge}\n"
                f"• Fortnight Gross Earnings: ${gross_fn:,.2f} AUD\n"
                f"• Estimated Resident Income Tax: -${tax_withheld:,.2f} AUD/fn\n"
                f"• Fortnight Take-Home Net: ${net_fn:,.2f} AUD\n"
                f"• Indicative Employer Super (12%): +${super_fn:,.2f} AUD\n\n"
                f"• Projected Semester Net Capital ({weeks:.0f} wks): ${total_projected_net:,.2f} AUD\n"
                f"• Indicative Weekly Net: ${net_fn / 2:,.2f} AUD/week\n\n"
                f"Estimate assumes an Australian tax resident earning the same amount for a full year. It excludes Medicare levy, offsets and other personal factors. The 48-hour check is the standard Subclass 500 limit while study is in session; exceptions and scheduled breaks apply. Verify your own tax and visa conditions."
            )
            page.update()
        except Exception as err:
            calc_output_text.value = f"Calculation error: {err}"
            page.update()

    calc_btn = ft.ElevatedButton(
        content=ft.Text("Run Simulator"),
        icon=ft.Icons.CALCULATE,
        on_click=execute_advanced_calculator,
        bgcolor=ft.Colors.BLUE_600
    )

    calculator_view = ft.Column(
        controls=[
            ft.Text("Student Financial & Compliance Calculator", size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.LIGHT_BLUE_300),
            ft.Text("Australian resident tax estimate and standard student-visa hours check. Verify rules for your circumstances.", size=12, color=ft.Colors.GREY_400),
            ft.Row([calc_wage_input, calc_hours_input, calc_weeks_input]),
            calc_btn,
            ft.Container(content=calc_output_text, bgcolor=ft.Colors.BLUE_GREY_900, padding=14, border_radius=8)
        ],
        spacing=14,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        visible=False
    )

    # ---------------- 4. REPORTS VIEW ----------------
    report_breakdown_col = ft.Column(spacing=8)
    report_summary_text = ft.Text(size=12)

    report_horizon = ft.Dropdown(
        label="Fortnight Cycle Filter",
        value="Current Fortnight",
        options=[
            ft.dropdown.Option("Current Fortnight"),
            ft.dropdown.Option("Previous Fortnight"),
            ft.dropdown.Option("All Time")
        ],
        width=280,
        on_select=lambda e: refresh_reports()
    )

    def refresh_reports():
        report_breakdown_col.controls.clear()

        recorded_cycles = sorted(list(set(get_fortnight_index(t["date"]) for t in transactions)), reverse=True)
        existing_keys = [opt.key for opt in report_horizon.options if opt.key]
        for c in recorded_cycles:
            if c not in existing_keys:
                report_horizon.options.append(ft.dropdown.Option(key=c, text=f"Fortnight {c}"))

        selected = report_horizon.value or "Current Fortnight"
        today_dt = datetime.now()
        cur_cycle = get_fortnight_index(today_dt.strftime("%Y-%m-%d"))
        prev_cycle = get_fortnight_index((today_dt - timedelta(days=14)).strftime("%Y-%m-%d"))

        if selected == "Current Fortnight":
            scoped_tx = [t for t in transactions if get_fortnight_index(t["date"]) == cur_cycle]
        elif selected == "Previous Fortnight":
            scoped_tx = [t for t in transactions if get_fortnight_index(t["date"]) == prev_cycle]
        elif selected == "All Time":
            scoped_tx = list(transactions)
        else:
            scoped_tx = [t for t in transactions if get_fortnight_index(t["date"]) == selected]

        total_spent = sum(t["amount"] for t in scoped_tx)

        if total_spent == 0 or len(scoped_tx) == 0:
            report_summary_text.value = f"No expenditure transactions logged for cycle: {selected}."
            page.update()
            return

        cat_totals = {}
        for t in scoped_tx:
            cat = t["category"]
            cat_totals[cat] = cat_totals.get(cat, 0.0) + t["amount"]

        for cat, amt in sorted(cat_totals.items(), key=lambda x: x[1], reverse=True):
            pct = amt / total_spent
            report_breakdown_col.controls.append(
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(cat, weight=ft.FontWeight.BOLD, size=12),
                                ft.Text(f"${amt:,.2f} ({pct * 100:.1f}%)", size=12, color=ft.Colors.LIGHT_BLUE_300)
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN
                        ),
                        ft.ProgressBar(value=pct, color=ft.Colors.LIGHT_BLUE_400, bgcolor=ft.Colors.BLUE_GREY_800)
                    ],
                    spacing=2
                )
            )

        top_cat = max(cat_totals.keys(), key=lambda k: cat_totals[k])
        report_summary_text.value = (
            f"• Scoped Interval: {selected}\n"
            f"• Aggregate Period Expenditure: ${total_spent:,.2f} AUD\n"
            f"• Logged Transaction Count: {len(scoped_tx)} entries\n"
            f"• Dominant Outlay Category: {top_cat} (${cat_totals[top_cat]:,.2f})"
        )
        page.update()

    reports_view = ft.Column(
        controls=[
            ft.Text("Financial Expense Reports", size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.LIGHT_BLUE_300),
            report_horizon,
            ft.Container(content=report_summary_text, bgcolor=ft.Colors.BLUE_GREY_900, padding=12, border_radius=8),
            ft.Text("Categorical Breakdown", size=14, weight=ft.FontWeight.BOLD),
            report_breakdown_col
        ],
        spacing=14,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        visible=False
    )

    # ---------------- 5. AFFORDABILITY VIEW ----------------
    afford_query_input = ft.TextField(
        label="Ask e.g. 'Can I buy an iPad for $500?' or 'MacBook for $2400'",
        hint_text="Ask your affordability query...",
        expand=True
    )
    afford_wage_input = ft.TextField(
        label="Optional net hourly pay (AUD)",
        hint_text="Leave blank to skip work-hour estimate",
        keyboard_type=ft.KeyboardType.NUMBER,
        width=260,
    )
    afford_output = ft.Text(size=12, weight=ft.FontWeight.W_400)

    def run_affordability_calc(e):
        query = (afford_query_input.value or "").strip()
        if not query:
            return

        cost = parse_purchase_amount(query)
        if cost is None:
            afford_output.value = "⚠️ Unrecognized Price: Please state an amount in AUD (e.g. $450 or 1200 AUD)."
            page.update()
            return

        if not math.isfinite(cost) or not 0 < cost <= 100_000_000:
            afford_output.value = "Enter an amount from $0.01 to $100,000,000 AUD."
            page.update()
            return
        item_name = query
        for stop in [r"can i buy", r"can i afford", r"bucks", r"aud", r"dollars", r"\$", r"\bfor\b", r"\ban\b", r"\ba\b"]:
            item_name = re.sub(stop, "", item_name, flags=re.IGNORECASE)
        item_name = re.sub(r"\b\d+(?:,\d{3})*(?:\.\d+)?\b", "", item_name).strip(" ,.-").capitalize() or "Requested Item"

        try:
            hourly_wage = float(afford_wage_input.value) if (afford_wage_input.value or "").strip() else None
            if hourly_wage is not None and (not math.isfinite(hourly_wage) or not 0 < hourly_wage <= 10_000):
                raise ValueError
        except ValueError:
            afford_output.value = "Hourly pay must be between $0.01 and $10,000 AUD, or left blank."
            page.update()
            return
        work_hours_line = f"• Work-time estimate: {cost / hourly_wage:.1f} hours at your entered net rate\n" if hourly_wage else ""
        rem_bal = current_balance - cost

        if cost < 2000.0:
            days_left = max(1, 7 - datetime.now().weekday())
            daily_ss = max(0.0, rem_bal / days_left)

            if current_balance < cost:
                verdict = "CANNOT AFFORD ⛔"
                msg = f"{item_name} (${cost:,.2f} AUD) exceeds your liquid balance (${current_balance:,.2f} AUD)."
            elif daily_ss < 30.0:
                verdict = "CAUTION 🟡"
                msg = f"{item_name} reduces remaining daily SafeSpend to ${daily_ss:,.2f}/day for {days_left} days."
            else:
                verdict = "SAFE TO BUY ✅"
                msg = f"{item_name} fits cleanly into your budget with ${daily_ss:,.2f}/day SafeSpend reserve."

            afford_output.value = (
                f"=== {verdict} (Micro Velocity Engine < $2,000) ===\n"
                f"{msg}\n\n"
                f"{work_hours_line}"
                f"• Projected Balance: ${rem_bal:,.2f} AUD\n"
                f"• Daily SafeSpend Allowance: ${daily_ss:,.2f}/day"
            )
        else:
            reserve_cutoff = (datetime.now() - timedelta(days=21)).strftime("%Y-%m-%d")
            today_key = datetime.now().strftime("%Y-%m-%d")
            emergency_reserve = sum(
                float(t["amount"]) for t in transactions
                if reserve_cutoff <= t["date"] <= today_key
            )
            surplus = rem_bal - emergency_reserve

            if current_balance < cost:
                verdict = "INSUFFICIENT CAPITAL ⛔"
                msg = f"Cannot afford {item_name}. Balance shortfall of ${cost - current_balance:,.2f} AUD."
            elif surplus < 0:
                verdict = "STRUCTURAL DEFICIT ⚠️"
                msg = f"Allocating ${cost:,.2f} AUD infringes on your 6-week safety runway (${emergency_reserve:,.2f} AUD)."
            else:
                verdict = "CAPITAL APPROVED ✅"
                msg = f"{item_name} is approved. Preserves safety runway with ${surplus:,.2f} AUD surplus."

            afford_output.value = (
                f"=== {verdict} (Macro Capital Runway Engine ≥ $2,000) ===\n"
                f"{msg}\n\n"
                f"{work_hours_line}• 21-day recorded-spend reserve: ${emergency_reserve:,.2f} AUD\n"
                f"• Post-Purchase Surplus: ${surplus:,.2f} AUD"
            )
        page.update()

    afford_calc_btn = ft.ElevatedButton(
        content=ft.Text("Evaluate"),
        icon=ft.Icons.ANALYTICS,
        on_click=run_affordability_calc,
        bgcolor=ft.Colors.LIGHT_BLUE_700
    )

    affordability_view = ft.Column(
        controls=[
            ft.Text("Affordability Decision Engine", size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.LIGHT_BLUE_300),
            ft.Text("Planning estimate from your balance and recorded spending; this is not financial advice.", size=12, color=ft.Colors.GREY_400),
            ft.Row([afford_query_input, afford_calc_btn], wrap=True),
            afford_wage_input,
            ft.Container(content=afford_output, bgcolor=ft.Colors.BLUE_GREY_900, padding=14, border_radius=8)
        ],
        spacing=14,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        visible=False
    )

    # ---------------- 6. ARCHIVES VIEW (.rcd) ----------------
    rcd_status_output = ft.Text("No archive created in this session.", size=12, color=ft.Colors.GREY_400)
    archive_picker = ft.FilePicker()

    async def pack_rcd_archive(e):
        try:
            today_date = datetime.now().date()
            week_start_date = today_date - timedelta(days=today_date.weekday())
            week_start = week_start_date.strftime("%Y-%m-%d")
            week_end = today_date.strftime("%Y-%m-%d")
            week_records = [t for t in transactions if week_start <= t["date"] <= week_end]
            total_spent = sum(float(t["amount"]) for t in week_records)
            archive_bytes = RCDFileManager.pack_weekly_data(
                username=auth_state["username"],
                week_start=week_start,
                week_end=week_end,
                transactions=week_records,
                summary_metrics={
                    "total_expenses": round(total_spent, 2),
                    "transaction_count": len(week_records),
                    "currency": "AUD",
                },
            )
            safe_user = re.sub(r"[^A-Za-z0-9_-]+", "_", auth_state["username"]).strip("_") or "student"
            saved_path = await archive_picker.save_file(
                dialog_title="Save weekly BudgetWise archive",
                file_name=f"BudgetWise_Week_{safe_user}_{today_date:%Y%m%d}.rcd",
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["rcd"],
                src_bytes=archive_bytes,
            )
            if not saved_path:
                rcd_status_output.value = "Archive save was canceled."
                rcd_status_output.color = ft.Colors.GREY_400
            else:
                rcd_status_output.value = (
                    f"Archive saved.\n\n• Records: {len(week_records)}\n"
                    f"• Size: {len(archive_bytes):,} bytes\n"
                    f"• SHA-256 checksum detects accidental corruption; it does not authenticate the sender.\n"
                    f"• Location: {saved_path}"
                )
                rcd_status_output.color = ft.Colors.GREEN_400
            page.update()
        except Exception:
            rcd_status_output.value = "Could not save the archive. Check file-picker permissions and try again."
            rcd_status_output.color = ft.Colors.RED_400
            page.update()

    export_rcd_btn = ft.ElevatedButton(
        content=ft.Text("Export Current Week .rcd"),
        icon=ft.Icons.LOCK,
        on_click=pack_rcd_archive,
        bgcolor=ft.Colors.TEAL_700
    )

    archive_view = ft.Column(
        controls=[
            ft.Text(".rcd Financial Archive Container", size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.LIGHT_BLUE_300),
            ft.Text("Save a compressed weekly ledger with a SHA-256 checksum for accidental-corruption checks.", size=12, color=ft.Colors.GREY_400),
            export_rcd_btn,
            ft.Container(content=rcd_status_output, bgcolor=ft.Colors.BLUE_GREY_900, padding=14, border_radius=8)
        ],
        spacing=14,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        visible=False
    )

    # ---------------- NAVIGATION & SHELL ----------------
    app_views = [dashboard_view, calculator_view, reports_view, affordability_view, archive_view]

    def on_nav_change(e):
        idx = int(e.control.selected_index)
        for i, v in enumerate(app_views):
            v.visible = (i == idx)
        page.update()

    nav_bar = ft.NavigationBar(
        selected_index=0,
        on_change=on_nav_change,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.DASHBOARD, label="Dashboard"),
            ft.NavigationBarDestination(icon=ft.Icons.CALCULATE, label="Calculator"),
            ft.NavigationBarDestination(icon=ft.Icons.BAR_CHART, label="Reports"),
            ft.NavigationBarDestination(icon=ft.Icons.CHAT_BUBBLE, label="Affordability"),
            ft.NavigationBarDestination(icon=ft.Icons.ARCHIVE, label="Archives"),
        ]
    )

    header_user_tag = ft.Text("Not Logged In", size=12, color=ft.Colors.LIGHT_BLUE_300)

    def logout_click(e):
        auth_state["logged_in"] = False
        nav_bar.visible = False
        for v in app_views:
            v.visible = False
        auth_view.visible = True
        header_user_tag.value = "Not Logged In"
        page.update()

    logout_btn = ft.IconButton(icon=ft.Icons.LOGOUT, tooltip="Logout", on_click=logout_click)

    app_header = ft.Row(
        [
            ft.Row([
                ft.Icon(ft.Icons.MONETIZATION_ON, color=ft.Colors.LIGHT_BLUE_400, size=24),
                ft.Text("BudgetWise AI", size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.LIGHT_BLUE_400),
            ]),
            ft.Row([header_user_tag, logout_btn])
        ],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        wrap=True,
    )

    content_area = ft.Container(
        content=ft.Stack([
            auth_view,
            dashboard_view,
            calculator_view,
            reports_view,
            affordability_view,
            archive_view
        ]),
        expand=True
    )

    def switch_to_app():
        auth_view.visible = False
        nav_bar.visible = True
        dashboard_view.visible = True
        refresh_ledger()
        page.navigation_bar = nav_bar
        page.update()

    page.add(
        app_header,
        ft.Divider(height=1),
        content_area
    )

    refresh_reports()

if __name__ == "__main__":
    ft.app(target=main)
