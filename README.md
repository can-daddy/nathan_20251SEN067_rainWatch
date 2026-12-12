# RainWatch Rwanda

### Rainfall Risk Monitoring and Flood Early-Warning System (Oracle PL/SQL)

|  |  | 
| ----- | ----- | 
| **Student** | Shema Can Daddy Nathan | 
| **Student ID** | 20251SEN067 | 
| **Course** | INSY 8311 – Database Development with PL/SQL (Final Exam, Capstone Project) | 
| **Instructor** | Eric Maniraguha | 
| **University** | Adventist University of Central Africa (AUCA) | 
| **Current phase** | Phase VII Completed – Final Submission & Founder Defense Ready | 

## 1. Problem statement

Heavy rain causes floods and landslides in Rwanda again and again. Data from the Ministry in charge of Emergency Management shows that floods and landslides have cost over 600 lives since 2018. On 2–3 May 2023, rainfall of 110–130 mm was reported, far above the 35.6–60.9 mm recorded in earlier flood events, and six districts in the Western Province were badly hit.

Forecasting and early-warning projects already exist. But the public sources I found describe forecasting and sending warnings. They do not describe a district-level record that links **rainfall → risk level → alert → action taken → closing**. Without such a record, it is hard to answer simple questions: *Which warnings were acted on? How long did the response take? Which alerts were ignored?*

## 2. Purpose and users

**RainWatch Rwanda** is a smoke alarm plus a logbook:

* the **smoke alarm** checks the daily rain numbers and raises a risk alert;

* the **logbook** records who was told, what they did, and when the alert was closed.

| User | What they do in the system | 
| ----- | ----- | 
| District disaster officer | Sees today's risk by district and accepts alerts | 
| Sector officer (role) | Records the action taken (for example: "warned families near the river") | 
| Manager / auditor | Reads reports: response time, ignored alerts, history | 

**What it is not:** it is not a weather forecast and it does not replace Meteo Rwanda. It is a database-driven **decision-support and tracking system**.

## 3. Objectives

**Main objective:** To build an Oracle PL/SQL system that turns daily rainfall data into risk alerts and tracks how each alert is handled.

**Specific objectives**

1. Store daily rainfall for selected Rwandan districts in a normalized (3NF) Oracle database.

2. Calculate risk levels with PL/SQL functions, using thresholds taken from each district's own rainfall history.

3. Create alerts automatically with a scheduled job, and manage the full alert life cycle with procedures and triggers.

4. Keep an audit log of every change and give officers a simple Streamlit app to view and update alerts.

5. Test the system on a past flood event (2–3 May 2023) and report how the event days rank in each district's own rainfall history.

## 4. Data source

