# Dataset Card: Open-Meteo Historical Daily Precipitation (Rwanda)

## 1. Dataset Overview & Provenance

| Attribute | Details |
| :--- | :--- |
| **Dataset Name** | Open-Meteo Historical Weather API – Daily Precipitation Archive (12 Rwandan Districts) |
| **Source URL** | `https://archive-api.open-meteo.com/v1/archive` ([Documentation](https://open-meteo.com/en/docs/historical-weather-api)) |
| **Underlying Model** | ECMWF ERA5 Global Reanalysis (~31 km spatial resolution) |
| **License** | Creative Commons Attribution 4.0 International (`CC BY 4.0`) |
| **Raw File Location** | `data/raw/open_meteo_rwanda_raw.json` *(frozen & untouched)* |
| **File Format** | Nested JSON array (12 district objects containing parallel daily arrays) |
| **File Size** | `3,231,468 bytes` (`3,155.73 KB` / `3.08 MB`) |
| **Collection Timestamp** | `2026-11-29T19:51:07Z` (UTC) |
| **Spatial Coverage** | 12 Rwandan Districts: Rubavu, Nyabihu, Ngororero, Karongi, Rutsiro, Nyamasheke *(Western)*; Musanze, Gakenke, Burera *(Northern)*; Nyarugenge, Gasabo, Kicukiro *(Kigali)* |
| **Temporal Coverage** | `2015-01-01` to `2024-12-31` (10 full calendar years) |
| **Record Grain** | One observation per **(District, Calendar Date)** — **43,836 total daily records** (`3,653 days × 12 districts`) |
| **Privacy & Ethics** | Contains strictly environmental/meteorological measurements; zero personal or identifiable human data. |

---

## 2. Raw Schema Structure

Each of the 12 top-level JSON objects contains:
* **Query Metadata:** `queried_district`, `queried_province`, `collected_at_utc`
* **API Grid Metadata (`api_response`):** `latitude`, `longitude`, `elevation`, `timezone`, `daily_units`
* **Repeating Daily Arrays (`api_response.daily`):**
  * `time` (ISO-8601 date string, `YYYY-MM-DD`)
  * `precipitation_sum` (total daily precipitation in `mm`)
  * `rain_sum` (liquid rain total in `mm`)
  * `precipitation_hours` (number of hours with measurable precipitation)

---

## 3. Read-Only Data Quality Profile (Phase II Audit)

In accordance with Phase II rules, no values in `data/raw/open_meteo_rwanda_raw.json` have been modified. A read-only inspection produced the following exact counts:

| Quality Check | Exact Count | Notes for Phase IV Cleaning |
| :--- | :--- | :--- |
| **Total Daily Records** | `43,836` | Exceeds the 500-record minimum requirement. |
| **Nested / Non-Atomic Arrays** | `12` district objects | Each object packs `3,653` daily values into parallel JSON lists (violates 1NF). |
| **Dates Stored as Text Strings** | `43,836` (`100%`) | All `time` values are stored as `"YYYY-MM-DD"` text strings and must be converted to `DATE` in Phase IV. |
| **Repeated District Metadata** | `43,836` implicit rows | `latitude`, `longitude`, `elevation`, and `queried_province` belong to the district level, not each daily reading. |
| **Grid Snapping Offset** | `12` coordinate pairs | ERA5 snaps queried coordinates to the nearest ~31 km grid center (e.g., Rubavu queried at `-1.6761, 29.3265` returns grid center `-1.7223198, 29.285715`). |
| **Missing / Null `time` Dates** | `0` | Continuous daily time series across all 12 districts. |
| **Missing / Null `precipitation_sum`** | `0` | Complete daily totals across all 43,836 records. |
| **Missing / Null `rain_sum`** | `0` | Complete across all records (identical to `precipitation_sum` in Rwanda's tropical climate). |
| **Missing / Null `precipitation_hours`** | `0` | Complete across all records. |
| **Negative Rainfall Values (`< 0`)** | `0` | No physically impossible negative readings present in the historical archive. |
| **Duplicate `(district, date)` Pairs** | `0` | Every `(queried_district, time)` combination is unique. |
| **District Name Spelling Variants** | `0` | Standardized during API query collection. |