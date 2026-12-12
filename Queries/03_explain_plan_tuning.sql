-- Phase VI - Execution Plan Tuning & Governance Trigger Verification
SET LINESIZE 150;
SET PAGESIZE 80;
SET SERVEROUTPUT ON;

-- 1. EXPLAIN PLAN: Verify Index Usage on 43,836-Row RAIN_READING Rolling Query
EXPLAIN PLAN FOR
SELECT d.district_name, r.reading_date, r.precipitation_mm,
       SUM(r.precipitation_mm) OVER (
           PARTITION BY r.district_id ORDER BY r.reading_date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
       ) AS rolling_3d_mm
FROM rain_reading r
JOIN district d ON r.district_id = d.district_id
WHERE r.district_id = 1
  AND r.reading_date BETWEEN DATE '2023-05-01' AND DATE '2023-05-05';

SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY(NULL, NULL, 'BASIC +COST'));

-- 2. Test Weekend Governance Block on THRESHOLD_RULE (Today is Saturday!)
BEGIN
    UPDATE threshold_rule
    SET min_1d_rain_mm = 30.0, updated_by = 7
    WHERE rule_id = 1;
EXCEPTION
    WHEN OTHERS THEN
        DBMS_OUTPUT.PUT_LINE('Expected Trigger Block Caught: ' || SQLERRM);
END;
/

-- 3. Test Alert Closure Guard (Blocking CLOSE on Alert #1 which has 0 actions)
BEGIN
    UPDATE alert
    SET status = 'CLOSED', closed_at = SYSTIMESTAMP
    WHERE alert_id = 1;
EXCEPTION
    WHEN OTHERS THEN
        DBMS_OUTPUT.PUT_LINE('Expected Closure Guard Caught: ' || SQLERRM);
END;
/

-- 4. Inspect Immutable AUDIT_LOG Entries
COLUMN table_name FORMAT A16;
COLUMN action_type FORMAT A24;
COLUMN old_value FORMAT A20;
COLUMN new_value FORMAT A36;
SELECT audit_id, table_name, record_id, action_type, old_value, new_value, TO_CHAR(changed_at, 'YYYY-MM-DD HH24:MI:SS') AS logged_at
FROM audit_log
ORDER BY audit_id;