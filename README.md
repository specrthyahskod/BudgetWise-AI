<div align="center">

  <img src="assets/BudgetWise_AI_logo.png" alt="BudgetWise AI Logo" width="120" height="120" />

# BudgetWise AI v2.2.0 (Windows Standalone App release)
  
  **Cross-Platform Financial Assistant and Financial Stability Engine for International Students studying on a budget.**

  [![FastAPI Status](https://img.shields.io/badge/API-FastAPI%200.110+-009688.svg?style=flat&logo=fastapi)](https://budgetwise-ai-mobile.onrender.com/docs)
  [![Flutter / Flet Engine](https://img.shields.io/badge/UI-Flet%200.86+-02569B.svg?style=flat&logo=flutter)](https://flet.dev)
  [![Build Status](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-2088FF.svg?style=flat&logo=githubactions)](https://github.com)
  [![Python](https://img.shields.io/badge/Python-3.11+-3776AB.svg?style=flat&logo=python)](https://python.org)
  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

  [Live BudgetWiseAI Financial Model API](https://budgetwise-ai-o4xs.onrender.com)
  [BudgetWise AI API Documentation](https://budgetwise-ai-o4xs.onrender.com/docs)  

</div>

---

## 📌 Overview

**BudgetWise AI** is a student budgeting prototype for recording expenses, exploring spending patterns, and exporting local financial records. It includes desktop account sign-in and a mobile demo mode; the mobile build does not provide account authentication or cloud sync. Financial, tax, currency, and visa outputs are estimates and must be checked against current official sources.

Available natively on desktop via PyQt5 and mobile via Flet/Flutter, underpinned by a fault-tolerant microservice inference API deployed on Render 1D.

---

## SETUP INSTRCTIONS: 

[Click here to download the app (Windows 11+/Linux)](https://github.com/specrthyahskod/BudgetWise-AI/releases/download/application/Win-standalone_app32.zip)

# NOTES:
- Download and extract the .zip file.
- Open the extracted BudgetWise AI folder.
- Right-click BudgetWise AI.exe ---> Send to---> Desktop(create shortcut).

---

## ✨ Core Features

* **Currency and work-hour references:** Shows cached or live foreign-exchange rates and a limited Australian student-visa hours reference. These tools do not determine legal compliance.
* **Planning tax estimates:** Provides simplified calculations for selected countries. Residency, local taxes, levies, deductions, and individual visa or treaty conditions can change actual outcomes.
* **Automated Transaction Categorization Pipeline:** Multi-class classification engine leveraging Scikit-Learn pipelines and Naive Bayes inference to map unstructured transaction payloads into standardized budgetary sectors.
* **Affordability estimates:** Compares a proposed purchase with the available budget and recently recorded spending. Results are limited by missing or incomplete entries.
* **`.rcd` archives:** Weekly compressed JSON records use a 5-byte `BWRCD` signature and SHA-256 checksum. The checksum detects accidental corruption; it is not a digital signature and does not prove that an archive is authentic.
* **Fortnight spending forecast:** Fits an ordinary least-squares trend to daily recorded expenses and projects remaining cycle spend.
* **Multi-Platform Deployment Architecture:**
  * **Desktop:** Standalone, single-file Windows PE binary (`.exe`) compiled via PyInstaller with bundled scikit-learn models and runtime asset resolvers.
  * **Mobile:** Android APK compiled via Flutter runtime and the Serious Python bridge.
  * **Cloud Infrastructure:** Asynchronous FastAPI service on Render providing OpenAPI/Swagger specs and stateless inference endpoints.

---

## 🚀 Technologies & Libraries

* **Core Language:** Python 3.11+
* **User Interfaces:** PyQt5 (Desktop), Flet / Flutter (Mobile & PWA)
* **Backend Framework:** FastAPI, Uvicorn, Pydantic
* **Machine Learning & Analytics:** Scikit-Learn, NumPy, Pandas, Joblib
* **Data Serialization & Cryptography:** Gzip compression, Hashlib (SHA-256), Custom Binary Stream Structs (`.rcd`)
* **Data Visualization:** Matplotlib
* **External APIs:** Gemini API, REST Countries v3.1, Open Exchange Rates
* **Packaging & Tooling:** PyInstaller, Winreg Shell Integration, GitHub Actions, Android NDK

---

## 📝 Changelogs

### v2.2.1
**BudgetWise AI API Documentation and Status Page:** https://budgetwiseai.site.je/api/

### v2.2.0 (Latest Release)
* **Portable Binary Deployment & Frozen Environment Hardening:**
  * Re-architected desktop packaging to a zero-dependency, single-file executable (`--onefile`, `--windowed`) using a declarative PyInstaller `.spec` manifest.
  * Implemented `get_resource_path()` using `getattr(sys, "_MEIPASS", ...)` fallback mechanics to ensure deterministic resolution of logos, textures, and serialized models from isolated extraction environments.
  * Eliminated runtime DLL loader failures (`python313.dll`) by ensuring monolithic bundling of the CPython runtime, PyQt5 bindings, and C-extension binaries (`sklearn.utils._typedefs`).
  * Purged heavy build artifacts (`dist/`, `build/`, `.pkg`) from the Git tree and instituted strict `.gitignore` rules to stay compliant with upstream remote push limits.
* **Standalone `.rcd` Decompiler & Operating System Shell Association:**
  * Created `RCDViewerWindow`: a standalone GUI viewer that parses `.rcd` binary streams, performs cryptographic hash validation, and dynamically renders ledger entries and summary metrics without launching the core application.
  * Added bidirectional transcoding, allowing non-technical users to decompile verified `.rcd` archives directly to structured JSON or RFC 4180 CSV formats.
  * Developed a user-space Windows Shell registry injector (`setup_open_with.py`) mapping the `.rcd` file extension and `BudgetWise.RCDViewer.1` ProgID directly to the compiled executable via standard OS command protocols (`"%1"`).
  * Built working-directory invariant path resolution (`os.chdir(PROJECT_ROOT)`) ensuring shell-launched `.rcd` files correctly deserialize independent of parent process invocation paths.
* **Data Layer & Workspace Decoupling:**
  * Refactored `pages/reports.py` and `main.py` interfaces, eliminating class-attribute resolution conflicts (`back_btn`, `set_user_context`, `update_report`) and eradicating cross-version PyQt5/PyQt6 binding collisions.
  * Connected runtime export paths directly to `UserDataManager`, enabling dynamic, user-configured filesystem targets for financial archives.

### v2.1.0
* **Added Product Affordability Analyzer:**
  * Integrated an interactive slide-out panel (`AffordabilityChatPanel`) into the primary desktop layout with dynamic UI signal toggles.
  * Structured mathematical spending verifications across a Micro-velocity engine (< $2,000 AUD) and Macro Capital Runway checks ($\ge$ $2,000 AUD).
  * Built regex-driven natural language query tokenizers extracting currency values, currencies (AUD, USD, bucks), and product semantics.
  * Incorporated student labor opportunity cost metrics calculated against statutory hourly wage baselines.
* **Engine Architecture & Cloud API Updates:**
  * Integrated the `/api/v1/affordability/analyze` route into the FastAPI web platform.
  * Added offline random forest classifier training routines (`models/train_affordability.py`).
  * Upgraded `FinancialReportPage` with weekly range filtering and direct `.rcd` archive packing.

### v2.0.0
* Migrated cloud backend architecture to FastAPI with OpenAPI documentation.
* Integrated Ordinary Least Squares (OLS) regression models for fortnightly trajectory forecasting.
* Implemented statutory student visa work condition validations (Subclass 500 fortnightly work-hour caps).

---

## 🛠️ Installation & Local Setup

### Prerequisites

* Python 3.11 or higher
* Git
* pip 24.0+

### Step 1: Clone Repository & Initialize Environment

```bash
git clone [https://github.com/specrthyahskod/BudgetWise-AI.git](https://github.com/specrthyahskod/BudgetWise-AI.git)
cd BudgetWise-AI

# Create and activate virtual environment
python -m venv .venv
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# Linux/macOS
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt

# Run desktop client from source
python main.py

# Compile standalone Windows binary via specfile
pyinstaller --noconfirm build_config.spec
```

### Build a Windows installer (Inno Setup 7)

Install [Inno Setup 7](https://jrsoftware.org/isinfo.php). The build script checks `PATH` and the standard install directories for `ISCC.exe`. From PowerShell at the repository root, run:

```powershell
winget install --id JRSoftware.InnoSetup.7 -e -s winget -i
python -m pip install -r requirements-build.txt
.\scripts\build_windows.ps1 -Version "2.2.1"
```

The script removes only the root `dist/` and `build/` outputs, builds `dist/BudgetWise AI.exe`, then packages `dist/installer/BudgetWiseAI-Setup-2.2.1.exe`. The installer is per-user under Local AppData, creates a Start Menu shortcut, and offers an optional desktop shortcut. Uninstalling the app does not remove ledger/account data stored separately in AppData. Set the version argument for each release.
