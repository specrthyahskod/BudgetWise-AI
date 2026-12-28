# BudgetWise AI — Technical Documentation

This document collects architecture details, packaging instructions, and release history so the main [README](../README.md) stays focused on getting started quickly.

---

## Architecture Overview

* **Desktop client (`main.py`, `pages/`, `widgets/`):** PyQt5 GUI with local user accounts (`users.xlsx` hashed with PBKDF2-SHA256), per-user financial data (`user_data.json` with atomic writes), and an optional in-memory **Demo Mode** (`Try Demo (Sample Data)` on the login screen).
* **Mobile client (`mobile/`):** Flet/Flutter Android & web build running a local demo mode (no cloud sync or account auth).
* **Cloud API (`backend/app.py`):** FastAPI service exposing stateless endpoints for transaction classification, spending risk checks, fortnightly OLS forecasting, and simplified Australian resident tax estimates.
* **Local reset relay (`server.js`, `backend/socket_idi_server.py`):** Express relay talking to the loopback socket daemon (`127.0.0.1:9999`) with rate limiting and strict payload validation.

## Core Models & Formats

* **Expense classifier (`models/ai_engine.py`):** TF-IDF + Multinomial Naive Bayes pipeline (`scikit-learn`), serialized with `joblib`.
* **Fortnight spending forecaster (`models/fin_math_model.py`):** Ordinary least-squares (OLS) linear trend fit over daily expenses to project cycle spend and safe daily limit.
* **Affordability analyzer (`models/affordability_analyser.py`):** Compares proposed purchases against recorded balance and recent spending history.
* **`.rcd` weekly archives (`models/rcd_format.py`):** Gzip-compressed JSON prefixed with a 5-byte `BWRCD` signature and SHA-256 checksum (detects accidental corruption; not a digital signature), with bounded decompression limits.

## Technologies

* **Languages:** Python 3.11+, JavaScript (Node.js)
* **UI:** PyQt5 (Desktop), Flet / Flutter (Mobile & Web)
* **Backend:** FastAPI, Uvicorn, Pydantic, Express 5
* **ML & Data:** Scikit-Learn, NumPy, Pandas, Joblib, OpenPyXL
* **Packaging & CI:** PyInstaller, Inno Setup 7, GitHub Actions

## Local Development

```bash
git clone https://github.com/specrthyahskod/BudgetWise-AI.git
cd BudgetWise-AI

python -m venv .venv
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# Linux/macOS
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt

# Run desktop client
python main.py

# Run FastAPI backend
uvicorn backend.app:app --reload
```

## Building the Windows Installer (Inno Setup 7)

Install [Inno Setup 7](https://jrsoftware.org/isinfo.php). From PowerShell at the repository root:

```powershell
winget install --id JRSoftware.InnoSetup.7 -e -s winget -i
python -m pip install -r requirements-build.txt
.\scripts\build_windows.ps1 -Version "2.2.1"
```

The script removes root `dist/` and `build/`, compiles `dist/BudgetWise AI.exe`, and packages `dist/installer/BudgetWiseAI-Setup-2.2.1.exe` as a per-user install under Local AppData (uninstalling preserves account/ledger data stored in AppData).

## Changelog

### v2.2.1
* Published API documentation and status page: https://budgetwiseai.site.je/api/

### v2.2.0
* **Portable Binary Deployment & Frozen Environment Hardening:** Re-architected desktop packaging to a single-file PyInstaller executable (`--onefile`, `--windowed`) with `get_resource_path()` (`_MEIPASS` fallback) and bundled `sklearn` C-extensions.
* **Standalone `.rcd` Viewer & Shell Association:** Added `RCDViewerWindow` with SHA-256 verification and JSON/CSV export, plus Windows shell association (`BudgetWise.RCDViewer.1`).
* **Data Layer Decoupling:** Refactored `pages/reports.py` and `main.py` interfaces and connected exports to `UserDataManager`.

### v2.1.0
* Added `AffordabilityChatPanel` slide-out sidebar (Finola) with regex price parsing and micro/macro affordability checks.
* Added `/api/v1/affordability/analyze` planning endpoint and updated `FinancialReportPage` with weekly `.rcd` exports.

### v2.0.0
* Migrated cloud backend to FastAPI with OpenAPI docs.
* Added OLS regression fortnightly trajectory forecasting and Australian student visa work-hour reference checks.
