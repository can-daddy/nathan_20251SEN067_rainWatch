# RainWatch Rwanda – Streamlit Application Guide (`innovation/`)

Role-based operational dashboard for **RainWatch Rwanda**, connected directly to the Oracle Database PDB (`b_20251sen067_nathan_rw_db`) via `python-oracledb` (Thin Mode).

## 1. Architecture & Responsibility Split

* **Streamlit (`innovation/app.py`):** Provides interactive views for rainfall analytics, live 3-day Open-Meteo ingestion, alert acknowledgment, field action logging, threshold governance, and audit trail inspection.
* **Oracle PL/SQL (`pkg_rainwatch` & Triggers):** Enforces all business rules inside the database—including missing/duplicate staging rejection (`MISSING_REQUIRED_FIELD`, `DUPLICATE_READING`), district-level officer jurisdiction (`ORA-20012`), sequential alert workflow checks (`ORA-20010` / `ORA-20031`), weekend/holiday threshold locks (`ORA-20020` / `ORA-20021`), and autonomous compliance logging (`AUDIT_LOG`).
* **Data Attribution & Scope:** Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0). Historical baselines use `OPEN_METEO_ERA5`, while live 3-day syncs are tagged `OPEN_METEO_FORECAST`. RainWatch Rwanda supports district decision-making and does not replace official Meteo Rwanda forecasts.

## 2. Setup & Running Locally

### Step 1: Configure Database Secrets (Never Commit `.streamlit/secrets.toml`)

Create `.streamlit/secrets.toml` in the repository root from the provided template:

```powershell
Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Edit `.streamlit/secrets.toml` with your Oracle PDB password (and confirm `.streamlit/secrets.toml` is listed in `.gitignore`).

### Step 2: Install Dependencies (`innovation/requirements.txt`) & Launch

```powershell
python -m venv C:\rw_venv
C:\rw_venv\Scripts\python.exe -m pip install -r innovation/requirements.txt
C:\rw_venv\Scripts\streamlit.exe run innovation/app.py
```

## 3. Application Tabs & Verification Screenshots

1. **Tab 1 – Rainfall & Risk Analytics:** Displays 10-year $P_{95}/P_{99}$ baselines, 1-day vs. rolling 3-day district charts, and the live 3-day Open-Meteo ingestion pipeline (`Screenshots/phase6/01_tab1_analytics_and_live_sync.PNG`, `Screenshots/phase6/02_streamlit_analytics_and_3day_sync.PNG`).
2. **Tab 2 – District Officer (Acknowledge):** Filters officers by alert jurisdiction and demonstrates the PL/SQL cross-district block (`Screenshots/phase6/03a_jurisdiction_block.PNG`).
3. **Tab 3 – Sector Officer (Field Actions & Close):** Logs `ALERT_ACTION` records and closes verified `ACTION_TAKEN` alerts (`Screenshots/phase6/03b_alert_closed.PNG`).
4. **Tab 4 – Manager & Auditor (Thresholds & Audit Log):** Submits threshold updates through `pkg_rainwatch.sp_update_threshold_rule`, triggers the weekend/holiday lock (`ORA-20020`), and displays the latest 150 `AUDIT_LOG` entries (`Screenshots/phase6/04_streamlit_governance_audit.PNG`, `Screenshots/phase6/05_tab4_governance_and_audit.PNG`).