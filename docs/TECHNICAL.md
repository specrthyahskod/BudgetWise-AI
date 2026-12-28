# BudgetWise AI — Technical Breakdown

This is the behind-the-scenes write-up of how I actually built **BudgetWise AI** (`v2.2.8`), including the math, algorithms, security choices, key functions, and build pipeline. If you just want to download or try the app, check the main [README](../README.md).

---

## 1. Overall Architecture

The project is split into five main parts so each piece stays manageable:

1. **Desktop App (`main.py`, `pages/`, `widgets/`):** PyQt5 GUI with local accounts, demo mode, sidebar tools, Finola affordability panel, and unlockable Premium dialogs.
2. **Core Models (`models/`, `varying_average_velocity.py`):** Reusable Python classes for forecasting, affordability checks, expense classification, and `.rcd` file packing.
3. **Utilities (`utils/`):** Atomic JSON saves, PBKDF2-SHA256 account storage, currency rate caching, `Remember me` session handling, and the GitHub Releases auto-updater.
4. **Cloud & Payment Backends (`backend/app.py`, `server.js`, `plans/`):**
   - `backend/app.py` (FastAPI) exposes stateless prediction and forecasting endpoints plus a simple interactive web demo.
   - `server.js` (Express 5) handles Stripe Checkout session creation, raw-body webhook signature verification, and the rate-limited password-reset relay.
5. **Mobile & Web (`mobile/`, `website/`):** Flet/Flutter Android APK built on GitHub Actions, plus the portfolio page (`website/index.html`) and self-contained Stripe pricing page (`plans/index.html`).

---

## 2. Core Algorithms & Math

### A. 14-Day Spending Forecast — Ordinary Least Squares (OLS)
- **File:** `models/fin_math_model.py`
- **Class / Functions:** `FinancialMathModel.calculate_spend_velocity()`, `forecast_end_of_fortnight()`, `evaluate_use_case()`
- **How it works:**
  1. Converts logged daily expenses into a cumulative spend array `cumulative_expenses = np.cumsum(daily_expenses)` from day `1` to `current_day`.
  2. Builds the design matrix $X = [\text{day}, 1]$ and fits a straight line $y = m \cdot \text{day} + c$ using `np.linalg.lstsq`.
  3. The slope $m$ is the daily burn rate.
  4. **Day-1 edge case I caught:** On day 1, `lstsq` solves a single equation $m + c = y$ with minimum norm ($m = c = y/2$), which cuts the burn rate in half. I fixed this by returning `(cumulative_expenses[0], 0.0)` when `current_day == 1`.
  5. Projects total fortnight spend as:
     `projected_total = current_expenses + burn_rate * days_remaining`
  6. Computes `safe_daily_limit = max((accrued_budget - current_expenses) / days_remaining, 0.0)` and flags `is_solvent = projected_total <= accrued_budget`.
  7. In `evaluate_use_case(case_id=1, ...)`, warnings are tied directly to `is_solvent` instead of always returning `APPROVED`.

### B. Exponentially Weighted Moving Average (EWMA)
- **File:** `varying_average_velocity.py`
- **Functions:** `calculate_ewma(samples, alpha)`, `calculate_projected_energy(...)`
- **How it works:**
  $$\text{EWMA}_t = \alpha \cdot x_t + (1 - \alpha) \cdot \text{EWMA}_{t-1}$$
  Gives more weight to recent spending days so sudden spikes (or quiet weeks) show up faster than a plain mean. Input checks reject empty lists, invalid `alpha` values outside `(0, 1]`, and `t_target < t_current`.

