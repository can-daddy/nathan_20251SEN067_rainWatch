# Step-by-Step Database Normalization & Raw Field Mapping

**Project:** RainWatch Rwanda (`nathan_20251SEN067_rainWatch`)  
**Source File:** `data/raw/open_meteo_rwanda_raw.json` *(untouched raw archive)*  
**Target Normal Form:** Third Normal Form (`3NF`)  

---

## 1. Sample Records Used for Normalization Trace

To demonstrate normalization concretely, we trace **4 real daily observations** from our raw Open-Meteo archive covering **Rubavu** and **Nyabihu** during the May 2023 heavy rainfall event (`2023-05-02` and `2023-05-03`):

* **Rubavu (`Western`):** `latitude = -1.7223198`, `longitude = 29.285715`, `elevation = 1766.0`
  * `2023-05-02`: `precipitation_sum = 23.3`, `rain_sum = 23.3`, `precipitation_hours = 19.0`
  * `2023-05-03`: `precipitation_sum = 26.0`, `rain_sum = 26.0`, `precipitation_hours = 21.0`
* **Nyabihu (`Western`):** `latitude = -1.6520143`, `longitude = 29.500000`, `elevation = 2368.0`
  * `2023-05-02`: `precipitation_sum = 19.8`, `rain_sum = 19.8`, `precipitation_hours = 18.0`
  * `2023-05-03`: `precipitation_sum = 24.5`, `rain_sum = 24.5`, `precipitation_hours = 20.0`

---

## 2. Unnormalized Form (`UNF`)

In the raw Open-Meteo JSON file, each district is stored as a single nested object where `time`, `precipitation_sum`, `rain_sum`, and `precipitation_hours` are packed into multi-valued parallel arrays inside one record.

| queried_district | queried_province | latitude | longitude | elevation | daily.time *(Repeating List)* | daily.precipitation_sum *(Repeating List)* | daily.rain_sum *(Repeating List)* | daily.precipitation_hours *(Repeating List)* |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Rubavu | Western | -1.7223198 | 29.285715 | 1766.0 | `["2023-05-02", "2023-05-03", ...]` | `[23.3, 26.0, ...]` | `[23.3, 26.0, ...]` | `[19.0, 21.0, ...]` |
| Nyabihu | Western | -1.6520143 | 29.500000 | 2368.0 | `["2023-05-02", "2023-05-03", ...]` | `[19.8, 24.5, ...]` | `[19.8, 24.5, ...]` | `[18.0, 20.0, ...]` |

**Why it violates 1NF:** Cells contain multi-valued repeating arrays (`3,653` dates and readings per district) rather than single atomic values.

---

## 3. First Normal Form (`1NF`)

* **Dependency Removed:** Removed **repeating groups** by flattening the parallel daily JSON arrays so every cell holds a single atomic value and each row is uniquely identified by the composite primary key `(district_name, reading_date)`.

| district_name *(PK)* | reading_date *(PK)* | province | latitude | longitude | elevation_m | precipitation_mm | rain_mm | precipitation_hours |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Rubavu | 2023-05-02 | Western | -1.7223198 | 29.285715 | 1766.0 | 23.3 | 23.3 | 19.0 |
| Rubavu | 2023-05-03 | Western | -1.7223198 | 29.285715 | 1766.0 | 26.0 | 26.0 | 21.0 |
| Nyabihu | 2023-05-02 | Western | -1.6520143 | 29.500000 | 2368.0 | 19.8 | 19.8 | 18.0 |
| Nyabihu | 2023-05-03 | Western | -1.6520143 | 29.500000 | 2368.0 | 24.5 | 24.5 | 20.0 |

**Why it violates 2NF:** `province`, `latitude`, `longitude`, and `elevation_m` depend only on `district_name` (part of the composite primary key), not on `reading_date`.

---

## 4. Second Normal Form (`2NF`)

* **Dependency Removed:** Removed **partial dependencies** by moving district-level attributes (`province`, `latitude`, `longitude`, `elevation_m`) into a dedicated `DISTRICT` table with surrogate key `district_id`, leaving only attributes that depend on the full key `(district_id, reading_date)` in `RAIN_READING`.

