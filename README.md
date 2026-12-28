<div align="center">

  <img src="assets/BudgetWise_AI_logo.png" alt="BudgetWise AI Logo" width="108" height="108" />

# BudgetWise AI

**A student budgeting app I built to track daily spending, check if you can actually afford something, and survive a fortnightly budget.**

<p>
  <a href="https://github.com/specrthyahskod/BudgetWise-AI/releases/latest"><strong>Download for Windows (v2.2.8)</strong></a>
  &nbsp;&bull;&nbsp;
  <a href="https://budgetwise-ai-o4xs.onrender.com"><strong>Live Web Demo</strong></a>
  &nbsp;&bull;&nbsp;
  <a href="https://budgetwiseai.site.je/plans/index.html"><strong>Plans</strong></a>
  &nbsp;&bull;&nbsp;
  <a href="docs/TECHNICAL.md"><strong>Technical Breakdown</strong></a>
</p>

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB.svg?style=flat&logo=python)](https://python.org)
[![PyQt5](https://img.shields.io/badge/Desktop-PyQt5-41CD52.svg?style=flat&logo=qt)](https://riverbankcomputing.com/software/pyqt/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688.svg?style=flat&logo=fastapi)](https://budgetwise-ai-o4xs.onrender.com/docs)
[![Flutter / Flet](https://img.shields.io/badge/Mobile-Flet%20%2F%20Flutter-02569B.svg?style=flat&logo=flutter)](https://flet.dev)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## Why I Built This

Most budgeting apps assume you have a steady monthly salary and want you to link your bank account. That didn't fit how international students or part-time shift workers actually manage money—hours change every fortnight, exchange rates move, and it's easy to spend too much in week one and run short before payday.

I built **BudgetWise AI** as a high school capstone project (with my coding group **Oak Technologies**) to make something simple, local, and actually useful day to day.

---

## Demo Video

Watch the walkthrough on YouTube: **[youtu.be/FjMzATw7QVk](https://youtu.be/FjMzATw7QVk)** (or local file: **[docs/media/budgetwise-demo.mp4](docs/media/budgetwise-demo.mp4)**).

---

## What It Can Do

### Free Desktop App (Everything Core)
- **Try Demo Mode:** Click **Try Demo (Sample Data)** on the login screen to explore the app right away with fake student transactions—no account needed.
- **Remember Me Login:** Local accounts with salted PBKDF2-SHA256 password hashing and an optional **Remember me** checkbox so you don't have to sign in every time.
- **Finola Affordability Check:** A slide-out chat panel where you can ask things like *"Can I buy headphones for $180 AUD?"* It compares the price against your logged balance and recent spending.
- **14-Day Spending Forecast:** Uses ordinary least-squares (OLS) regression to estimate whether your current daily spending pace keeps you under budget for the fortnight.
- **International Student Tools:**
  - Currency converter (live exchange rates from `open.er-api.com`, with local caching and bundled fallback rates)
  - Australian student-visa work-hour reference tracker (48h / 14-day baseline during study periods)
  - Study/Work workload matrix (manual courses or optional Gemini API timetable scanning)
  - Simplified Australian resident tax estimator (2026–27 brackets)
- **`.rcd` Weekly Archives:** Save weekly snapshots as compressed, SHA-256 checksum-checked `.rcd` files that can be opened in the built-in viewer.
- **1-Click In-App Auto-Updater:** Checks GitHub Releases on launch, downloads the new installer, verifies its SHA-256 checksum, and installs it silently without sending you to a browser.
- **1-Click Feedback Button:** Opens GitHub Issues straight from the sidebar to report bugs or suggest features.

### Optional Premium Toolkit (`$1.99/yr` or `$5` Lifetime)
When you unlock Premium through [budgetwiseai.site.je/plans/index.html](https://budgetwiseai.site.je/plans/index.html), 4 extra buttons show up right in the left sidebar:
- **Daily Safe Spend:** Shows how much you can safely spend per remaining day in your cycle, plus a quick *"If I spend $X today…"* simulator.
- **Subscription Radar:** Scans your logged expenses for recurring bills (Spotify, Netflix, Gym, Rent, Phone, etc.) and estimates their yearly cost.
- **Savings Goal:** Enter a target (like a flight home) to see a progress bar and how many extra work shifts cover the gap.
- **Category Export:** Ranks your top spending categories and exports your cycle to CSV for Excel or Google Sheets.

*(Want to support the project with a quick tip instead? You can also find me on **[Buy Me a Coffee](https://buymeacoffee.com/lunarlord74)**.)*

---

## Try It Out

### 1. Download for Windows (Recommended)
1. Grab the latest installer from **[GitHub Releases](https://github.com/specrthyahskod/BudgetWise-AI/releases/latest)**.
2. Run `BudgetWiseAI-Setup-2.2.8.exe` (it installs per-user under Local AppData—no admin rights needed).
3. Click **Try Demo (Sample Data)** or create a local account.

*(If Windows SmartScreen warns about an unsigned indie app, click **More info → Run anyway**.)*

### 2. Try the Web API Demo
Open **[budgetwise-ai-o4xs.onrender.com](https://budgetwise-ai-o4xs.onrender.com)** to test the expense categorizer, spending risk check, and fortnight forecaster right in your browser.

### 3. Run From Source
```bash
git clone https://github.com/specrthyahskod/BudgetWise-AI.git
cd BudgetWise-AI

python -m venv .venv
.\.venv\Scripts\Activate.ps1   # On Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

---

## What's Inside the Repo

- `main.py`, `pages/`, `widgets/` — PyQt5 desktop app, login, dashboard, calculator, tax tool, and Premium tools
- `models/` — OLS forecaster, affordability analyzer, expense classifier, and `.rcd` archive format
- `utils/` — Data manager, password hashing, currency fetcher, session manager, and auto-updater
- `backend/` — FastAPI cloud engine (`app.py`) and local password-reset daemon
- `mobile/` — Flet/Flutter Android app (built automatically via GitHub Actions)
- `plans/` & `website/` — Self-contained Buy Me a Coffee pricing page (`$1.99/yr` · `$5` Lifetime) and portfolio site
- `.github/workflows/` — Automated Windows installer and Android APK release builds

For a deeper look at every formula, algorithm, security choice, and build script, read **[docs/TECHNICAL.md](docs/TECHNICAL.md)**.

---

## Honest Note

This is a student-built budgeting prototype. Tax estimates, exchange rates, affordability verdicts, and visa work-hour references are simplified estimates—always double-check important numbers against official sources (like the ATO or Home Affairs).

Licensed under the **MIT License** — built by **Riddhiman Datta**.
