# BudgetWise AI — Anna App

Local-first Anna App (`schema: 4`, `static-spa`, zero external origins) bringing BudgetWise AI's core deterministic student budgeting tools directly into Anna:

- **Dashboard & Fortnightly Tracker:** Accrued budget, expenses, safe balance after emergency vault, spend progress bar, auto-categorized transaction log, and JSON export.
- **14-Day OLS Spend Velocity Forecaster:** Cumulative Ordinary Least Squares regression with an inline SVG chart projecting Day-14 spend and end balance.
- **Finola Purchase Safety Check:** Evaluates proposed purchases against safe balance, emergency vault, work hours required, and visa cap impact.
- **Student Visa Hours (48h / 14d) & 2026–27 AU Tax Estimator:** Subclass 500 reference tracker and simplified resident tax brackets with 12% super estimate.
- **Cycle Setup:** Configure hourly wage, hours worked, extra allowance, emergency vault reserve, and current fortnight day. Stored privately in `anna.storage` (with `localStorage` fallback in standalone preview).

## Validate & Publish

```bash
cd anna-app
anna-app validate --strict
anna-app publish
anna-app apps submit-review budgetwise-ai
```
