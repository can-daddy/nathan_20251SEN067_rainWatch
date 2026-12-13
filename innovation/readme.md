# RainWatch Rwanda – Innovation Layer (`innovation/`)

**Student:** Shema Can Daddy Nathan (`20251SEN067`) | **Course:** INSY 8311 – Database Development with PL/SQL | **PDB:** `b_20251sen067_nathan_rw_db`

## 1. Overview & Selected Innovation Option

* **Innovation Option:** Interactive User Interface & Smart Automation (`Streamlit` + `python-oracledb` + Oracle `DBMS_SCHEDULER`).

* **Purpose:** Connects district disaster officers, sector field officers, and managers/auditors directly to the live Oracle Pluggable Database (`b_20251sen067_nathan_rw_db`) without exposing raw SQL or hard-coded credentials.

* **Architectural Rule:** **Business rules stay inside Oracle PL/SQL.** Streamlit (`innovation/app.py`) acts strictly as an interactive presentation and input layer; all validation, jurisdiction checks (`ORA-20012`), alert lifecycle transitions (`ORA-20010` / `ORA-20031`), weekend/holiday threshold locks (`ORA-20020` / `ORA-20021`), and audit logging (`AUDIT_LOG`) are enforced by `pkg_rainwatch` and database triggers.

* **Attribution & Disclaimer:** Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0). RainWatch Rwanda is an operational risk-screening and response-tracking tool and does not replace official Meteo Rwanda weather forecasts.

## 2. Tools & Versions

* **Python:** 3.11+

* **Streamlit:** `>= 1.32.0` (`innovation/requirements.txt`)

* **Oracle Driver:** `oracledb >= 2.1.0` (`python-oracledb` Thin Mode)

* **Data Handling:** `pandas >= 2.0.0`, `requests`

## 3. How to Connect & Run Locally

### Step 1: Configure Local Database Secrets (Never Committed to GitHub)

Copy the template file `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` (which is excluded via `.gitignore`):

```
Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml

```

Open `.streamlit/secrets.toml` and enter your Oracle PDB credentials:

```
[oracle]
user = "nathan_admin"
password = "<your_password>"
dsn = "localhost:1521/b_20251sen067_nathan_rw_db"

```

### Step 2: Install Dependencies & Launch Streamlit

```
python -m venv C:\rw_venv
C:\rw_venv\Scripts\python.exe -m pip install -r innovation/requirements.txt
C:\rw_venv\Scripts\streamlit.exe run innovation/app.py

```

## 4. Application Capabilities & Screenshots (`innovation/screenshots/`)

1. **Tab 1 – Rainfall & Risk Analytics:**

   * Displays 10-year $P_{95}/P_{99}$ baselines (`vw_district_rain_summary`) and 1-day vs. rolling 3-day trend charts (including the May 3, 2023 Rubavu flood spike).

   * Runs live 3-day Open-Meteo ingestion (`OPEN_METEO_FORECAST`) into `STG_RAIN` and invokes `pkg_rainwatch.sp_run_nightly_pipeline` (including QA null-rejection and duplicate-rejection checks).

2. **Tab 2 – District Officer (Acknowledge):**

   * Filters officers by alert district and demonstrates `ORA-20012: Jurisdiction Denied` when an officer from another district attempts to acknowledge an alert.

3. **Tab 3 – Sector Officer (Field Actions & Close):**

   * Logs ground response notes into `ALERT_ACTION` (`ACTION_TAKEN`) and closes verified alerts (`CLOSED`), enforced by `trg_alert_audit_guard`.

4. **Tab 4 – Manager & Auditor (Thresholds & Audit Log):**

   * Updates thresholds via `pkg_rainwatch.sp_update_threshold_rule`, demonstrates the weekend/holiday trigger block (`ORA-20020` / `ORA-20021`), and displays the latest 150 `AUDIT_LOG` entries.

*(Screenshots stored in `innovation/screenshots/` and `Screenshots/phase6/`.)*