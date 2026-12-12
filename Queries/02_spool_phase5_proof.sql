SPOOL screenshots\phase5\phase5_results.txt

SET LINESIZE 150;
SET PAGESIZE 60;
SET ECHO OFF;
COLUMN object_name FORMAT A24;
COLUMN object_type FORMAT A16;
COLUMN status FORMAT A10;
COLUMN district_name FORMAT A14;
COLUMN province FORMAT A10;
COLUMN risk_code FORMAT A8;
COLUMN acknowledged_by_name FORMAT A30;

-- 1. Verify Package Spec & Body are VALID
SELECT object_name, object_type, status
FROM user_objects
WHERE object_name = 'PKG_RAINWATCH';

-- 2. Window Function Query (LAG + Rolling 3-Day SUM for Rubavu May 2023 Flood)
SELECT
    d.district_name,
    r.reading_date,
    r.precipitation_mm AS rain_1d,
    LAG(r.precipitation_mm, 1, 0) OVER (PARTITION BY r.district_id ORDER BY r.reading_date) AS prev_day,
    SUM(r.precipitation_mm) OVER (
        PARTITION BY r.district_id ORDER BY r.reading_date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS rolling_3d
FROM rain_reading r
JOIN district d ON r.district_id = d.district_id
WHERE d.district_name = 'Rubavu'
  AND r.reading_date BETWEEN DATE '2023-05-01' AND DATE '2023-05-05'
ORDER BY r.reading_date;

-- 3. Ranking Query (Wettest Record Day per District using DENSE_RANK)
SELECT * FROM (
    SELECT d.district_name, d.province, r.reading_date, r.precipitation_mm,
           DENSE_RANK() OVER (PARTITION BY d.district_id ORDER BY r.precipitation_mm DESC) AS rnk
    FROM rain_reading r JOIN district d ON r.district_id = d.district_id
) WHERE rnk = 1 ORDER BY precipitation_mm DESC;

-- 4. May 2023 Back-Test Alerts & Alert #2 Closed Workflow Proof
SELECT alert_id, district_name, reading_date, rain_1d_mm, rolling_3d_mm, risk_code, status, acknowledged_by_name
FROM vw_alert_details
ORDER BY alert_id;

SPOOL OFF