| Item | Detail | 
| ----- | ----- | 
| Data | Daily precipitation (`precipitation_sum`) for 10–15 Rwandan districts, about 10 years of daily records | 
| Provider | Open-Meteo Historical Weather API (https://open-meteo.com/en/docs/historical-weather-api) | 
| Origin | ECMWF ERA5 reanalysis (Hersbach et al., 2020) | 
| Licence | Free for non-commercial use; data under CC BY 4.0. Attribution: **"Weather data by Open-Meteo.com"** | 
| Size | More than 30,000 rows (districts × days) | 
| Personal data | None | 

**Districts chosen (planned):** Rubavu, Nyabihu, Ngororero, Karongi, Rutsiro, Nyamasheke (Western Province, hit in May 2023), plus Musanze, Gakenke, Burera, and Kigali districts (Gasabo, Kicukiro, Nyarugenge).

**Honest note about data quality:** ERA5 is a *model estimate*, not a rain-gauge reading. Studies in East Africa report a wet bias over complex terrain (Nakulopa et al., 2022) and weak skill on extreme rain (Bagiliko et al., 2025). For this reason RainWatch is a **risk-screening tool**, thresholds are stored in a table so they can be edited, and every reading keeps a `DATA_SOURCE` column so another source (such as CHIRPS) can be added later.

**First test result:** for Rubavu, the data gave 12.3 mm (1 May), 11.0 mm (2 May) and 26.0 mm (3 May 2023), much lower than the 110–130 mm reported by the national meteorological agency on 3 May. This is expected: ERA5 averages rain over a grid cell about 25–31 km wide, while the reported value is from a point, and gridded products tend to underestimate the intensity of heavy rain (Bagiliko et al., 2025; Nakulopa et al., 2022). So RainWatch does **not** depend on absolute millimetres. It ranks each day against the district's own history from the same data source.

**Ranking test (Rubavu, history 2014–2023):** the 95th percentile of daily rain is 25.5 mm and the 99th is 38.1 mm. The 26.0 mm of 3 May 2023 ranks at the 95.3rd percentile (3-day total 49.3 mm, 88.4th percentile). With the planned rule, RainWatch would raise a MEDIUM alert on that day, not HIGH. This is reported honestly: gridded data smooths heavy storms. The other five Western districts will be tested the same way.

## 5. Innovation

* **Option:** Smart automation (scheduler and alerts)

* **Tools:** Oracle `DBMS_SCHEDULER` (nightly job) + a **Streamlit** app in Python (`python-oracledb`) connected to the real Oracle database

* **How it works:** a small Python script loads new daily rainfall into a staging table. The Oracle job runs every day, checks the new readings and creates alerts. Officers use the Streamlit app to accept alerts, record actions and close them.

* **Rule:** business rules stay in PL/SQL. Streamlit only shows and sends data; procedures and triggers enforce the rules.

## 6. Planned tables (3NF)

| Table | Purpose | 
| ----- | ----- | 
| `DISTRICT` | Districts and provinces, with centre coordinates | 
| `RAIN_READING` | One row per district per day (rain in mm, `DATA_SOURCE`) | 
| `RISK_LEVEL` | Lookup: LOW, MEDIUM, HIGH | 
| `THRESHOLD_RULE` | Editable rain limits per district (1-day and 3-day totals) | 
| `OFFICER` | Officer roles and the district they cover (role accounts, no real personal data) | 
| `ALERT` | Alerts with status: NEW → ACKNOWLEDGED → ACTION_TAKEN → CLOSED | 
| `ALERT_ACTION` | Actions recorded for each alert | 
| `AUDIT_LOG` | Who changed what and when | 
| `STG_RAIN` | Staging table for the Python loader | 
| `PUBLIC_HOLIDAY` | Rwanda public holiday dates enforced by `trg_threshold_guard` | 

## 7. Planned PL/SQL features

| Feature | Where it is used | 
| ----- | ----- | 
| Function `fn_get_rolling_3d_rain`, `fn_evaluate_risk_level` | Returns 3-day rolling sum and LOW / MEDIUM / HIGH from 1-day and 3-day rain totals | 
| Procedure `sp_recompute_thresholds` | Calculates the 95th and 99th percentile of each district's history (`PERCENTILE_CONT`) and saves them as starting limits | 
| Procedure `sp_screen_daily_risk` | Screens daily readings and creates an alert only if no alert exists for that reading | 
| Procedure `sp_advance_alert_workflow` | Moves an alert through its life cycle with district jurisdiction & role enforcement | 
| Procedure `sp_update_threshold_rule` | Validates and updates threshold rules (`3D >= 1D` and `HIGH > MEDIUM`) | 
| Cursor report | Alerts by district and month, average response time, alerts never acknowledged | 
| Trigger on `RAIN_READING` / staging validation | Blocks negative or impossible rainfall, future dates, and missing/duplicate values | 
| Trigger on `ALERT` (`trg_alert_audit_guard`) | Allows only valid status changes (for example, NEW cannot jump to CLOSED) | 
| Trigger on `ALERT` (`trg_alert_audit_guard`) | Blocks closing an alert that has no recorded action (`ORA-20031`) | 
| Restriction rule (`trg_threshold_guard`) | Blocks changes to `THRESHOLD_RULE` on weekends and public holidays (`ORA-20020` / `ORA-20021`) | 
| Audit triggers & autonomous procedure | Write every insert, update, delete, and blocked governance event into `AUDIT_LOG` | 
| Package `pkg_rainwatch` | Groups the functions and procedures | 
| Custom error codes | `-20010` to `-20032` (invalid transitions, no action recorded, cross-district block, weekend/holiday block) | 
| Scheduler job `JOB_RAINWATCH_NIGHTLY` | Runs `sp_run_nightly_pipeline` every day at `00:15` | 

## 8. How the system works

1. **Python loader** downloads recent daily rain from Open-Meteo and writes it to `STG_RAIN`.

2. **Oracle job** validates the rows, moves them into `RAIN_READING`, and calls `sp_screen_daily_risk`.

3. **PL/SQL** calculates the risk level and creates alerts.

4. **Streamlit app** shows open alerts; an officer accepts, records an action and closes the alert.

5. **Triggers** enforce the rules and write the audit log.

## 9. Expected results

* A working Oracle database with real rainfall data loaded and validated.

* Alerts created automatically by the nightly job.

* A live Streamlit demonstration of the full alert life cycle.

* A back-test on 2–3 May 2023 for the six Western districts, reporting whether the event days rank in the top percentiles of each district's history and whether alerts appear on or before the event. The result will be reported honestly, even if some districts show no alert.

* Reports: response time, ignored alerts and history by district.

## 10. Limitations

* Rainfall is modelled data, not gauge data, and is weakest for extreme rain (historical baseline uses `OPEN_METEO_ERA5`, while live recent syncs use `OPEN_METEO_FORECAST`).

* Alerts and officer actions are created by the system and by demonstration users, because no public dataset of real responses exists.

* The system supports officers; it is not an official flood forecast.

* Future work: correct the bias with local gauge data, or add blended products such as CHIRPS or ENACTS-Rwanda (Siebert et al., 2019), if access is available.

## 11. Phase Outline

### Phase I – Business Process Modeling

* **Selected Business Process:** Daily Rainfall Risk Screening and Alert Response Process — an automated nightly workflow that ingests daily district precipitation data from Open-Meteo, validates readings, calculates 1-day and 3-day rainfall totals against historical percentile thresholds, generates risk alerts (`LOW`, `MEDIUM`, `HIGH`), and enforces officer acknowledgment, field action recording, and audit verification before closing an alert.

* **Modeling Tool Used:** draw.io (`diagrams.net`)

* **Published Diagram Link:** [View Live BPMN Diagram on draw.io](https://viewer.diagrams.net/?tags=%7B%7D&lightbox=1&viewer-ui=classic&highlight=0000ff&edit=_blank&layers=1&nav=1&title=RainWatch%20Rwanda%20SysV2&dark=auto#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)

* **Supporting Process Explanation:** [Business Process Explanation (PDF)](Docs/Business%20Process/business_process_explanation.pdf)

* **Exported Diagram PDF:** [Business Process Diagram (PDF)](Docs/Business%20Process/business_process_diagram.pdf)

### Phase II – Data Sourcing, Normalization and Logical Design

* **Raw Dataset:** 10 years (`2015-01-01` to `2024-12-31`) of daily rainfall data from the Open-Meteo Historical Weather API (`CC BY 4.0`) covering 12 Rwandan districts (*Rubavu, Nyabihu, Ngororero, Karongi, Rutsiro, Nyamasheke, Musanze, Gakenke, Burera, Nyarugenge, Gasabo, Kicukiro*), with **43,836 daily records** saved untouched in [`Data/raw/open_meteo_rwanda_raw.json`](Data/raw/open_meteo_rwanda_raw.json).

* **Dataset Card & Quality Counts:** [`Data/dataset_card.md`](Data/dataset_card.md)

* **Normalization (`UNF → 1NF → 2NF → 3NF`) & Field Mapping:** [`Docs/Design/normalization.md`](Docs/Design/normalization.md)

* **Logical ERD (3NF Crow's-Foot):** [`Docs/Design/erd.png`](Docs/Design/erd.png)

* **Logical Data Dictionary:** [`Docs/Design/data_dictionary.md`](Docs/Design/data_dictionary.md)

### Phase III – Database Creation

* **Pluggable Database (PDB):** `b_20251sen067_nathan_rw_db` (created from `PDBSEED`, opened `READ WRITE`, state saved).

* **Tablespaces:** `RAINWATCH_DATA` (100 MB, autoextend), `RAINWATCH_IDX` (50 MB, autoextend), `RAINWATCH_TEMP` (50 MB, temporary).

* **Admin User:** `nathan_admin` (`DEFAULT TABLESPACE rainwatch_data`, `TEMPORARY TABLESPACE rainwatch_temp`, granted `CONNECT`, `RESOURCE`, `DBA`).

* **Archive Mode:** `ARCHIVELOG` verified enabled at `CDB$ROOT` and inherited by the PDB.

* **Setup Scripts:** [`Database/Setup/`](Database/Setup/) (`01_create_pdb.sql` to `05_verify.sql`).

* **Verification Screenshots:** [`Screenshots/phase3/`](Screenshots/phase3/).

### Phase IV – Tables, Data Loading and Validation

* **Physical DDL Script:** [`Database/DDL/01_create_tables.sql`](Database/DDL/01_create_tables.sql) (10 tables in `RAINWATCH_DATA` including `PUBLIC_HOLIDAY`, primary/foreign/unique/check constraints, indexes in `RAINWATCH_IDX`, and 3 reporting views: `vw_alert_details`, `vw_district_rain_summary`, `vw_officer_workload`).

* **Data Load & Validation Scripts:** [`Database/dml/02_load_and_validate.sql`](Database/dml/02_load_and_validate.sql) and [`Database/dml/03_fix_jurisdiction_and_officers.sql`](Database/dml/03_fix_jurisdiction_and_officers.sql) (generated from raw API archive via `Scripts/build_phase4_dml.py`).

* **Loaded Row Counts:** `DISTRICT` (12), `RISK_LEVEL` (3), `OFFICER` (24 — 1 District Officer and 1 Sector Officer per district, plus Manager/Auditor), `THRESHOLD_RULE` (24), `RAIN_READING` (43,836+).

* **Verification Screenshots:** [`Screenshots/phase4/`](Screenshots/phase4/).

### Phase V – PL/SQL Development & Analytical Queries

* **PL/SQL Package:** [`PLSQL/01_rainwatch_pkg_spec.sql`](PLSQL/01_rainwatch_pkg_spec.sql) and [`PLSQL/02_rainwatch_pkg_body.sql`](PLSQL/02_rainwatch_pkg_body.sql) (`pkg_rainwatch`) implementing 4 functions, 6 procedures (`IN`, `OUT`, `IN OUT`), private audit logging, district-level officer jurisdiction enforcement (`ORA-20012`), and explicit-cursor `BULK COLLECT` / `FORALL` staging validation.

* **Window & Ranking Analytics:** [`Queries/01_analytics_window_queries.sql`](Queries/01_analytics_window_queries.sql) (`LAG`, `LEAD`, `ROW_NUMBER`, `RANK`, `DENSE_RANK`, and `SUM() OVER` 3-day rolling windows) plus the May 2–3, 2023 flood back-test ([`Queries/02_spool_phase5_proof.sql`](Queries/02_spool_phase5_proof.sql)).

* **Verification Screenshots:** [`Screenshots/phase5/`](Screenshots/phase5/).

### Phase VI – Triggers, Auditing, Performance Tuning & Streamlit Innovation

* **Governance & Audit Triggers:** [`Triggers/01_rainwatch_triggers.sql`](Triggers/01_rainwatch_triggers.sql) (`trg_threshold_guard` compound trigger blocking edits on weekends and `PUBLIC_HOLIDAY` dates via `ORA-20020`/`ORA-20021`; `trg_alert_audit_guard` enforcing state transitions and blocking alert closure without an `ALERT_ACTION` record via `ORA-20031`; autonomous logging into `AUDIT_LOG`).

* **Nightly Automation:** [`PLSQL/03_scheduler_job.sql`](PLSQL/03_scheduler_job.sql) (`JOB_RAINWATCH_NIGHTLY` scheduled daily at `00:15` via `DBMS_SCHEDULER`).

* **Execution Plan & Trigger Verification:** [`Queries/03_explain_plan_tuning.sql`](Queries/03_explain_plan_tuning.sql) (`DBMS_XPLAN` index range/unique scan proof and governance trigger tests).

* **Streamlit Application (`innovation/`):** [`innovation/app.py`](innovation/app.py) and [`innovation/streamlit_application_guide.md`](innovation/streamlit_application_guide.md) (dependencies in [`innovation/requirements.txt`](innovation/requirements.txt); database secrets configured locally via `.streamlit/secrets.toml` from `.streamlit/secrets.toml.example`).

* **Verification Screenshots:** [`Screenshots/phase6/`](Screenshots/phase6/).

### Phase VII – Final Documentation & Presentation

* **Phase VII Defense Presentation Deck:** [`Docs/Presentation/RainWatch Rwanda – Phase VII Founder Defense Deck.pptx`](Docs/Presentation/RainWatch%20Rwanda%20%E2%80%93%20Phase%20VII%20Founder%20Defense%20Deck.pptx) (contrasting the final 10-table Oracle PDB, `DBMS_XPLAN` tuning, autonomous triggers, and live 4-role Streamlit console against the initial [`RainWatch Rwanda – Phase 0 Presentation.pptx`](Docs/Presentation/RainWatch%20Rwanda%20%E2%80%93%20Phase%200%20Presentation.pptx)).

## 12. Project phases

| Phase | Focus | Status | 
| ----- | ----- | ----- | 
| 0 | Research, data source, proposal | Completed | 
| I | Business process modeling (BPMN/UML) | Completed | 
| II | Data sourcing and normalization (3NF, ERD, dictionary) | Completed | 
| III | Pluggable database (PDB) creation | Completed | 
| IV | Tables and data loading | Completed | 
| V | PL/SQL development | Completed | 
| VI | Triggers, restriction rule, audit, Streamlit innovation | Completed | 
| VII | Documentation, innovation demo, final presentation | Completed | 

## 13. Repository structure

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
│   ├── Presentation/
│   │   ├── RainWatch Rwanda – Phase 0 Presentation.pptx
│   │   ├── RainWatch Rwanda – Phase VII Founder Defense Deck.pptx
│   │   └── RubavuResultFetch.py
│   ├── Proposal/
│   │   └── RainWatch_Proposal.docx
│   └── Research/
│       └── research_log.md
├── innovation/
│   ├── app.py
│   ├── requirements.txt
│   └── streamlit_application_guide.md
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

## 14. References (APA)

Bagiliko, J., Stern, D., Ndanguza, D., & Torgbor, F. F. (2025). *Validation of satellite and reanalysis rainfall products against rain gauge observations in Ghana and Zambia* (arXiv:2501.14829). https://arxiv.org/abs/2501.14829

Gleixner, S., Demissie, T., & Diro, G. T. (2020). Did ERA5 improve temperature and precipitation reanalysis over East Africa? *Atmosphere, 11*(9), 996. https://doi.org/10.3390/atmos11090996

Global Facility for Disaster Reduction and Recovery. (n.d.). *Rwanda: Building resilience to flood hazards in Northwest Rwanda through improved national and local capacity*. https://www.gfdrr.org/en/rwanda-building-resilience-flood-hazards-northwest-rwanda-through-improved-national-and-local

Hersbach, H., Bell, B., Berrisford, P., Hirahara, S., Horányi, A., Muñoz-Sabater, J., … Thépaut, J.-N. (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological Society, 146*(730), 1999–2049. https://doi.org/10.1002/qj.3803

International Federation of Red Cross and Red Crescent Societies. (n.d.). *Rwanda: Floods and landslides – DREF final report (MDRRW022)*. ReliefWeb. https://reliefweb.int/report/rwanda/rwanda-floods-and-landslides-dref-final-report-mdrrw022

Nakulopa, F., Vanderkelen, I., Van de Walle, J., Van Lipzig, N. P. M., Tabari, H., Jacobs, L., Tweheyo, C., Dewitte, O., & Thiery, W. (2022). Evaluation of high-resolution precipitation products over the Rwenzori Mountains (Uganda). *Journal of Hydrometeorology, 23*. https://doi.org/10.1175/JHM-D-21-0106.1

Open-Meteo. (n.d.). *Historical weather API*. https://open-meteo.com/en/docs/historical-weather-api

Oracle. (2025). *Oracle Database PL/SQL packages and types reference, 19c*. https://docs.oracle.com/en/database/oracle/oracle-database/19/arpls/

The EastAfrican. (2023). *Rwanda's devastating floods, landslides deaths rise to 130*. https://theeastafrican.co.ke/tea/news/east-africa/rwanda-floods-death-toll-rises-4222646

*Weather data by Open-Meteo.com (CC BY 4.0).*