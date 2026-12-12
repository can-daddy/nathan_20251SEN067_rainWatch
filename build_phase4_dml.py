import json
import os

RAW_PATH = os.path.join("data", "raw", "open_meteo_rwanda_raw.json")
OUT_PATH = os.path.join("database", "dml", "02_load_and_validate.sql")
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)

with open(RAW_PATH, "r", encoding="utf-8") as f:
    raw_data = json.load(f)

lines = []
lines.append("-- Phase IV: Seed Reference Data, Load 43,836 Raw Rows into STG_RAIN, Validate into RAIN_READING")
lines.append("SET DEFINE OFF;")
lines.append("SET FEEDBACK OFF;")
lines.append("")

# 1. Seed DISTRICT from raw API metadata
lines.append("-- 1. Seed DISTRICT (12 monitored Rwandan districts)")
for entry in raw_data:
    d_name = entry["queried_district"].replace("'", "''")
    prov = entry["queried_province"].replace("'", "''")
    lat = entry["api_response"]["latitude"]
    lon = entry["api_response"]["longitude"]
    elev = entry["api_response"]["elevation"]
    lines.append(
        f"INSERT INTO district (district_name, province, latitude, longitude, elevation_m) "
        f"VALUES ('{d_name}', '{prov}', {lat}, {lon}, {elev});"
    )
lines.append("COMMIT;")
lines.append("")

# 2. Seed RISK_LEVEL
lines.append("-- 2. Seed RISK_LEVEL (LOW, MEDIUM, HIGH)")
lines.append("INSERT INTO risk_level (risk_code, severity_rank, description) VALUES ('LOW', 1, 'Normal daily and 3-day rainfall below district P95 limit');")
lines.append("INSERT INTO risk_level (risk_code, severity_rank, description) VALUES ('MEDIUM', 2, 'Elevated rainfall between district P95 and P99 limits');")
lines.append("INSERT INTO risk_level (risk_code, severity_rank, description) VALUES ('HIGH', 3, 'Extreme rainfall exceeding district P99 limit');")
lines.append("COMMIT;")
lines.append("")

# 3. Seed OFFICER (Role-based demonstration accounts, zero real personal data)
lines.append("-- 3. Seed OFFICER (Demonstration role accounts)")
lines.append("INSERT INTO officer (full_name, email, role_name, district_id) SELECT 'Rubavu District Officer (Demo)', 'district.rubavu@rainwatch.rw', 'District Disaster Officer', district_id FROM district WHERE district_name = 'Rubavu';")
lines.append("INSERT INTO officer (full_name, email, role_name, district_id) SELECT 'Rubavu Sector Officer (Demo)', 'sector.rubavu@rainwatch.rw', 'Sector Officer', district_id FROM district WHERE district_name = 'Rubavu';")
lines.append("INSERT INTO officer (full_name, email, role_name, district_id) SELECT 'Nyabihu District Officer (Demo)', 'district.nyabihu@rainwatch.rw', 'District Disaster Officer', district_id FROM district WHERE district_name = 'Nyabihu';")
lines.append("INSERT INTO officer (full_name, email, role_name, district_id) SELECT 'Nyabihu Sector Officer (Demo)', 'sector.nyabihu@rainwatch.rw', 'Sector Officer', district_id FROM district WHERE district_name = 'Nyabihu';")
lines.append("INSERT INTO officer (full_name, email, role_name, district_id) SELECT 'Gasabo District Officer (Demo)', 'district.gasabo@rainwatch.rw', 'District Disaster Officer', district_id FROM district WHERE district_name = 'Gasabo';")
lines.append("INSERT INTO officer (full_name, email, role_name, district_id) SELECT 'Gasabo Sector Officer (Demo)', 'sector.gasabo@rainwatch.rw', 'Sector Officer', district_id FROM district WHERE district_name = 'Gasabo';")
lines.append("INSERT INTO officer (full_name, email, role_name, district_id) VALUES ('System Manager / Auditor (Demo)', 'auditor@rainwatch.rw', 'System Manager / Auditor', NULL);")
lines.append("COMMIT;")
lines.append("")

