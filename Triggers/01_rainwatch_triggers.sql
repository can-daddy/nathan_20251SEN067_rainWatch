-- Phase VI - Triggers, Weekend/Holiday Restriction & Automated Audit Logging
-- Connected as: nathan_admin@b_20251sen067_nathan_rw_db

-- 1. Rwanda Public Holidays Reference Table
CREATE TABLE public_holiday (
    holiday_date DATE          NOT NULL,
    holiday_name VARCHAR2(100) NOT NULL,
    CONSTRAINT pk_public_holiday PRIMARY KEY (holiday_date) USING INDEX TABLESPACE rainwatch_idx
) TABLESPACE rainwatch_data;

INSERT INTO public_holiday VALUES (DATE '2026-01-01', 'New Year Day');
INSERT INTO public_holiday VALUES (DATE '2026-02-01', 'National Heroes Day');
INSERT INTO public_holiday VALUES (DATE '2026-04-07', 'Genocide Against the Tutsi Memorial Day');
INSERT INTO public_holiday VALUES (DATE '2026-07-01', 'Independence Day');
INSERT INTO public_holiday VALUES (DATE '2026-07-04', 'Liberation Day');
INSERT INTO public_holiday VALUES (DATE '2026-12-25', 'Christmas Day');
INSERT INTO public_holiday VALUES (DATE '2026-12-26', 'Boxing Day');
INSERT INTO public_holiday VALUES (DATE '2027-01-01', 'New Year Day 2027');
COMMIT;

-- 2. Autonomous Audit Helper (ensures denied attempts stay logged even when DML raises an error)
CREATE OR REPLACE PROCEDURE sp_log_audit_autonomous (
    p_table_name  IN VARCHAR2,
    p_record_id   IN NUMBER,
    p_action_type IN VARCHAR2,
    p_old_value   IN VARCHAR2,
    p_new_value   IN VARCHAR2,
    p_changed_by  IN NUMBER
) IS
    PRAGMA AUTONOMOUS_TRANSACTION;
BEGIN
    INSERT INTO audit_log (
        table_name, record_id, action_type, old_value, new_value, changed_by
    ) VALUES (
        p_table_name, p_record_id, p_action_type, p_old_value, p_new_value, p_changed_by
    );
    COMMIT;
END sp_log_audit_autonomous;
/

-- 3. Compound Trigger on THRESHOLD_RULE (Weekend/Holiday Lock + Change Audit)
CREATE OR REPLACE TRIGGER trg_threshold_guard
FOR INSERT OR UPDATE OR DELETE ON threshold_rule
COMPOUND TRIGGER

    v_day_abbr     VARCHAR2(3);
    v_holiday_cnt  NUMBER;
    v_holiday_name VARCHAR2(100);

    BEFORE STATEMENT IS
    BEGIN
        -- NLS-independent day check ('DY' in English)
        v_day_abbr := TO_CHAR(SYSDATE, 'DY', 'NLS_DATE_LANGUAGE=ENGLISH');

        SELECT COUNT(*), MAX(holiday_name)
        INTO v_holiday_cnt, v_holiday_name
        FROM public_holiday
        WHERE holiday_date = TRUNC(SYSDATE);

        IF v_day_abbr IN ('SAT', 'SUN') THEN
            sp_log_audit_autonomous(
                'THRESHOLD_RULE', 0, 'DENIED_WEEKEND_EDIT', NULL,
                'Blocked edit on ' || TO_CHAR(SYSDATE, 'Day YYYY-MM-DD'), NULL
            );
            RAISE_APPLICATION_ERROR(-20020, 'Governance Policy: THRESHOLD_RULE edits are blocked on weekends (' || TRIM(TO_CHAR(SYSDATE, 'Day')) || ').');
        ELSIF v_holiday_cnt > 0 THEN
            sp_log_audit_autonomous(
                'THRESHOLD_RULE', 0, 'DENIED_HOLIDAY_EDIT', NULL,
                'Blocked edit on holiday: ' || v_holiday_name, NULL
            );
            RAISE_APPLICATION_ERROR(-20021, 'Governance Policy: THRESHOLD_RULE edits are blocked on public holidays (' || v_holiday_name || ').');
        END IF;
    END BEFORE STATEMENT;

    AFTER EACH ROW IS
    BEGIN
        IF INSERTING THEN
            sp_log_audit_autonomous(
                'THRESHOLD_RULE', :NEW.rule_id, 'THRESHOLD_INSERT', NULL,
                '1D=' || :NEW.min_1d_rain_mm || ', 3D=' || :NEW.min_3d_rain_mm, :NEW.updated_by
            );
        ELSIF UPDATING THEN
            sp_log_audit_autonomous(
                'THRESHOLD_RULE', :NEW.rule_id, 'THRESHOLD_UPDATE',
                '1D=' || :OLD.min_1d_rain_mm || ', 3D=' || :OLD.min_3d_rain_mm,
                '1D=' || :NEW.min_1d_rain_mm || ', 3D=' || :NEW.min_3d_rain_mm,
                :NEW.updated_by
            );
        ELSIF DELETING THEN
            sp_log_audit_autonomous(
                'THRESHOLD_RULE', :OLD.rule_id, 'THRESHOLD_DELETE',
                '1D=' || :OLD.min_1d_rain_mm || ', 3D=' || :OLD.min_3d_rain_mm,
                NULL, :OLD.updated_by
            );
        END IF;
    END AFTER EACH ROW;

END trg_threshold_guard;
/

-- 4. Row-Level Trigger on ALERT (Enforces Workflow Order, Action Before Close, and Audit Trail)
CREATE OR REPLACE TRIGGER trg_alert_audit_guard
BEFORE UPDATE OF status ON alert
FOR EACH ROW
DECLARE
    v_action_cnt NUMBER;
BEGIN
    IF :OLD.status = 'CLOSED' THEN
        RAISE_APPLICATION_ERROR(-20030, 'Closed alerts are locked and cannot be modified.');
    END IF;

    IF :NEW.status = 'CLOSED' THEN
        SELECT COUNT(*) INTO v_action_cnt
        FROM alert_action
        WHERE alert_id = :OLD.alert_id;

        IF v_action_cnt = 0 THEN
            sp_log_audit_autonomous(
                'ALERT', :OLD.alert_id, 'DENIED_CLOSE_NO_ACTION', :OLD.status, :NEW.status, :NEW.acknowledged_by
            );
            RAISE_APPLICATION_ERROR(-20031, 'Cannot close Alert #' || :OLD.alert_id || ' without at least one ALERT_ACTION record.');
        END IF;
    END IF;

    sp_log_audit_autonomous(
        'ALERT', :OLD.alert_id, 'STATUS_CHANGE', :OLD.status, :NEW.status, :NEW.acknowledged_by
    );
END trg_alert_audit_guard;
/