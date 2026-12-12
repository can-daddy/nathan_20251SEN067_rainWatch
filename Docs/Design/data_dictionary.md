# Logical Data Dictionary – RainWatch Rwanda

**Project:** RainWatch Rwanda (`nathan_20251SEN067_rainWatch`)  
**Student:** Shema Can Daddy Nathan (`20251SEN067`)  
**Course:** INSY 8311 – Database Development with PL/SQL  
**Design Level:** Logical Schema in Third Normal Form (`3NF`) — 9 Tables, 11 Relationships  

*Note: This dictionary covers logical table structures, keys, and business meanings only. Oracle data types and column sizes will be added in Phase IV.*

---

## 1. Key Design Notes

* **3NF on `ALERT`:** `ALERT` does not hold `district_id` because `reading_id` already links to `RAIN_READING`, which tells us the district. Keeping `district_id` out of `ALERT` avoids repeating data or saving a mismatched district.
* **Composite Unique Keys (`UQ1`, `UQ2`):** `UQ1` on `(district_id, risk_level_id)` in `THRESHOLD_RULE` ensures each district only has one rule per risk tier. `UQ2` on `(district_id, reading_date)` in `RAIN_READING` stops duplicate daily entries for the same district.
* **Optional Foreign Keys:**
  * `OFFICER.district_id` can be empty (`No`) because the System Manager / Auditor oversees all districts rather than one single district.
  * `THRESHOLD_RULE.updated_by` can be empty (`No`) when the system first loads the baseline thresholds before any manager edits them.
  * `ALERT.acknowledged_by` and `ALERT.acknowledged_at` stay empty while an alert is `NEW` and get filled once a District Disaster Officer accepts it.
* **Rainfall Snapshot (`ALERT.rolling_3d_mm`):** Saves the exact 3-day rain total at the moment the alert was created, so past alert records stay accurate even if thresholds are changed later.
* **Staging & Audit Links:** `STG_RAIN` has no foreign keys so raw API batches can load safely before validation. `AUDIT_LOG` tracks changes across tables using `(table_name, record_id)` and links to `OFFICER` through `changed_by` (which is empty for automatic nightly runs).
* **Demo Accounts:** All rows in `OFFICER` are role-based test accounts with no real personal details.

---

## 2. Tables and Columns

### 1. `DISTRICT` *(Reference Data – Monitored Rwandan Districts)*
| Column Name | Key / Rule | Required? | Meaning |
| :--- | :--- | :--- | :--- |
| `district_id` | `PK` | Yes | Unique ID for each monitored district. |
| `district_name` | `UQ` | Yes | Standard district name (e.g., Rubavu, Nyabihu, Gasabo). |
| `province` | — | Yes | Province where the district is located (`Western`, `Northern`, or `Kigali`). |
| `latitude` | — | Yes | Latitude coordinate of the matched Open-Meteo grid cell. |
| `longitude` | — | Yes | Longitude coordinate of the matched Open-Meteo grid cell. |
| `elevation_m` | — | Yes | Elevation in meters for that district grid point. |

### 2. `RISK_LEVEL` *(Reference Data – Risk Tiers)*
| Column Name | Key / Rule | Required? | Meaning |
| :--- | :--- | :--- | :--- |
| `risk_level_id` | `PK` | Yes | Unique ID for each risk level. |
| `risk_code` | `UQ` | Yes | Short risk code: `LOW`, `MEDIUM`, or `HIGH`. |
| `severity_rank` | `UQ` | Yes | Numeric rank (`1` = `LOW`, `2` = `MEDIUM`, `3` = `HIGH`) for comparing risk levels. |
| `description` | — | Yes | Short explanation of what the risk level means. |

### 3. `OFFICER` *(Reference Data – System Users and Roles)*
| Column Name | Key / Rule | Required? | Meaning |
| :--- | :--- | :--- | :--- |
| `officer_id` | `PK` | Yes | Unique ID for each user role account. |
| `full_name` | — | Yes | Role-based display name used for testing (no real personal names). |
| `email` | `UQ` | Yes | Demo email address used to identify the account and send alert notices. |
| `role_name` | — | Yes | System role: `District Disaster Officer`, `Sector Officer`, or `System Manager / Auditor`. |
| `district_id` | `FK` (`DISTRICT`) | No | District assigned to the officer; empty for the System Manager / Auditor who covers all districts. |

### 4. `THRESHOLD_RULE` *(Reference Data – District Rainfall Limits)*
| Column Name | Key / Rule | Required? | Meaning |
| :--- | :--- | :--- | :--- |
| `rule_id` | `PK` | Yes | Unique ID for each district threshold rule. |
| `district_id` | `FK` (`DISTRICT`), `UQ1` | Yes | District this rule belongs to (paired with `risk_level_id`). |
| `risk_level_id` | `FK` (`RISK_LEVEL`), `UQ1` | Yes | Risk tier (`MEDIUM` or `HIGH`) triggered when rainfall reaches these limits. |
| `min_1d_rain_mm` | — | Yes | Minimum 1-day rain (mm) needed to trigger this risk tier. |
| `min_3d_rain_mm` | — | Yes | Minimum 3-day total rain (mm) needed to trigger this risk tier. |
| `updated_by` | `FK` (`OFFICER`) | No | Officer who last updated the limits; empty when first created by the system. |
| `updated_at` | — | Yes | Date and time the rule was created or last edited. |

