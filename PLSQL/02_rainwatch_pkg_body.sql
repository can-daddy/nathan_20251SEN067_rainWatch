-- ============================================================================
-- Purpose: Package body for pkg_rainwatch implementing rainfall risk analytics,
--          bulk staging validation with duplicate & null rejection (F2, F9),
--          data_source provenance tagging (F3), threshold update validation
--          (F5), explicit transaction commits (F6), and jurisdiction-enforced
--          alert workflow transitions.
-- ============================================================================

CREATE OR REPLACE PACKAGE BODY pkg_rainwatch AS

    -- Private Helper: Write standard audit entries inside the caller transaction
    PROCEDURE log_audit_entry (
        p_table_name  IN VARCHAR2,
        p_record_id   IN NUMBER,
        p_action_type IN VARCHAR2,
        p_old_value   IN VARCHAR2,
        p_new_value   IN VARCHAR2,
        p_changed_by  IN NUMBER
    ) IS
    BEGIN
        INSERT INTO audit_log (
            table_name, record_id, action_type, old_value, new_value, changed_by
        ) VALUES (
            p_table_name, p_record_id, p_action_type, p_old_value, p_new_value, p_changed_by
        );
    END log_audit_entry;

    -- Function 1: Compute 3-day rolling rainfall sum (target date + 2 prior days)
    FUNCTION fn_get_rolling_3d_rain (
        p_district_id  IN NUMBER,
        p_reading_date IN DATE
    ) RETURN NUMBER IS
        v_total_3d NUMBER(8,2) := 0;
    BEGIN
        SELECT NVL(SUM(precipitation_mm), 0)
        INTO v_total_3d
        FROM rain_reading
        WHERE district_id = p_district_id
          AND reading_date BETWEEN p_reading_date - 2 AND p_reading_date;

        RETURN v_total_3d;
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            RETURN 0;
    END fn_get_rolling_3d_rain;

    -- Function 2: Evaluate 1-day and 3-day totals against THRESHOLD_RULE (HIGH > MEDIUM > LOW)
    FUNCTION fn_evaluate_risk_level (
        p_district_id  IN NUMBER,
        p_rain_1d_mm   IN NUMBER,
        p_rain_3d_mm   IN NUMBER
    ) RETURN NUMBER IS
        v_high_id   NUMBER;
        v_med_id    NUMBER;
        v_low_id    NUMBER;
        v_h1d       NUMBER;
        v_h3d       NUMBER;
        v_m1d       NUMBER;
        v_m3d       NUMBER;
    BEGIN
        SELECT risk_level_id INTO v_low_id  FROM risk_level WHERE risk_code = 'LOW';
        SELECT risk_level_id INTO v_med_id  FROM risk_level WHERE risk_code = 'MEDIUM';
        SELECT risk_level_id INTO v_high_id FROM risk_level WHERE risk_code = 'HIGH';

        -- Check HIGH risk thresholds first
        SELECT min_1d_rain_mm, min_3d_rain_mm
        INTO v_h1d, v_h3d
        FROM threshold_rule
        WHERE district_id = p_district_id AND risk_level_id = v_high_id;

        IF p_rain_1d_mm >= v_h1d OR p_rain_3d_mm >= v_h3d THEN
            RETURN v_high_id;
        END IF;

        -- Check MEDIUM risk thresholds next
        SELECT min_1d_rain_mm, min_3d_rain_mm
        INTO v_m1d, v_m3d
        FROM threshold_rule
        WHERE district_id = p_district_id AND risk_level_id = v_med_id;

        IF p_rain_1d_mm >= v_m1d OR p_rain_3d_mm >= v_m3d THEN
            RETURN v_med_id;
        END IF;

        RETURN v_low_id;
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            RETURN 1;
    END fn_evaluate_risk_level;

    -- Function 3: Validate raw text fields from STG_RAIN prior to type conversion
    FUNCTION fn_validate_staging_row (
        p_district_name IN VARCHAR2,
        p_date_str      IN VARCHAR2,
        p_precip_str    IN VARCHAR2,
        p_rain_str      IN VARCHAR2,
        p_hours_str     IN VARCHAR2
    ) RETURN VARCHAR2 IS
        v_dist_cnt NUMBER;
        v_dt       DATE;
        v_precip   NUMBER;
        v_rain     NUMBER;
        v_hours    NUMBER;
    BEGIN
        -- Reject missing district, date, or precipitation values (Fix F2)
        IF TRIM(p_district_name) IS NULL
           OR TRIM(p_date_str) IS NULL
           OR TRIM(p_precip_str) IS NULL THEN
            RETURN 'MISSING_REQUIRED_FIELD';
        END IF;

        SELECT COUNT(*) INTO v_dist_cnt
        FROM district
        WHERE UPPER(district_name) = UPPER(TRIM(p_district_name));

        IF v_dist_cnt = 0 THEN
            RETURN 'UNKNOWN_DISTRICT';
        END IF;

        v_dt     := TO_DATE(TRIM(p_date_str), 'YYYY-MM-DD');
        v_precip := TO_NUMBER(TRIM(p_precip_str));
        v_rain   := TO_NUMBER(TRIM(NVL(p_rain_str, p_precip_str)));
        v_hours  := TO_NUMBER(TRIM(NVL(p_hours_str, '0')));

        IF v_dt > TRUNC(SYSDATE) THEN
            RETURN 'FUTURE_DATE';
        ELSIF v_precip < 0 OR v_rain < 0 THEN
            RETURN 'NEGATIVE_RAINFALL';
        ELSIF v_hours < 0 OR v_hours > 24 THEN
            RETURN 'INVALID_HOURS';
        END IF;

        RETURN 'VALID';
    EXCEPTION
        WHEN OTHERS THEN
            RETURN 'FORMAT_CONVERSION_ERROR';
    END fn_validate_staging_row;

    -- Function 4: Count non-closed alerts for a district
    FUNCTION fn_district_open_alerts (
        p_district_id IN NUMBER
    ) RETURN NUMBER IS
        v_open_cnt NUMBER := 0;
    BEGIN
        SELECT COUNT(*)
        INTO v_open_cnt
        FROM alert a
        JOIN rain_reading r ON a.reading_id = r.reading_id
        WHERE r.district_id = p_district_id
          AND a.status <> 'CLOSED';

        RETURN v_open_cnt;
    END fn_district_open_alerts;

    -- Procedure 1: Bulk validate STG_RAIN rows, reject duplicates/nulls, and insert RAIN_READING
    PROCEDURE sp_process_staging_bulk (
        p_loaded_count   OUT NUMBER,
        p_rejected_count OUT NUMBER,
        p_data_source    IN  VARCHAR2 DEFAULT 'OPEN_METEO_ERA5'
    ) IS
        CURSOR c_stg IS
            SELECT s.stg_id,
                   d.district_id,
                   s.raw_district_name,
                   s.raw_reading_date,
                   s.raw_precipitation_mm,
                   s.raw_rain_mm,
                   s.raw_precip_hours
            FROM stg_rain s
            LEFT JOIN district d ON UPPER(TRIM(s.raw_district_name)) = UPPER(d.district_name);

        TYPE t_stg_tab IS TABLE OF c_stg%ROWTYPE;
        v_batch t_stg_tab;

        TYPE t_num_tab IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
        TYPE t_dt_tab  IS TABLE OF DATE   INDEX BY PLS_INTEGER;
        v_dist_ids t_num_tab;
        v_dates    t_dt_tab;
        v_precips  t_num_tab;
        v_rains    t_num_tab;
        v_hours    t_num_tab;
        v_idx      PLS_INTEGER := 0;
        v_status   VARCHAR2(50);
        v_dup_cnt  NUMBER;
        v_parsed_dt DATE;
        v_src_tag  VARCHAR2(40) := NVL(TRIM(p_data_source), 'OPEN_METEO_ERA5');
    BEGIN
        p_loaded_count   := 0;
        p_rejected_count := 0;

        OPEN c_stg;
        LOOP
            FETCH c_stg BULK COLLECT INTO v_batch LIMIT 500;
            EXIT WHEN v_batch.COUNT = 0;

            v_dist_ids.DELETE;
            v_dates.DELETE;
            v_precips.DELETE;
            v_rains.DELETE;
            v_hours.DELETE;
            v_idx := 0;

            FOR i IN 1 .. v_batch.COUNT LOOP
                v_status := fn_validate_staging_row(
                    v_batch(i).raw_district_name,
                    v_batch(i).raw_reading_date,
                    v_batch(i).raw_precipitation_mm,
                    v_batch(i).raw_rain_mm,
                    v_batch(i).raw_precip_hours
                );

                IF v_status = 'VALID' THEN
                    v_parsed_dt := TO_DATE(TRIM(v_batch(i).raw_reading_date), 'YYYY-MM-DD');

                    -- Reject rows that already exist in RAIN_READING (Fix F9)
                    SELECT COUNT(*) INTO v_dup_cnt
                    FROM rain_reading
                    WHERE district_id = v_batch(i).district_id
                      AND reading_date = v_parsed_dt;

                    IF v_dup_cnt > 0 THEN
                        p_rejected_count := p_rejected_count + 1;
                        log_audit_entry(
                            'STG_RAIN', v_batch(i).stg_id, 'STAGING_REJECTED',
                            v_batch(i).raw_district_name || ':' || v_batch(i).raw_reading_date,
                            'DUPLICATE_READING', NULL
                        );
                    ELSE
                        v_idx := v_idx + 1;
                        v_dist_ids(v_idx) := v_batch(i).district_id;
                        v_dates(v_idx)    := v_parsed_dt;
                        v_precips(v_idx)  := TO_NUMBER(TRIM(v_batch(i).raw_precipitation_mm));
                        v_rains(v_idx)    := TO_NUMBER(TRIM(NVL(v_batch(i).raw_rain_mm, v_batch(i).raw_precipitation_mm)));
                        v_hours(v_idx)    := TO_NUMBER(TRIM(NVL(v_batch(i).raw_precip_hours, '0')));
                    END IF;
                ELSE
                    p_rejected_count := p_rejected_count + 1;
                    log_audit_entry(
                        'STG_RAIN', v_batch(i).stg_id, 'STAGING_REJECTED',
                        NVL(v_batch(i).raw_district_name, 'NULL') || ':' || NVL(v_batch(i).raw_precipitation_mm, 'NULL'),
                        v_status, NULL
                    );
                END IF;
            END LOOP;

            IF v_idx > 0 THEN
                FORALL j IN 1 .. v_idx SAVE EXCEPTIONS
                    INSERT INTO rain_reading (
                        district_id, reading_date, precipitation_mm, rain_mm, precipitation_hours, data_source
                    ) VALUES (
                        v_dist_ids(j), v_dates(j), v_precips(j), v_rains(j), v_hours(j), v_src_tag
                    );

                p_loaded_count := p_loaded_count + v_idx;
            END IF;
        END LOOP;
        CLOSE c_stg;

        -- Always clear processed staging rows at the end (Fix F9)
        DELETE FROM stg_rain;
        COMMIT;
    EXCEPTION
        WHEN OTHERS THEN
            IF c_stg%ISOPEN THEN CLOSE c_stg; END IF;
            ROLLBACK;
            -- Ensure failed staging batch is cleared so retries start clean
            DELETE FROM stg_rain;
            COMMIT;
            RAISE;
    END sp_process_staging_bulk;

    -- Procedure 2: Recalculate P95 (MEDIUM) and P99 (HIGH) district thresholds
    PROCEDURE sp_recompute_thresholds (
        p_officer_id    IN  NUMBER DEFAULT NULL,
        p_rules_updated OUT NUMBER
    ) IS
    BEGIN
        MERGE INTO threshold_rule tr
        USING (
            WITH rolling_calc AS (
                SELECT district_id,
                       precipitation_mm AS rain_1d,
                       SUM(precipitation_mm) OVER (
                           PARTITION BY district_id ORDER BY reading_date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
                       ) AS rain_3d
                FROM rain_reading
            ),
            pcts AS (
                SELECT district_id,
                       ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY rain_1d), 2) AS p95_1d,
                       ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY rain_3d), 2) AS p95_3d,
                       ROUND(PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY rain_1d), 2) AS p99_1d,
                       ROUND(PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY rain_3d), 2) AS p99_3d
                FROM rolling_calc
                GROUP BY district_id
            )
            SELECT p.district_id, rl.risk_level_id,
                   CASE WHEN rl.risk_code = 'MEDIUM' THEN p.p95_1d ELSE p.p99_1d END AS min_1d,
                   CASE WHEN rl.risk_code = 'MEDIUM' THEN p.p95_3d ELSE p.p99_3d END AS min_3d
            FROM pcts p
            CROSS JOIN risk_level rl
            WHERE rl.risk_code IN ('MEDIUM', 'HIGH')
        ) src
        ON (tr.district_id = src.district_id AND tr.risk_level_id = src.risk_level_id)
        WHEN MATCHED THEN
            UPDATE SET tr.min_1d_rain_mm = src.min_1d,
                       tr.min_3d_rain_mm = src.min_3d,
                       tr.updated_by     = p_officer_id,
                       tr.updated_at     = SYSTIMESTAMP
        WHEN NOT MATCHED THEN
            INSERT (district_id, risk_level_id, min_1d_rain_mm, min_3d_rain_mm, updated_by)
            VALUES (src.district_id, src.risk_level_id, src.min_1d, src.min_3d, p_officer_id);

        p_rules_updated := SQL%ROWCOUNT;
        COMMIT;
    END sp_recompute_thresholds;

    -- Procedure 3: Screen daily rainfall and generate NEW alerts for MEDIUM/HIGH risk
    PROCEDURE sp_screen_daily_risk (
        p_target_date    IN  DATE,
        p_alerts_created OUT NUMBER
    ) IS
        v_3d_rain    NUMBER;
        v_risk_id    NUMBER;
        v_low_id     NUMBER;
        v_exists     NUMBER;
        v_new_alert  NUMBER;
    BEGIN
        p_alerts_created := 0;
        SELECT risk_level_id INTO v_low_id FROM risk_level WHERE risk_code = 'LOW';

        FOR rec IN (
            SELECT reading_id, district_id, reading_date, precipitation_mm
            FROM rain_reading
            WHERE reading_date = TRUNC(p_target_date)
        ) LOOP
            v_3d_rain := fn_get_rolling_3d_rain(rec.district_id, rec.reading_date);
            v_risk_id := fn_evaluate_risk_level(rec.district_id, rec.precipitation_mm, v_3d_rain);

            IF v_risk_id <> v_low_id THEN
                SELECT COUNT(*) INTO v_exists FROM alert WHERE reading_id = rec.reading_id;
                IF v_exists = 0 THEN
                    INSERT INTO alert (reading_id, risk_level_id, rolling_3d_mm, status)
                    VALUES (rec.reading_id, v_risk_id, v_3d_rain, 'NEW')
                    RETURNING alert_id INTO v_new_alert;

                    log_audit_entry(
                        'ALERT', v_new_alert, 'ALERT_CREATED', NULL,
                        'NEW (3d_mm=' || v_3d_rain || ')', NULL
                    );
                    p_alerts_created := p_alerts_created + 1;
                END IF;
            END IF;
        END LOOP;
        COMMIT;
    END sp_screen_daily_risk;

    -- Procedure 4: Advance alert lifecycle with strict District Jurisdiction & Role checks
    PROCEDURE sp_advance_alert_workflow (
        p_alert_id    IN     NUMBER,
        p_officer_id  IN     NUMBER,
        p_action_type IN     VARCHAR2,
        p_action_note IN     VARCHAR2 DEFAULT NULL,
        p_status_msg  IN OUT VARCHAR2
    ) IS
        v_curr_status     VARCHAR2(20);
        v_alert_dist_id   NUMBER;
        v_alert_dist_name VARCHAR2(50);
        v_off_dist_id     NUMBER;
        v_off_role        VARCHAR2(40);
        v_off_name        VARCHAR2(100);
        v_action_cnt      NUMBER;
    BEGIN
        SELECT a.status, r.district_id, d.district_name
        INTO v_curr_status, v_alert_dist_id, v_alert_dist_name
        FROM alert a
        JOIN rain_reading r ON a.reading_id = r.reading_id
        JOIN district d     ON r.district_id = d.district_id
        WHERE a.alert_id = p_alert_id
        FOR UPDATE OF a.status;

        SELECT district_id, role_name, full_name
        INTO v_off_dist_id, v_off_role, v_off_name
        FROM officer
        WHERE officer_id = p_officer_id;

        IF v_off_role <> 'System Manager / Auditor' AND NVL(v_off_dist_id, -1) <> v_alert_dist_id THEN
            sp_log_audit_autonomous(
                'ALERT', p_alert_id, 'DENIED_CROSS_DISTRICT',
                v_off_name,
                'Blocked ' || UPPER(p_action_type) || ' on ' || v_alert_dist_name || ' alert',
                p_officer_id
            );
            RAISE_APPLICATION_ERROR(
                -20012,
                'Jurisdiction Denied: ' || v_off_name || ' is not assigned to ' || v_alert_dist_name || ' District.'
            );
        END IF;

        IF UPPER(p_action_type) = 'ACKNOWLEDGE' THEN
            IF v_off_role NOT IN ('District Disaster Officer', 'System Manager / Auditor') THEN
                RAISE_APPLICATION_ERROR(-20013, 'Role Denied: Only a District Disaster Officer can acknowledge alerts.');
            END IF;
            IF v_curr_status <> 'NEW' THEN
                RAISE_APPLICATION_ERROR(-20010, 'Only NEW alerts can be acknowledged.');
            END IF;

            UPDATE alert
            SET status = 'ACKNOWLEDGED',
                acknowledged_by = p_officer_id,
                acknowledged_at = SYSTIMESTAMP
            WHERE alert_id = p_alert_id;
            p_status_msg := 'Alert #' || p_alert_id || ' (' || v_alert_dist_name || ') acknowledged by ' || v_off_name || '.';

        ELSIF UPPER(p_action_type) = 'LOG_ACTION' THEN
            IF v_off_role NOT IN ('Sector Officer', 'System Manager / Auditor') THEN
                RAISE_APPLICATION_ERROR(-20013, 'Role Denied: Only a Sector Officer can record field actions.');
            END IF;
            IF v_curr_status NOT IN ('ACKNOWLEDGED', 'ACTION_TAKEN') THEN
                RAISE_APPLICATION_ERROR(-20010, 'Alert must be ACKNOWLEDGED before logging field actions.');
            END IF;

            INSERT INTO alert_action (alert_id, recorded_by, action_taken)
            VALUES (p_alert_id, p_officer_id, NVL(p_action_note, 'Field inspection and drainage check completed.'));

            UPDATE alert
            SET status = 'ACTION_TAKEN'
            WHERE alert_id = p_alert_id;
            p_status_msg := 'Field action recorded for Alert #' || p_alert_id || ' (' || v_alert_dist_name || ').';

        ELSIF UPPER(p_action_type) = 'CLOSE' THEN
            IF v_curr_status <> 'ACTION_TAKEN' THEN
                RAISE_APPLICATION_ERROR(-20010, 'Alert must reach ACTION_TAKEN before closing.');
            END IF;
            SELECT COUNT(*) INTO v_action_cnt FROM alert_action WHERE alert_id = p_alert_id;
            IF v_action_cnt = 0 THEN
                RAISE_APPLICATION_ERROR(-20011, 'Cannot close alert without a recorded ALERT_ACTION.');
            END IF;

            UPDATE alert
            SET status = 'CLOSED',
                closed_at = SYSTIMESTAMP
            WHERE alert_id = p_alert_id;
            p_status_msg := 'Alert #' || p_alert_id || ' (' || v_alert_dist_name || ') verified and CLOSED.';
        ELSE
            RAISE_APPLICATION_ERROR(-20010, 'Unknown workflow action: ' || p_action_type);
        END IF;

        COMMIT;
    END sp_advance_alert_workflow;

    -- Procedure 5: Validate and update a threshold rule inside PL/SQL (Fix F5)
    PROCEDURE sp_update_threshold_rule (
        p_rule_id    IN  NUMBER,
        p_min_1d_mm  IN  NUMBER,
        p_min_3d_mm  IN  NUMBER,
        p_officer_id IN  NUMBER,
        p_status_msg OUT VARCHAR2
    ) IS
        v_dist_id    NUMBER;
        v_dist_name  VARCHAR2(50);
        v_risk_code  VARCHAR2(20);
        v_other_1d   NUMBER;
        v_other_3d   NUMBER;
        v_off_role   VARCHAR2(40);
        v_off_name   VARCHAR2(100);
    BEGIN
        -- Verify caller is a System Manager / Auditor
        SELECT role_name, full_name
        INTO v_off_role, v_off_name
        FROM officer
        WHERE officer_id = p_officer_id;

        IF v_off_role <> 'System Manager / Auditor' THEN
            RAISE_APPLICATION_ERROR(-20024, 'Role Denied: Only a System Manager / Auditor can update thresholds.');
        END IF;

        -- Validate positive numbers and 3D >= 1D rule
        IF p_min_1d_mm <= 0 OR p_min_3d_mm <= 0 THEN
            RAISE_APPLICATION_ERROR(-20022, 'Threshold values must be positive numbers.');
        END IF;
        IF p_min_3d_mm < p_min_1d_mm THEN
            RAISE_APPLICATION_ERROR(-20022, '3-day threshold (' || p_min_3d_mm || ' mm) must be >= 1-day threshold (' || p_min_1d_mm || ' mm).');
        END IF;

        -- Fetch target rule's district and risk tier
        SELECT tr.district_id, d.district_name, rl.risk_code
        INTO v_dist_id, v_dist_name, v_risk_code
        FROM threshold_rule tr
        JOIN district d ON tr.district_id = d.district_id
        JOIN risk_level rl ON tr.risk_level_id = rl.risk_level_id
        WHERE tr.rule_id = p_rule_id;

        -- Ensure HIGH thresholds remain strictly above MEDIUM thresholds for the district
        IF v_risk_code = 'MEDIUM' THEN
            SELECT tr.min_1d_rain_mm, tr.min_3d_rain_mm
            INTO v_other_1d, v_other_3d
            FROM threshold_rule tr
            JOIN risk_level rl ON tr.risk_level_id = rl.risk_level_id
            WHERE tr.district_id = v_dist_id AND rl.risk_code = 'HIGH';

            IF p_min_1d_mm >= v_other_1d OR p_min_3d_mm >= v_other_3d THEN
                RAISE_APPLICATION_ERROR(
                    -20023,
                    'MEDIUM limits must remain below HIGH limits (' || v_other_1d || ' mm / ' || v_other_3d || ' mm) for ' || v_dist_name || '.'
                );
            END IF;
        ELSIF v_risk_code = 'HIGH' THEN
            SELECT tr.min_1d_rain_mm, tr.min_3d_rain_mm
            INTO v_other_1d, v_other_3d
            FROM threshold_rule tr
            JOIN risk_level rl ON tr.risk_level_id = rl.risk_level_id
            WHERE tr.district_id = v_dist_id AND rl.risk_code = 'MEDIUM';

            IF p_min_1d_mm <= v_other_1d OR p_min_3d_mm <= v_other_3d THEN
                RAISE_APPLICATION_ERROR(
                    -20023,
                    'HIGH limits must remain above MEDIUM limits (' || v_other_1d || ' mm / ' || v_other_3d || ' mm) for ' || v_dist_name || '.'
                );
            END IF;
        END IF;

        -- Perform update (automatically fires trg_threshold_guard for weekend/holiday & audit checks)
        UPDATE threshold_rule
        SET min_1d_rain_mm = p_min_1d_mm,
            min_3d_rain_mm = p_min_3d_mm,
            updated_by     = p_officer_id,
            updated_at     = SYSTIMESTAMP
        WHERE rule_id = p_rule_id;

        p_status_msg := 'Rule #' || p_rule_id || ' (' || v_dist_name || ' - ' || v_risk_code || ') updated by ' || v_off_name || '.';
        COMMIT;
    END sp_update_threshold_rule;

    -- Procedure 6: End-to-End Nightly Screening Orchestrator
    PROCEDURE sp_run_nightly_pipeline (
        p_run_date       IN  DATE DEFAULT TRUNC(SYSDATE) - 1,
        p_summary_report OUT VARCHAR2,
        p_data_source    IN  VARCHAR2 DEFAULT 'OPEN_METEO_ERA5'
    ) IS
        v_loaded   NUMBER := 0;
        v_rejected NUMBER := 0;
        v_alerts   NUMBER := 0;
    BEGIN
        sp_process_staging_bulk(v_loaded, v_rejected, p_data_source);
        sp_screen_daily_risk(p_run_date, v_alerts);
        p_summary_report := 'Date=' || TO_CHAR(p_run_date, 'YYYY-MM-DD') ||
                            ' | Source=' || p_data_source ||
                            ' | Loaded=' || v_loaded ||
                            ' | Rejected=' || v_rejected ||
                            ' | AlertsCreated=' || v_alerts;
    END sp_run_nightly_pipeline;

END pkg_rainwatch;
/