### Table 4A: `DISTRICT`
| district_id *(PK)* | district_name *(UQ)* | province | latitude | longitude | elevation_m |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Rubavu | Western | -1.7223198 | 29.285715 | 1766.0 |
| 2 | Nyabihu | Western | -1.6520143 | 29.500000 | 2368.0 |

### Table 4B: `RAIN_READING` *(plus temporary `STG_RAIN` landing buffer)*
| reading_id *(PK)* | district_id *(FK, UQ)* | reading_date *(UQ)* | precipitation_mm | rain_mm | precipitation_hours | data_source |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 3044 | 1 | 2023-05-02 | 23.3 | 23.3 | 19.0 | OPEN_METEO_ERA5 |
| 3045 | 1 | 2023-05-03 | 26.0 | 26.0 | 21.0 | OPEN_METEO_ERA5 |
| 6697 | 2 | 2023-05-02 | 19.8 | 19.8 | 18.0 | OPEN_METEO_ERA5 |
| 6698 | 2 | 2023-05-03 | 24.5 | 24.5 | 20.0 | OPEN_METEO_ERA5 |

*(Note: `STG_RAIN` mirrors the flat incoming batch structure temporarily before validation into `RAIN_READING`.)*

---

## 5. Third Normal Form (`3NF`)

* **Dependency Removed:** Removed **transitive dependencies** by separating risk tier definitions (`RISK_LEVEL`), editable district rainfall thresholds (`THRESHOLD_RULE`), system users (`OFFICER`), generated alerts (`ALERT`), field response records (`ALERT_ACTION`), and compliance logs (`AUDIT_LOG`) into independent tables so no non-key attribute depends on another non-key attribute.

### Complete 9-Table `3NF` Schema (with Sample Traced Rows)

#### 1. `DISTRICT`
| district_id *(PK)* | district_name *(UQ)* | province | latitude | longitude | elevation_m |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Rubavu | Western | -1.7223198 | 29.285715 | 1766.0 |
| 2 | Nyabihu | Western | -1.6520143 | 29.500000 | 2368.0 |

#### 2. `STG_RAIN` *(Temporary Raw Staging Buffer)*
| stg_id *(PK)* | raw_district_name | raw_reading_date | raw_precipitation_mm | raw_rain_mm | raw_precip_hours | loaded_at |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 101 | Rubavu | 2023-05-03 | 26.0 | 26.0 | 21.0 | 2026-11-29 19:51:07 |

#### 3. `RAIN_READING`
| reading_id *(PK)* | district_id *(FK)* | reading_date | precipitation_mm | rain_mm | precipitation_hours | data_source |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 3044 | 1 | 2023-05-02 | 23.3 | 23.3 | 19.0 | OPEN_METEO_ERA5 |
| 3045 | 1 | 2023-05-03 | 26.0 | 26.0 | 21.0 | OPEN_METEO_ERA5 |
| 6697 | 2 | 2023-05-02 | 19.8 | 19.8 | 18.0 | OPEN_METEO_ERA5 |
| 6698 | 2 | 2023-05-03 | 24.5 | 24.5 | 20.0 | OPEN_METEO_ERA5 |

#### 4. `RISK_LEVEL`
| risk_level_id *(PK)* | risk_code *(UQ)* | severity_rank | description |
| :--- | :--- | :--- | :--- |
| 1 | LOW | 1 | Normal daily and 3-day rainfall below district P95 limit |
| 2 | MEDIUM | 2 | Elevated rainfall between district P95 and P99 limits |
| 3 | HIGH | 3 | Extreme rainfall exceeding district P99 limit |

#### 5. `THRESHOLD_RULE` *(Eliminates transitive dependency of limits on risk tier/district)*
| rule_id *(PK)* | district_id *(FK)* | risk_level_id *(FK)* | min_1d_rain_mm | min_3d_rain_mm | updated_by *(FK)* | updated_at |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | 1 | 2 | 25.5 | 45.0 | 3 | 2026-11-29 20:00:00 |
| 2 | 1 | 3 | 38.1 | 68.0 | 3 | 2026-11-29 20:00:00 |