# 4. Load all 43,836 rows into STG_RAIN (standard INSERT so IDENTITY increments per row)
lines.append("-- 4. Load 43,836 raw rows into STG_RAIN")
total_rows = 0
for entry in raw_data:
    d_name = entry["queried_district"].replace("'", "''")
    daily = entry["api_response"]["daily"]
    dates = daily["time"]
    precip = daily["precipitation_sum"]
    rain = daily["rain_sum"]
    hours = daily["precipitation_hours"]

    for i in range(len(dates)):
        p_val = "NULL" if precip[i] is None else f"'{precip[i]}'"
        r_val = "NULL" if rain[i] is None else f"'{rain[i]}'"
        h_val = "NULL" if hours[i] is None else f"'{hours[i]}'"
        lines.append(
            f"INSERT INTO stg_rain (raw_district_name, raw_reading_date, raw_precipitation_mm, raw_rain_mm, raw_precip_hours) "
            f"VALUES ('{d_name}', '{dates[i]}', {p_val}, {r_val}, {h_val});"
        )
        total_rows += 1
        if total_rows % 1000 == 0:
            lines.append("COMMIT;")

lines.append("COMMIT;")
lines.append("")

# 5. Clean & Transform from STG_RAIN into RAIN_READING
lines.append("-- 5. Validate & Transform STG_RAIN -> RAIN_READING")
lines.append("""
INSERT INTO rain_reading (
    district_id, reading_date, precipitation_mm, rain_mm, precipitation_hours, data_source
)
SELECT
    d.district_id,
    TO_DATE(TRIM(s.raw_reading_date), 'YYYY-MM-DD'),
    TO_NUMBER(TRIM(s.raw_precipitation_mm)),
    TO_NUMBER(TRIM(s.raw_rain_mm)),
    TO_NUMBER(TRIM(s.raw_precip_hours)),
    'OPEN_METEO_ERA5'
FROM stg_rain s
JOIN district d ON UPPER(TRIM(s.raw_district_name)) = UPPER(d.district_name)
WHERE s.raw_reading_date IS NOT NULL
  AND TO_NUMBER(TRIM(s.raw_precipitation_mm)) >= 0
  AND TO_NUMBER(TRIM(s.raw_rain_mm)) >= 0
  AND TO_NUMBER(TRIM(s.raw_precip_hours)) BETWEEN 0 AND 24;
COMMIT;
""")

# 6. Compute real P95 (MEDIUM) and P99 (HIGH) thresholds per district into THRESHOLD_RULE
lines.append("-- 6. Seed THRESHOLD_RULE from 10-year historical P95 and P99 percentiles")
lines.append("""
INSERT INTO threshold_rule (district_id, risk_level_id, min_1d_rain_mm, min_3d_rain_mm, updated_by)
WITH rolling_calc AS (
    SELECT
        district_id,
        precipitation_mm AS rain_1d,
        SUM(precipitation_mm) OVER (
            PARTITION BY district_id ORDER BY reading_date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS rain_3d
    FROM rain_reading
),
pcts AS (
    SELECT
        district_id,
        ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY rain_1d), 2) AS p95_1d,
        ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY rain_3d), 2) AS p95_3d,
        ROUND(PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY rain_1d), 2) AS p99_1d,
        ROUND(PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY rain_3d), 2) AS p99_3d
    FROM rolling_calc
    GROUP BY district_id
)
SELECT p.district_id, rl.risk_level_id, p.p95_1d, p.p95_3d, NULL
FROM pcts p
CROSS JOIN risk_level rl
WHERE rl.risk_code = 'MEDIUM'
UNION ALL
SELECT p.district_id, rl.risk_level_id, p.p99_1d, p.p99_3d, NULL
FROM pcts p
CROSS JOIN risk_level rl
WHERE rl.risk_code = 'HIGH';
COMMIT;
""")

# 7. Verification Queries
lines.append("SET FEEDBACK ON;")
lines.append("SET LINESIZE 140;")
lines.append("COLUMN district_name FORMAT A15;")
lines.append("COLUMN province FORMAT A12;")
lines.append("-- 7. Verification & Data Quality Checks")
lines.append("""
SELECT 'DISTRICT' AS tbl, COUNT(*) AS row_cnt FROM district
UNION ALL SELECT 'RISK_LEVEL', COUNT(*) FROM risk_level
UNION ALL SELECT 'OFFICER', COUNT(*) FROM officer
UNION ALL SELECT 'THRESHOLD_RULE', COUNT(*) FROM threshold_rule
UNION ALL SELECT 'STG_RAIN', COUNT(*) FROM stg_rain
UNION ALL SELECT 'RAIN_READING', COUNT(*) FROM rain_reading;

SELECT * FROM vw_district_rain_summary ORDER BY p95_1d_mm DESC;
""")

with open(OUT_PATH, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

print(f"Generated {OUT_PATH} with {total_rows} individual INSERTs!")