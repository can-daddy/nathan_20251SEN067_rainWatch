-- Phase V - Package Specification: pkg_rainwatch
-- Contains Functions, Procedures (IN, OUT, IN OUT), and Bulk Processing routines

CREATE OR REPLACE PACKAGE pkg_rainwatch AS

    -- Custom Application Exceptions
    e_invalid_transition EXCEPTION;
    e_missing_action     EXCEPTION;
    PRAGMA EXCEPTION_INIT(e_invalid_transition, -20010);
    PRAGMA EXCEPTION_INIT(e_missing_action, -20011);

    -- 1. Functions
    FUNCTION fn_get_rolling_3d_rain (
        p_district_id  IN NUMBER,
        p_reading_date IN DATE
    ) RETURN NUMBER;

    FUNCTION fn_evaluate_risk_level (
        p_district_id  IN NUMBER,
        p_rain_1d_mm   IN NUMBER,
        p_rain_3d_mm   IN NUMBER
    ) RETURN NUMBER; -- Returns risk_level_id (1=LOW, 2=MEDIUM, 3=HIGH)

    FUNCTION fn_validate_staging_row (
        p_district_name IN VARCHAR2,
        p_date_str      IN VARCHAR2,
        p_precip_str    IN VARCHAR2,
        p_rain_str      IN VARCHAR2,
        p_hours_str     IN VARCHAR2
    ) RETURN VARCHAR2; -- Returns 'VALID' or rejection reason

    FUNCTION fn_district_open_alerts (
        p_district_id IN NUMBER
    ) RETURN NUMBER;

    -- 2. Procedures
    PROCEDURE sp_process_staging_bulk (
        p_loaded_count   OUT NUMBER,
        p_rejected_count OUT NUMBER
    );

    PROCEDURE sp_recompute_thresholds (
        p_officer_id    IN  NUMBER DEFAULT NULL,
        p_rules_updated OUT NUMBER
    );

    PROCEDURE sp_screen_daily_risk (
        p_target_date    IN  DATE,
        p_alerts_created OUT NUMBER
    );

    PROCEDURE sp_advance_alert_workflow (
        p_alert_id    IN     NUMBER,
        p_officer_id  IN     NUMBER,
        p_action_type IN     VARCHAR2, -- 'ACKNOWLEDGE', 'LOG_ACTION', 'CLOSE'
        p_action_note IN     VARCHAR2 DEFAULT NULL,
        p_status_msg  IN OUT VARCHAR2
    );

    PROCEDURE sp_run_nightly_pipeline (
        p_run_date       IN  DATE DEFAULT TRUNC(SYSDATE) - 1,
        p_summary_report OUT VARCHAR2
    );

END pkg_rainwatch;
/