### 5. `STG_RAIN` *(Rainfall Data – Temporary Raw Staging Table)*
| Column Name | Key / Rule | Required? | Meaning |
| :--- | :--- | :--- | :--- |
| `stg_id` | `PK` | Yes | Unique ID for each raw batch row loaded from the API. |
| `raw_district_name` | — | No | Unchecked district name text from the API batch. |
| `raw_reading_date` | — | No | Raw date text (`YYYY-MM-DD`) before validation. |
| `raw_precipitation_mm` | — | No | Raw daily total precipitation (mm) before checks. |
| `raw_rain_mm` | — | No | Raw daily rain amount (mm) before checks. |
| `raw_precip_hours` | — | No | Raw hours of rainfall before checks. |
| `loaded_at` | — | Yes | Date and time the script loaded the raw row into staging. |

### 6. `RAIN_READING` *(Rainfall Data – Clean Daily Observations)*
| Column Name | Key / Rule | Required? | Meaning |
| :--- | :--- | :--- | :--- |
| `reading_id` | `PK` | Yes | Unique ID for each validated daily rainfall record. |
| `district_id` | `FK` (`DISTRICT`), `UQ2` | Yes | District where the rainfall was recorded (paired with `reading_date`). |
| `reading_date` | `UQ2` | Yes | Calendar date of the rainfall observation (`Africa/Kigali` time). |
| `precipitation_mm` | — | Yes | Validated 24-hour total precipitation in millimeters (`>= 0`). |
| `rain_mm` | — | Yes | Validated 24-hour liquid rain in millimeters (`>= 0`). |
| `precipitation_hours` | — | Yes | Validated hours with measurable rain (`0` to `24`). |
| `data_source` | — | Yes | Source tag (such as `OPEN_METEO_ERA5`) so local rain gauges can be added later. |

### 7. `ALERT` *(Alert Handling – Triggered Risk Warnings)*
| Column Name | Key / Rule | Required? | Meaning |
| :--- | :--- | :--- | :--- |
| `alert_id` | `PK` | Yes | Unique ID for each triggered rainfall alert. |
| `reading_id` | `FK` (`RAIN_READING`), `UQ` | Yes | Daily reading that caused the alert (one alert max per reading; links to the district). |
| `risk_level_id` | `FK` (`RISK_LEVEL`) | Yes | Risk tier (`MEDIUM` or `HIGH`) assigned when the alert was created. |
| `rolling_3d_mm` | — | Yes | Snapshot of the 3-day rain total (mm) at the time the alert fired. |
| `status` | — | Yes | Current alert stage: `NEW`, `ACKNOWLEDGED`, `ACTION_TAKEN`, or `CLOSED`. |
| `acknowledged_by` | `FK` (`OFFICER`) | No | District Disaster Officer who accepted the alert (empty while `NEW`). |
| `acknowledged_at` | — | No | Date and time the District Officer acknowledged the alert. |
| `created_at` | — | Yes | Date and time the nightly check generated the alert. |
| `closed_at` | — | No | Date and time the alert was closed after action verification (empty while open). |

### 8. `ALERT_ACTION` *(Alert Handling – Field Response Logs)*
| Column Name | Key / Rule | Required? | Meaning |
| :--- | :--- | :--- | :--- |
| `action_id` | `PK` | Yes | Unique ID for each field action entry. |
| `alert_id` | `FK` (`ALERT`) | Yes | Alert this field action responds to (at least one entry is needed before closing). |
| `recorded_by` | `FK` (`OFFICER`) | Yes | Sector Officer who carried out and logged the field action. |
| `action_taken` | — | Yes | Description of what was done on the ground (e.g., clearing drains, warning residents). |
| `action_time` | — | Yes | Date and time the field action was recorded. |

### 9. `AUDIT_LOG` *(Audit – Change and Compliance History)*
| Column Name | Key / Rule | Required? | Meaning |
| :--- | :--- | :--- | :--- |
| `audit_id` | `PK` | Yes | Unique ID for each audit log entry. |
| `table_name` | — | Yes | Name of the table where the change happened (e.g., `ALERT`, `THRESHOLD_RULE`). |
| `record_id` | — | Yes | Primary key ID of the row that was changed or attempted. |
| `action_type` | — | Yes | Type of event (e.g., `ALERT_CREATED`, `STATUS_CHANGE`, `THRESHOLD_UPDATE`, `DENIED_EDIT`). |
| `old_value` | — | No | Value before the change (empty when a new row is inserted). |
| `new_value` | — | No | New or attempted value. |
| `changed_by` | `FK` (`OFFICER`) | No | Officer who made the change; empty when run automatically by the nightly job. |
| `changed_at` | — | Yes | Exact date and time the event occurred. |