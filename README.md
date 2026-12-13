# RainWatch Rwanda
### Rainfall Risk Monitoring and Flood Early-Warning System (Oracle PL/SQL)

| | |
|---|---|
| **Student** | Shema Can Daddy Nathan |
| **Student ID** | 20251SEN067 |
| **Group** | *[Insert Your Group, e.g., Group B]* |
| **Course** | INSY 8311 – Database Development with PL/SQL (Final Exam, Capstone Project) |
| **Instructor** | Eric Maniraguha |
| **University** | Adventist University of Central Africa (AUCA) |
| **Pluggable Database (PDB)** | `b_20251sen067_nathan_rw_db` |
| **Current Phase** | Phase VII Completed – Documentation, Innovation & Final Defense |

---

## 1. Problem Statement

Heavy rain causes floods and landslides in Rwanda repeatedly. Data from the Ministry in charge of Emergency Management shows that floods and landslides have cost over 600 lives since 2018. On 2–3 May 2023, rainfall of 110–130 mm was reported, far above the 35.6–60.9 mm recorded in earlier flood events, and six districts in the Western Province were badly hit.

Forecasting and early-warning projects already exist, but public documentation describes forecasting and broadcasting warnings without a district-level transactional record linking **rainfall → risk level → alert → action taken → closing**. Without such a record, disaster managers cannot easily verify which warnings were acted on, how fast officers responded, or which alerts were ignored.

---

## 2. Purpose, Objectives and Users

**RainWatch Rwanda** operates as a **smoke alarm paired with an immutable logbook**:
* **Smoke alarm:** Evaluates daily and rolling 3-day rainfall totals in Oracle PL/SQL and raises risk alerts (`MEDIUM` or `HIGH`).
* **Logbook:** Enforces district-level officer acknowledgment, field response recording, and trigger-verified alert closure while recording every action in `AUDIT_LOG`.

**Main Objective:** To design and implement an Oracle PL/SQL database system that converts daily rainfall observations into district risk alerts and enforces an auditable end-to-end response workflow.

**Specific Objectives:**
1. Store 10 years of daily rainfall for 12 Rwandan districts in a normalized (**3NF**) Oracle Pluggable Database (`b_20251sen067_nathan_rw_db`).
2. Compute district-specific risk thresholds ($P_{95}$ and $P_{99}$) using `PERCENTILE_CONT` and evaluate 1-day and rolling 3-day rainfall totals in PL/SQL.
3. Automate staging ingestion, validation, and alert generation via `pkg_rainwatch` and Oracle `DBMS_SCHEDULER`.
4. Enforce workflow state transitions, district officer jurisdiction, and weekend/holiday threshold locks using PL/SQL triggers and autonomous audit logging.
5. Provide a live interactive Streamlit console (`innovation/app.py`) connected to Oracle PDB and back-test the system on the 2–3 May 2023 Western Province flood event.

| User Role | System Responsibility |
|---|---|
| **District Disaster Officer** | Monitors district rainfall risk and acknowledges incoming `NEW` alerts within their assigned district. |
| **Sector Officer** | Executes local field interventions and records actions taken into `ALERT_ACTION`. |
| **System Manager / Auditor** | Manages district rainfall thresholds (on permitted workdays) and audits response times and blocked actions in `AUDIT_LOG`. |

**Scope Notice:** RainWatch Rwanda is a database-driven **decision-support and tracking system**; it supports local disaster officers and does not replace official Meteo Rwanda weather forecasts.

---

## 3. Data Source & May 2023 Calibration Findings

| Item | Detail |
|---|---|
| **Dataset** | Daily precipitation (`precipitation_sum`, `rain_sum`, `precipitation_hours`) for 12 Rwandan districts (`2015-01-01` to `2024-12-31`) |
| **Provider & Link** | [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) (ECMWF ERA5 reanalysis; Hersbach et al., 2020) |
| **Licence & Credit** | Free for non-commercial/educational use under **CC BY 4.0**. Attribution: *"Weather data by Open-Meteo.com"* |
| **Size & Raw Archive** | **43,836 daily records** saved untouched in [`Data/raw/open_meteo_rwanda_raw.json`](Data/raw/open_meteo_rwanda_raw.json) (zero personal data) |
| **Dataset Card** | [`Data/dataset_card.md`](Data/dataset_card.md) |

