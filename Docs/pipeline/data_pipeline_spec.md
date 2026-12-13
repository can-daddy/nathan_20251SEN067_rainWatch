# RainWatch Rwanda – 8-Stage End-to-End Data Pipeline Specification

| | |
|---|---|
| **Student** | Shema Can Daddy Nathan (`20251SEN067`) |
| **Course** | INSY 8311 – Database Development with PL/SQL (Capstone Project) |
| **Pluggable Database (PDB)** | `b_20251sen067_nathan_rw_db` |
| **Visual Diagram File** | [`Docs/pipeline/data_pipeline.drawio.jpg`](data_pipeline.drawio.jpg) |

---

## 1. Architecture Overview

The **RainWatch Rwanda** data pipeline transforms raw gridded precipitation observations from the Open-Meteo API into calibrated, district-level flood and landslide risk alerts—enforcing sequential officer acknowledgment, field intervention logging, and autonomous compliance auditing inside Oracle Database.

```mermaid
flowchart LR
    S1["<b>1. Data Source</b><br/><i>Phases 0, II</i><br/>Open-Meteo ERA5 API<br/>(CC BY 4.0) • 12 Districts<br/>43,836 rows saved untouched in<br/>Data/raw/open_meteo_rwanda_raw.json"]
    S2["<b>2. Quality & Design</b><br/><i>Phase II</i><br/>Quality counts in Data/dataset_card.md<br/>UNF → 1NF → 2NF → 3NF<br/>10-Table ERD & Data Dictionary"]
    S3["<b>3. Oracle PDB</b><br/><i>Phase III</i><br/>b_20251sen067_nathan_rw_db<br/>RAINWATCH_DATA / IDX / TEMP<br/>Admin: nathan_admin • ARCHIVELOG"]
    S4["<b>4. Cleaning & Load</b><br/><i>Phase IV</i><br/>build_phase4_dml.py → STG_RAIN<br/>Type & Null Validation<br/>Loaded into RAIN_READING"]
    S5["<b>5. Business Logic</b><br/><i>Phase V</i><br/>pkg_rainwatch (BULK COLLECT/FORALL)<br/>P95/P99 (PERCENTILE_CONT)<br/>SUM() OVER 3D, LAG, RANK"]
    S6["<b>6. Rules & Auditing</b><br/><i>Phase VI</i><br/>trg_threshold_guard (Weekend/Holiday)<br/>trg_alert_audit_guard (Closure)<br/>Jurisdiction (ORA-20012) & AUDIT_LOG"]
    S7["<b>7. Innovation Layer</b><br/><i>Phase VII</i><br/>Streamlit App (innovation/app.py)<br/>python-oracledb + Bind Variables<br/>Live 3-Day Forecast Sync & 4 Roles"]
    S8["<b>8. Final Results</b><br/><i>Phase VII</i><br/>Automated NEW Alerts (May 3 Back-Test)<br/>Officer Response Tracking<br/>KPI Dashboards & Audit Reports"]

    S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7 --> S8
```

---

## 2. Stage-by-Stage Pipeline Breakdown

| Stage | Phase(s) | Input | Processing & Transformation | Output / Target Artifact |
|---|---|---|---|---|
| **1. Data Source** | Phases 0, II | Open-Meteo Historical Weather API (`CC BY 4.0`) across 12 Rwandan districts (`2015-01-01` to `2024-12-31`) | Extracted daily `precipitation_sum`, `rain_sum`, and `precipitation_hours` without alteration. | `Data/raw/open_meteo_rwanda_raw.json` (43,836 untouched records) |
| **2. Quality Check & Design** | Phase II | Raw JSON archive | Profiled missing/duplicate/format counts; normalized schema (`UNF → 1NF → 2NF → 3NF`); designed Crow's-Foot ERD and logical data dictionary. | `Data/dataset_card.md`, `Docs/Design/normalization.md`, `Docs/Design/erd.png`, `Docs/Design/data_dictionary.md` |
| **3. Oracle PDB** | Phase III | Oracle CDB (`CDB$ROOT`) | Created dedicated Pluggable Database, tablespaces (`RAINWATCH_DATA`, `RAINWATCH_IDX`, `RAINWATCH_TEMP`), admin schema `nathan_admin`, and verified `ARCHIVELOG`. | PDB `b_20251sen067_nathan_rw_db` (`Database/Setup/*.sql`) |
| **4. Cleaning & Load** | Phase IV | `open_meteo_rwanda_raw.json` | Parsed JSON into `STG_RAIN`, validated dates/ranges/district keys, seeded lookup tables, and populated `RAIN_READING`. | 10 physical tables (`Database/DDL/01_create_tables.sql`) & 43,836 rows (`Database/dml/02_load_and_validate.sql`) |
| **5. Business Logic** | Phase V | `STG_RAIN` & `RAIN_READING` | Executed `pkg_rainwatch` (`BULK COLLECT` / `FORALL` ingestion, `PERCENTILE_CONT` $P_{95}/P_{99}$ calibration, 3-day rolling totals, `LAG`/`RANK` analytics, and `00:15` `DBMS_SCHEDULER` job). | `PLSQL/01_rainwatch_pkg_spec.sql`, `PLSQL/02_rainwatch_pkg_body.sql`, `PLSQL/03_scheduler_job.sql`, `Queries/01_analytics_window_queries.sql` |
| **6. Rules, Security & Auditing** | Phase VI | DML on `THRESHOLD_RULE`, `ALERT`, `ALERT_ACTION` | Enforced weekend/holiday lock (`ORA-20020`/`ORA-20021`), sequential closure guard (`ORA-20031`), district jurisdiction (`ORA-20012`), autonomous `AUDIT_LOG`, and index tuning (`Cost = 3`). | `Triggers/01_rainwatch_triggers.sql`, `Queries/03_explain_plan_tuning.sql`, `trace/run_sql_trace_and_tkprof.sql` |
| **7. Innovation Layer** | Phase VII | User interactions & live 3-day Open-Meteo Forecast API | Connected 4 role-based Streamlit tabs (`python-oracledb` Thin Mode with `:bind` variables and git-ignored `.streamlit/secrets.toml`) to live PDB procedures. | `innovation/app.py`, `innovation/README.md`, `.streamlit/secrets.toml.example` |
| **8. Final Results** | Phase VII | Live & historical Oracle views (`vw_alert_details`, `vw_district_rain_summary`, `vw_officer_workload`) | Verified May 3, 2023 Rubavu flood back-test ($95.3\text{rd}$ percentile $\rightarrow$ `MEDIUM` alert), full `NEW → CLOSED` tracking, and forensic `AUDIT_LOG` reports. | `Docs/phase6_report.pdf`, `Docs/Presentation/GrpName_20251SEN067_Nathan_RainWatch_presentation.pptx`, `README.md` |