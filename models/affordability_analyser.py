import pandas as pd
import math
from datetime import datetime, timedelta
from typing import Dict, Any

class AffordabilityAnalytics:
    """Evaluates purchase safety against current income, and past expenditure history"""

    def __init__(self, current_balance: float, hourly_net_wage: float | None = None):
        self.current_balance = float(current_balance)
        self.hourly_net_wage = float(hourly_net_wage) if hourly_net_wage is not None else None

    def evaluate(self, item_name: str, cost: float, transactions_df: pd.DataFrame) -> Dict[str, Any]:
        cost = float(cost)
        if not math.isfinite(cost) or cost <= 0 or not math.isfinite(self.current_balance):
            raise ValueError("Purchase amount and balance must be finite; purchase amount must be positive.")
        if self.hourly_net_wage is not None and (not math.isfinite(self.hourly_net_wage) or self.hourly_net_wage <= 0):
            raise ValueError("Hourly take-home pay must be a finite positive amount.")
        now = datetime.now()
        work_hours_needed = cost / self.hourly_net_wage if self.hourly_net_wage else None
        is_capital_purchase = (cost >= 2000.0)
        history = transactions_df.copy() if transactions_df is not None else pd.DataFrame()
        if not history.empty and {"date", "amount"}.issubset(history.columns):
            history["date"] = pd.to_datetime(history["date"], errors="coerce")
            history["amount"] = pd.to_numeric(history["amount"], errors="coerce")
            history = history.dropna(subset=["date", "amount"])
            history = history[(history["amount"] >= 0) & (history["date"] <= now)]
        else:
            history = pd.DataFrame(columns=["date", "amount"])

        if not is_capital_purchase:
            start_of_week = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
            week_df = history[history["date"] >= start_of_week]
            weekly_spent = week_df["amount"].sum() if not week_df.empty else 0.0
            days_left_in_week = max(1, 7 - now.weekday())
            remaining_liquidity = self.current_balance - cost
            daily_safespend_after = max(0.0, remaining_liquidity / days_left_in_week)

            if remaining_liquidity < 0:
                verdict = "INSUFFICIENT BALANCE ⛔"
                explanation = f"The purchase exceeds the recorded available balance by ${abs(remaining_liquidity):,.2f}."
            elif week_df.empty:
                verdict = "LIMITED HISTORY ⚠️"
                explanation = f"The purchase fits the recorded balance, but no current-week expenses are logged to compare against. Remaining after purchase: ${remaining_liquidity:,.2f}."
            else:
                observed_daily_spend = weekly_spent / max(1, min(7, now.weekday() + 1))
                verdict = "CAUTION ⚠️" if daily_safespend_after < observed_daily_spend else "AFFORDABLE ESTIMATE ✅"
                explanation = (
                    f"After purchase, recorded balance is ${remaining_liquidity:,.2f} and the daily allowance is "
                    f"${daily_safespend_after:,.2f} for the rest of this week. This compares against logged spending only."
                )

            return {
                "horizon": "Current-week planning estimate",
                "verdict": verdict,
                "cost": cost,
                "work_hours": work_hours_needed,
                "explanation": explanation,
                "projected_balance": remaining_liquidity,
                "detail_metric": f"Daily allowance after purchase: ${daily_safespend_after:,.2f}/day; current-week logged spend: ${weekly_spent:,.2f}"
            }

        else:
            three_weeks_ago = now - timedelta(days=21)
            past_3w_df = history[history["date"] >= three_weeks_ago]
            recorded_reserve = float(past_3w_df["amount"].sum())
            surplus_after_purchase = self.current_balance - (cost + recorded_reserve)

            if self.current_balance < cost:
                verdict = "INSUFFICIENT FUNDS ⛔"
                explanation = (
                    f"Cannot afford '{item_name}' (${cost:,.2f}). Total available balance is ${self.current_balance:,.2f}. "
                    f"Shortfall: ${abs(self.current_balance - cost):,.2f}."
                )
            elif past_3w_df.empty:
                verdict = "LIMITED HISTORY ⚠️"
                explanation = "The purchase fits the recorded balance, but a three-week reserve cannot be estimated because no recent expenses are logged."
            elif surplus_after_purchase < 0:
                verdict = "STRUCTURAL DEFICIT ⚠️"
                explanation = (
                    f"Purchasing '{item_name}' leaves less than the ${recorded_reserve:,.2f} recorded-spend reserve "
                    f"from the last 21 days. This estimate includes only expenses logged in the app."
                )
            else:
                verdict = "CAPITAL APPROVED ✅"
                explanation = (
                    f"The recorded balance covers the purchase and the last-21-day spending reserve of ${recorded_reserve:,.2f}. "
                    f"Uncommitted amount after that reserve: ${surplus_after_purchase:,.2f}. This is a planning estimate."
                )

            return {
                "horizon": "21-day recorded-spend estimate",
                "verdict": verdict,
                "cost": cost,
                "work_hours": work_hours_needed,
                "explanation": explanation,
                "projected_balance": self.current_balance - cost,
                "detail_metric": f"Last-21-day recorded expenses: ${recorded_reserve:,.2f}"
            }