**Monitored Districts (12):** Rubavu, Nyabihu, Ngororero, Karongi, Rutsiro, Nyamasheke (Western Province), Musanze, Gakenke, Burera (Northern Province), and Gasabo, Kicukiro, Nyarugenge (Kigali City).

**Empirical Back-Test (Rubavu, 3 May 2023):** ERA5 gridded reanalysis averages rain over a ~25–31 km grid cell and recorded `12.3 mm` (1 May), `11.0 mm` (2 May), and `26.0 mm` (3 May 2023; 3-day total `49.3 mm`), compared to `110–130 mm` reported by point rain gauges. Because RainWatch calibrates each district against its own 10-year distribution (`P95 = 25.5 mm`, `P99 = 38.1 mm` for Rubavu), `26.0 mm` ranks at the **95.3rd percentile** and automatically triggers a `MEDIUM` alert.

---

## 4. Business Process & Logical Database Design (Phases I–II)

* **Business Process Modeling (Phase I):** Modeled in **draw.io (`diagrams.net`)** across two pools (`Open-Meteo` and `RainWatch Rwanda System & Operations`) and four swimlanes (`RainWatch System`, `District Officer`, `Sector Officer`, `System Manager / Auditor`).
  * [View Published BPMN Diagram on draw.io](https://viewer.diagrams.net/?tags=%7B%7D&lightbox=1&viewer-ui=classic&highlight=0000ff&edit=_blank&layers=1&nav=1&title=RainWatch%20Rwanda%20SysV2&dark=auto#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)
  * [Business Process Diagram (PDF)](Docs/Business%20Process/business_process_diagram.pdf) | [Business Process Explanation (PDF)](Docs/Business%20Process/business_process_explanation.pdf)
* **Logical Design (Phase II):** Normalized `UNF → 1NF → 2NF → 3NF` ([`Docs/Design/normalization.md`](Docs/Design/normalization.md)), Crow's-Foot ERD ([`Docs/Design/erd.png`](Docs/Design/erd.png)), and Data Dictionary ([`Docs/Design/data_dictionary.md`](Docs/Design/data_dictionary.md)) across **10 tables**: `DISTRICT`, `STG_RAIN`, `RAIN_READING`, `RISK_LEVEL`, `THRESHOLD_RULE`, `OFFICER`, `ALERT`, `ALERT_ACTION`, `AUDIT_LOG`, and `PUBLIC_HOLIDAY`.

---

## 5. How to Run (Step-by-Step Execution Order)

Every SQL script contains a standard header and runs sequentially inside the Pluggable Database:

1. **Create Pluggable Database, Tablespaces, Admin User & Archive Mode (Phase III):**
   Connect as `SYSDBA` to `CDB$ROOT` and run [`Database/Setup/`](Database/Setup/) in order:
   ```sql
   @Database/Setup/01_create_pdb.sql
   @Database/Setup/02_tablespaces.sql
   @Database/Setup/03_create_user.sql
   @Database/Setup/04_archive_log.sql
   @Database/Setup/05_verify.sql
   ```
2. **Create Tables, Constraints, Indexes & Views (Phase IV):**
   Connect as `nathan_admin/<your_password>@localhost:1521/b_20251sen067_nathan_rw_db` and run:
   ```sql
   @Database/DDL/01_create_tables.sql
   ```
3. **Load 10-Year Historical Rainfall & Seed District/Sector Officers (Phase IV):**
   ```sql
   @Database/dml/02_load_and_validate.sql
   @Database/dml/03_fix_jurisdiction_and_officers.sql
   ```
4. **Compile PL/SQL Package & Schedule Nightly Job (Phases V–VI):**
   ```sql
   @PLSQL/01_rainwatch_pkg_spec.sql
   @PLSQL/02_rainwatch_pkg_body.sql
   @PLSQL/03_scheduler_job.sql
   ```
5. **Create Governance & Autonomous Audit Triggers (Phase VI):**
   ```sql
   @Triggers/01_rainwatch_triggers.sql
   ```
6. **Run Analytical Queries, Window Functions & Execution Plan Verification (Phases V–VI):**
   ```sql
   @Queries/01_analytics_window_queries.sql
   @Queries/02_spool_phase5_proof.sql
   @Queries/03_explain_plan_tuning.sql
   ```
7. **Launch the Interactive Streamlit Console (Phase VII):**
   Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` (ignored by `.gitignore`), insert your Oracle password, and run:
   ```powershell
   C:\rw_venv\Scripts\streamlit.exe run innovation/app.py
   ```

---

## 6. PL/SQL, Triggers, Security & Performance Summary

* **Package (`pkg_rainwatch`):**
  * **4 Functions:** `fn_get_rolling_3d_rain`, `fn_evaluate_risk_level`, `fn_validate_staging_row`, `fn_district_open_alerts`.
  * **6 Procedures (`IN`, `OUT`, `IN OUT`):** `sp_process_staging_bulk` (`BULK COLLECT` + `FORALL` with `MISSING_REQUIRED_FIELD` and `DUPLICATE_READING` rejection), `sp_recompute_thresholds` (`PERCENTILE_CONT`), `sp_screen_daily_risk`, `sp_advance_alert_workflow`, `sp_update_threshold_rule`, and `sp_run_nightly_pipeline` (scheduled at `00:15` via `JOB_RAINWATCH_NIGHTLY`).
* **Triggers (`Triggers/01_rainwatch_triggers.sql`):**
  * `trg_threshold_guard` *(Compound Trigger)*: Blocks `THRESHOLD_RULE` edits on weekends (`ORA-20020`) and Rwanda public holidays in `PUBLIC_HOLIDAY` (`ORA-20021`), recording denied attempts via `PRAGMA AUTONOMOUS_TRANSACTION`.
  * `trg_alert_audit_guard` *(Row Trigger)*: Enforces `NEW → ACKNOWLEDGED → ACTION_TAKEN → CLOSED` transitions (`ORA-20010`) and blocks closing any alert without a recorded `ALERT_ACTION` row (`ORA-20031`).
* **Security Controls Applied:**
  1. **Rule Enforcement:** Weekend/holiday lock (`ORA-20020`/`ORA-20021`) and unverified closure block (`ORA-20031`) enforced at database trigger level.
  2. **Immutable Auditing:** All allowed and denied operations are written to `AUDIT_LOG` with table name, record ID, old/new values, officer ID, and timestamp.
  3. **Access & Jurisdiction Control:** `sp_advance_alert_workflow` blocks cross-district officer tampering (`ORA-20012`) and unauthorized role actions (`ORA-20013` / `ORA-20024`).
  4. **SQL Injection Prevention:** Every query and DML call in `innovation/app.py` and PL/SQL uses parameterized `:bind` variables (zero string concatenation).
  5. **Credential Hygiene:** Database credentials are stored outside version control in `.streamlit/secrets.toml` (protected by `.gitignore`), with `.streamlit/secrets.toml.example` committed as a safe placeholder.
* **Performance Tuning (`Queries/03_explain_plan_tuning.sql`):** `DBMS_XPLAN.DISPLAY` confirms an optimizer cost of `3` using `INDEX UNIQUE SCAN` on `PK_DISTRICT` and `INDEX RANGE SCAN` on composite index `UQ_READING_DIST_DATE (district_id, reading_date)` across 43,836 rows.

---

## 7. Innovation Layer (`innovation/`)

* **Tool:** Python **Streamlit** (`innovation/app.py`) connected to `b_20251sen067_nathan_rw_db` via `python-oracledb` (Thin Mode).
* **Capabilities:** Live 3-day Open-Meteo ingestion (`OPEN_METEO_FORECAST`), 10-year district $P_{95}/P_{99}$ analytics, jurisdiction-filtered alert acknowledgment, sector field action logging, verified closure, and live `AUDIT_LOG` inspection. Full guide in [`innovation/README.md`](innovation/README.md).

---

## 8. Data Pipeline, Challenges & Future Work

* **End-to-End 8-Stage Data Pipeline:** Visualized in [`Docs/pipeline/data_pipeline.jpg`](Docs/pipeline/data_pipeline.jpg) (blueprint in [`Docs/pipeline/data_pipeline_spec.md`](Docs/pipeline/data_pipeline_spec.md)), tracing data from Open-Meteo ERA5 raw JSON (`Stage 1`) $\rightarrow$ `UNF → 3NF` design (`Stage 2`) $\rightarrow$ Oracle PDB (`Stage 3`) $\rightarrow$ staging validation (`Stage 4`) $\rightarrow$ PL/SQL risk engine (`Stage 5`) $\rightarrow$ triggers & `AUDIT_LOG` (`Stage 6`) $\rightarrow$ Streamlit console (`Stage 7`) $\rightarrow$ verified district response & audit reports (`Stage 8`).
* **Challenges Faced & How They Were Solved:**
  1. *Gridded Reanalysis Smoothing vs. Gauge Extremes:* ERA5 underestimated the 3 May 2023 Rubavu storm (`26.0 mm` vs. `110–130 mm` gauge reports). Solved by calibrating district thresholds dynamically with `PERCENTILE_CONT` ($P_{95}$ / $P_{99}$) rather than fixed national millimeter cutoffs.
  2. *Data Lineage Between Historical & Live APIs:* Historical baselines came from `OPEN_METEO_ERA5` (5-day lag), while live 3-day syncs come from `OPEN_METEO_FORECAST`. Solved by tagging every row's `DATA_SOURCE` column and preserving `NULL` API readings for explicit `MISSING_REQUIRED_FIELD` rejection.
  3. *Preserving Audit Trails on Trigger Rollbacks:* Standard `RAISE_APPLICATION_ERROR` rolls back audit inserts in the same transaction. Solved using `PRAGMA AUTONOMOUS_TRANSACTION` (`sp_log_audit_autonomous`) so denied weekend and cross-district attempts remain permanently recorded in `AUDIT_LOG`.
* **Future Work:**
  1. Integrate local rain-gauge feeds from Meteo Rwanda or satellite-blended CHIRPS / ENACTS-Rwanda datasets to reduce gridded bias during convective storms.
  2. Replace simulated officer dropdown selection with institutional SSO/LDAP authentication bound to Oracle `SYS_CONTEXT`.
  3. Add automated SMS/email notifications to sector officers when `HIGH` risk alerts are created.

---

## 9. Project Phases & Repository Structure

| Phase | Focus | Status |
|---|---|---|
| 0 | Research, data source, proposal | Completed |
| I | Business process modeling (BPMN) | Completed |
| II | Data sourcing and normalization (3NF, ERD, dictionary) | Completed |
| III | Pluggable database (PDB) creation | Completed |
| IV | Tables and data loading | Completed |
| V | PL/SQL development & window analytics | Completed |
| VI | Triggers, restriction rule, audit, performance tuning | Completed |
| VII | Documentation, data pipeline, innovation demo, final presentation | Completed |

```
nathan_20251SEN067_rainWatch/
├── .gitignore
├── README.md
├── .streamlit/
│   └── secrets.toml.example
├── Data/
│   ├── dataset_card.md
│   └── raw/
│       └── open_meteo_rwanda_raw.json
├── Database/
│   ├── DDL/
│   │   ├── 00_drop_tables.sql
│   │   └── 01_create_tables.sql
│   ├── dml/
│   │   ├── 02_load_and_validate.sql
│   │   └── 03_fix_jurisdiction_and_officers.sql
│   └── Setup/
│       ├── 01_create_pdb.sql
│       ├── 02_tablespaces.sql
│       ├── 03_create_user.sql
│       ├── 04_archive_log.sql
│       └── 05_verify.sql
├── Docs/
│   ├── Business Process/
│   │   ├── business_process_diagram.pdf
│   │   └── business_process_explanation.pdf
│   ├── Design/
│   │   ├── data_dictionary.md
│   │   ├── erd.png
│   │   └── normalization.md
│   ├── pipeline/
│   │   ├── data_pipeline.jpg
│   │   └── data_pipeline_spec.md
│   ├── Presentation/
│   │   ├── GrpName_20251SEN067_Nathan_RainWatch_presentation.pptx
│   │   ├── RainWatch Rwanda – Phase 0 Presentation.pptx
│   │   └── RubavuResultFetch.py
│   ├── Proposal/
│   │   └── RainWatch_Proposal.docx
│   └── Research/
│       └── research_log.md
├── innovation/
│   ├── app.py
│   ├── README.md
│   ├── requirements.txt
│   └── screenshots/
├── PLSQL/
│   ├── 01_rainwatch_pkg_spec.sql
│   ├── 02_rainwatch_pkg_body.sql
│   └── 03_scheduler_job.sql
├── Queries/
│   ├── 01_analytics_window_queries.sql
│   ├── 02_spool_phase5_proof.sql
│   └── 03_explain_plan_tuning.sql
├── Screenshots/
│   ├── phase3/
│   ├── phase4/
│   ├── phase5/
│   └── phase6/
├── Scripts/
│   ├── build_phase4_dml.py
│   ├── fetch_and_profile_raw.py
│   └── inspect_raw.py
└── Triggers/
    └── 01_rainwatch_triggers.sql
```

---

## 10. References (APA)

Bagiliko, J., Stern, D., Ndanguza, D., & Torgbor, F. F. (2025). *Validation of satellite and reanalysis rainfall products against rain gauge observations in Ghana and Zambia* (arXiv:2501.14829). https://arxiv.org/abs/2501.14829

Gleixner, S., Demissie, T., & Diro, G. T. (2020). Did ERA5 improve temperature and precipitation reanalysis over East Africa? *Atmosphere, 11*(9), 996. https://doi.org/10.3390/atmos11090996

Global Facility for Disaster Reduction and Recovery. (n.d.). *Rwanda: Building resilience to flood hazards in Northwest Rwanda through improved national and local capacity*. https://www.gfdrr.org/en/rwanda-building-resilience-flood-hazards-northwest-rwanda-through-improved-national-and-local

Hersbach, H., Bell, B., Berrisford, P., Hirahara, S., Horányi, A., Muñoz-Sabater, J., … Thépaut, J.-N. (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological Society, 146*(730), 1999–2049. https://doi.org/10.1002/qj.3803

International Federation of Red Cross and Red Crescent Societies. (n.d.). *Rwanda: Floods and landslides – DREF final report (MDRRW022)*. ReliefWeb. https://reliefweb.int/report/rwanda/rwanda-floods-and-landslides-dref-final-report-mdrrw022

Nakulopa, F., Vanderkelen, I., Van de Walle, J., Van Lipzig, N. P. M., Tabari, H., Jacobs, L., Tweheyo, C., Dewitte, O., & Thiery, W. (2022). Evaluation of high-resolution precipitation products over the Rwenzori Mountains (Uganda). *Journal of Hydrometeorology, 23*. https://doi.org/10.1175/JHM-D-21-0106.1

Open-Meteo. (n.d.). *Historical weather API*. https://open-meteo.com/en/docs/historical-weather-api

Oracle. (2025). *Oracle Database PL/SQL packages and types reference, 19c*. https://docs.oracle.com/en/database/oracle/oracle-database/19/arpls/

The EastAfrican. (2023). *Rwanda's devastating floods, landslides deaths rise to 130*. https://theeastafrican.co.ke/tea/news/east-africa/rwanda-floods-death-toll-rises-4222646

---
*Weather data by Open-Meteo.com (CC BY 4.0).*