### C. Automatic Expense Categorization (TF-IDF + Naive Bayes)
- **Files:** `models/ai_engine.py`, `finma_training_model.py`
- **Classes / Functions:** `StudentAIEngine.predict_category()`, `generate_financial_dataset()`, `train_and_save_model()`
- **How it works:**
  - `finma_training_model.py` generates a reproducible (`random.seed(42)`) dataset of student merchants across 6 categories (`Food`, `Education`, `Transport`, `Shopping`, `Entertainment`, `Income`) with case and prefix/suffix variations.
  - Fits a `scikit-learn` pipeline using `TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)` and `ComplementNB(alpha=0.1)`. Using character n-grams helps match messy or partial store names (like typos or `"Online UberEats AUD"`).
  - Evaluated with an 80/20 stratified train/test split (`Test Accuracy`).
  - `StudentAIEngine.predict_spending_risk()` also scores a single purchase from 0–100 based on how much of your remaining balance and daily allowance it consumes.

### D. Micro / Macro Affordability Analyzer (Finola)
- **File:** `models/affordability_analyser.py`
- **Class / Method:** `AffordabilityAnalytics.evaluate(item_name, cost, transactions_df)`
- **How it works:**
  - **Under $2,000 (Micro / short-term):** Compares remaining balance after purchase against the rest of the current week's daily allowance and logged weekly spending.
  - **$2,000+ (Macro / capital purchase):** Checks whether your balance covers both the item *and* a 21-day recorded-spend reserve.
  - If there isn't enough logged history, it honestly returns `LIMITED HISTORY` instead of making up a number. Work-hours cost is only calculated when a real take-home hourly wage is provided.

### E. Simplified Australian Resident Tax Estimator (2026–27)
- **File:** `widgets/student_tax.py` (and `/api/tax/calculate` in `backend/app.py`)
- **How it works:** Scales fortnightly gross pay to annual (`* 26`), applies progressive 2026–27 Australian resident brackets (`$0` up to `$18,200`, `15%`, `30%`, `37%`, `45%`) and 12% superannuation reference, then converts back to fortnightly figures. (Excludes Medicare levy, offsets, and individual treaty rules—labeled clearly as an estimate.)

### F. Study / Work Workload Matrix
- **File:** `widgets/study_dialog.py`
- **Classes / Functions:** `AIRoutineAnalyzer` (`QThread`), `StudyShiftMatrixDialog.calculate_matrix()`
- **How it works:**
  - Users can add courses manually or upload a timetable image (optional Gemini API call using detected `mimetypes.guess_type()` so `.png`/`.webp`/`.jpg` all work).
  - Multiplies credit load by difficulty (`Core STEM: 1.6x`, `STEM Analytics: 1.4x`, `Theory: 1.0x`, `Elective: 0.75x`) and an exam-soon multiplier (`1.35x`).
  - Adds work hours and compares the total against a 140 hr/fortnight capacity to flag `Optimal`, `Moderate`, or `HIGH BURNOUT` risk.

### G. Safe Expression Calculator
- **File:** `pages/calculator.py`
- **Function:** `_evaluate_arithmetic(expression)`
- **How it works:** Instead of calling Python's dangerous `eval()`, it parses expressions with `ast.parse(..., mode="eval")` and only allows numeric constants, unary `+/-`, and binary `+ - * /` with recursion depth capped at `30`, expression length capped at `100`, and magnitude capped at `1e15`.

---

## 3. Data Storage, Security & File Formats

### Password Hashing (`utils/excel_manager.py`)
- `_hash_password()` hashes passwords with **PBKDF2-SHA256** (`310_000` rounds) and a random 16-byte salt per user (`secrets.token_bytes(16)`).
- `_password_matches()` compares digests in constant time using `hmac.compare_digest()` and upgrades legacy plaintext records automatically on successful login.
- Workbooks are always closed in `try`/`finally` blocks, and `update_user_password()` accepts an explicit `filepath` so the socket reset daemon doesn't mutate module globals across threads.

### Atomic JSON Saves & Encoding Fix (`utils/user_data_manager.py`, `pages/home.py`)
- `UserDataManager.save_data()` writes to a temporary file in the same directory, calls `flush()` + `os.fsync()`, and swaps it in with `os.replace()` so a crash mid-write won't corrupt your budget data.
- `load_data()` explicitly uses `encoding="utf-8"` to prevent Windows code-page corruption on flag emojis (like `"India 🇮🇳"`).
- `normalize_country_name()` automatically repairs previously mojibaked country strings stored in older profiles.