#### 6. `OFFICER`
| officer_id *(PK)* | full_name | email *(UQ)* | role_name | district_id *(FK)* |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Jean Bosco Uwimana | j.uwimana@rubavu.gov.rw | District Disaster Officer | 1 |
| 2 | Claire Mukamana | c.mukamana@gisenyi.gov.rw | Sector Officer | 1 |
| 3 | Nathan Shema | n.shema@rainwatch.rw | System Manager / Auditor | 1 |

#### 7. `ALERT` *(Triggered when Rubavu `2023-05-03` hits `26.0 mm >= 25.5 mm`)*
| alert_id *(PK)* | reading_id *(FK)* | district_id *(FK)* | risk_level_id *(FK)* | rolling_3d_mm | status | acknowledged_by *(FK)* | created_at | closed_at |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 501 | 3045 | 1 | 2 | 49.3 | CLOSED | 1 | 2023-05-04 00:15:00 | 2023-05-04 09:30:00 |

#### 8. `ALERT_ACTION` *(Resolves 1-to-many field actions per alert)*
| action_id *(PK)* | alert_id *(FK)* | recorded_by *(FK)* | action_taken | action_time |
| :--- | :--- | :--- | :--- | :--- |
| 901 | 501 | 2 | Evacuated households near Sebeya riverbank and cleared drainage channels | 2023-05-04 08:45:00 |

#### 9. `AUDIT_LOG` *(Immutable compliance trail)*
| audit_id *(PK)* | table_name | record_id | action_type | old_value | new_value | changed_by *(FK)* | changed_at |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1001 | ALERT | 501 | STATUS_CHANGE | ACTION_TAKEN | CLOSED | 2 | 2023-05-04 09:30:00 |

---

## 6. Raw Field to Target Table & Column Mapping

| Raw Open-Meteo Field | Target Table | Target Column | Transformation / Cleaning Rule for Phase IV |
| :--- | :--- | :--- | :--- |
| `queried_district` | `DISTRICT` (`STG_RAIN`) | `district_name` (`raw_district_name`) | Trim whitespace; match against master `DISTRICT` lookup to resolve `district_id`. |
| `queried_province` | `DISTRICT` | `province` | Standardize province text (`Western`, `Northern`, `Kigali`). |
| `api_response.latitude` | `DISTRICT` | `latitude` | Convert JSON float to numeric decimal coordinate. |
| `api_response.longitude` | `DISTRICT` | `longitude` | Convert JSON float to numeric decimal coordinate. |
| `api_response.elevation` | `DISTRICT` | `elevation_m` | Convert JSON float to numeric elevation in meters. |
| `daily.time[i]` | `RAIN_READING` (`STG_RAIN`) | `reading_date` (`raw_reading_date`) | Parse ISO-8601 text string (`"YYYY-MM-DD"`) into database `DATE` type. |
| `daily.precipitation_sum[i]` | `RAIN_READING` (`STG_RAIN`) | `precipitation_mm` (`raw_precipitation_mm`) | Validate `>= 0` and not null; store numeric millimeter total. |
| `daily.rain_sum[i]` | `RAIN_READING` (`STG_RAIN`) | `rain_mm` (`raw_rain_mm`) | Validate `>= 0` and not null; store numeric liquid rain total. |
| `daily.precipitation_hours[i]` | `RAIN_READING` (`STG_RAIN`) | `precipitation_hours` (`raw_precip_hours`) | Validate range `0` to `24`; store numeric duration in hours. |
| `collected_at_utc` | `STG_RAIN` | `loaded_at` | Parse UTC ISO timestamp into batch load timestamp. |
| `api_response.timezone` | *Dropped* | — | Dropped because all 12 queries use fixed `Africa/Kigali` local dates. |
| `api_response.daily_units` | *Dropped* | — | Dropped metadata header (`mm`, `h`) already captured in column names. |
| `api_response.generationtime_ms` | *Dropped* | — | Dropped internal API server performance metric not needed for disaster screening. |
| `api_response.utc_offset_seconds` | *Dropped* | — | Dropped redundant timezone offset (`7200` seconds). |