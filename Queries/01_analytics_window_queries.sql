-- Phase V - Analytical Window Queries & May 2023 Flood Back-Test
SET LINESIZE 150;
SET PAGESIZE 50;

-- Query 1: Rolling 3-Day Rainfall & Day-over-Day Surge (LAG + SUM OVER) for Rubavu May 2023 Flood
SELECT
    d.district_name,
    r.reading_date,
    r.precipitation_mm AS rain_1d_mm,
    LAG(r.precipitation_mm, 1, 0) OVER (PARTITION BY r.district_id ORDER BY r.reading_date) AS prev_day_mm,
    r.precipitation_mm - LAG(r.precipitation_mm, 1, 0) OVER (PARTITION BY r.district_id ORDER BY r.reading_date) AS daily_delta_mm,
    SUM(r.precipitation_mm) OVER (
        PARTITION BY r.district_id ORDER BY r.reading_date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS rolling_3d_mm
FROM rain_reading r
JOIN district d ON r.district_id = d.district_id
WHERE d.district_name = 'Rubavu'
  AND r.reading_date BETWEEN DATE '2023-05-01' AND DATE '2023-05-05'
ORDER BY r.reading_date;

-- Query 2: Top 3 Wettest Days per District (DENSE_RANK + ROW_NUMBER)
WITH ranked_rain AS (
    SELECT
        d.district_name,
        d.province,
        r.reading_date,
        r.precipitation_mm,
        DENSE_RANK() OVER (PARTITION BY d.district_id ORDER BY r.precipitation_mm DESC) AS rain_rank,
        ROW_NUMBER() OVER (PARTITION BY d.district_id ORDER BY r.precipitation_mm DESC, r.reading_date DESC) AS rn
    FROM rain_reading r
    JOIN district d ON r.district_id = d.district_id
)
SELECT district_name, province, reading_date, precipitation_mm, rain_rank
FROM ranked_rain
WHERE rn <= 3
ORDER BY province, district_name, rn;

-- Query 3: Province-Wide Rainfall Ranking & Next-Day Lead Comparison (RANK + LEAD)
SELECT
    d.province,
    d.district_name,
    ROUND(SUM(r.precipitation_mm), 1) AS total_10yr_mm,
    RANK() OVER (ORDER BY SUM(r.precipitation_mm) DESC) AS national_wetness_rank,
    LEAD(d.district_name) OVER (ORDER BY SUM(r.precipitation_mm) DESC) AS next_wettest_district
FROM rain_reading r
JOIN district d ON r.district_id = d.district_id
GROUP BY d.province, d.district_name;

-- Query 4: Back-Test the May 2–3, 2023 Flood Window & Test Full Alert Lifecycle
DECLARE
    v_alerts_d1 NUMBER;
    v_alerts_d2 NUMBER;
    v_msg       VARCHAR2(200);
    v_rubavu_alert_id NUMBER;
BEGIN
    pkg_rainwatch.sp_screen_daily_risk(DATE '2023-05-02', v_alerts_d1);
    pkg_rainwatch.sp_screen_daily_risk(DATE '2023-05-03', v_alerts_d2);
    DBMS_OUTPUT.PUT_LINE('May 2 Alerts Created: ' || v_alerts_d1 || ' | May 3 Alerts Created: ' || v_alerts_d2);

    -- Walk Rubavu May 3 alert through ACKNOWLEDGE -> LOG_ACTION -> CLOSE
    SELECT a.alert_id INTO v_rubavu_alert_id
    FROM alert a
    JOIN rain_reading r ON a.reading_id = r.reading_id
    JOIN district d ON r.district_id = d.district_id
    WHERE d.district_name = 'Rubavu' AND r.reading_date = DATE '2023-05-03';

    pkg_rainwatch.sp_advance_alert_workflow(v_rubavu_alert_id, 1, 'ACKNOWLEDGE', NULL, v_msg);
    DBMS_OUTPUT.PUT_LINE(v_msg);

    pkg_rainwatch.sp_advance_alert_workflow(v_rubavu_alert_id, 2, 'LOG_ACTION', 'Cleared Sebeya riverbank drains and warned flood-zone residents.', v_msg);
    DBMS_OUTPUT.PUT_LINE(v_msg);

    pkg_rainwatch.sp_advance_alert_workflow(v_rubavu_alert_id, 1, 'CLOSE', NULL, v_msg);
    DBMS_OUTPUT.PUT_LINE(v_msg);
END;
/

SELECT * FROM vw_alert_details ORDER BY reading_date, district_name;