### `.rcd` Weekly Archive Format (`models/rcd_format.py`)
- Binary layout: `[5-byte magic "BWRCD"] [32-byte SHA-256 of compressed payload] [gzipped UTF-8 JSON]`.
- The SHA-256 checksum detects accidental corruption or incomplete files (it's an integrity check, not a digital signature).
- `unpack_file()` enforces strict limits (`64 MB` compressed, `32 MB` decompressed) using `zlib.decompressobj` to prevent decompression-bomb payloads.

### In-App Auto-Updater (`utils/updater.py`, `main.py`)
- `check_for_update()` checks `https://api.github.com/repos/specrthyahskod/BudgetWise-AI/releases/latest` on a daemon thread so startup never freezes.
- `_find_release_assets()` locates both `BudgetWiseAI-Setup-<version>.exe` and its `.exe.sha256` file.
- `download_and_verify_update()` enforces HTTPS, streams with progress callbacks, checks the **SHA-256 digest** before saving, and deletes `.part` files if verification fails.
- `launch_silent_installer()` launches Inno Setup with `/SILENT /CLOSEAPPLICATIONS /NORESTART`, upgrading in place while preserving user data in AppData.

### Premium Tools & Web Checkout Connector (`widgets/premium_dialog.py`, `server.js`, `plans/`)
- Clicking **Upgrade Plan** opens `UpgradePlanDialog`, which lists the 4 feature names and links to `https://budgetwiseai.site.je/plans/index.html` (overridable via `BUDGETWISE_PLANS_URL`).
- On `server.js`:
  - `POST /api/create-checkout-session` uses server-side Stripe Price IDs (never trusts prices sent from the browser).
  - `POST /api/webhook/stripe` uses `express.raw()` **before** `express.json()` so Stripe webhook signature verification works properly.
  - `GET /api/checkout-session/:id` validates the session ID format and returns safe receipt metadata for `plans/success.html` and desktop activation.
- Once activated, `pages/home.py` saves `is_premium` and reveals 4 individual sidebar buttons:
  - `SafeSpendDialog` — daily safe spend + purchase simulator
  - `SubscriptionRadarDialog` — keyword-based recurring expense scan + annualized estimate
  - `SavingsGoalDialog` — progress bar + extra work shifts required
  - `CategoryExportDialog` — category totals + CSV export
- Also supports a single-use owner redeem code validated via SHA-256 digest (`verify_redeem_code()`) so plaintext codes are never stored in source control.

---

## 4. Packaging & Automated CI/CD

### Windows Installer (`.github/workflows/release-windows.yml`)
Triggered automatically whenever a `v*` tag is pushed (or via `workflow_dispatch`):
1. Runs on `windows-latest`, installs Python dependencies and Inno Setup 7.
2. Runs `scripts/build_windows.ps1 -Version <tag>` using `build_config.spec` (bundling `assets/BudgetWise_AI_logo.ico`) and `installer/BudgetWiseAI.iss`.
3. Generates a `.sha256` checksum for `BudgetWiseAI-Setup-<version>.exe`.
4. Publishes both files to **GitHub Releases** automatically via `softprops/action-gh-release`.

### Android APK (`.github/workflows/build-apk.yml`)
Runs on pushes to `main` using pinned Flet (`0.86.5`) and Flutter (`3.44.8`) versions, picks up `mobile/assets/icon.png`, verifies the produced `.apk` is non-empty, and uploads it as a build artifact.

---

## 5. Local Development & Tests

```bash
# Desktop app
python main.py

# FastAPI backend
uvicorn backend.app:app --reload

# Node.js payment & reset relay server tests
npm test

# Retrain expense classifier (reproducible seed)
python finma_training_model.py

# Build Windows installer locally (requires Inno Setup 7)
.\scripts\build_windows.ps1 -Version "2.2.8"
```
