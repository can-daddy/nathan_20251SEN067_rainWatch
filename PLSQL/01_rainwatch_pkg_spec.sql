-- ============================================================================
-- Purpose: Package specification for pkg_rainwatch declaring analytical
--          functions, bulk staging ingestion with data_source tagging,
--          threshold governance updates, alert workflow enforcement, and
--          nightly screening orchestration.
-- ============================================================================

CREATE OR REPLACE PACKAGE pkg_rainwatch AS

    -- 1. Compute rolling 3-day precipitation sum (target date + 2 prior days)
    FUNCTION fn_get_rolling_3d_rain (
        p_district_id  IN NUMBER,
        p_reading_date IN DATE
    ) RETURN NUMBER;

    -- 2. Evaluate 1-day and 3-day totals against THRESHOLD_RULE (HIGH > MEDIUM > LOW)
    FUNCTION fn_evaluate_risk_level (
        p_district_id  IN NUMBER,
        p_rain_1d_mm   IN NUMBER,
        p_rain_3d_mm   IN NUMBER
    ) RETURN NUMBER;

    -- 3. Validate raw text fields from STG_RAIN prior to type conversion
    FUNCTION fn_validate_staging_row (
        p_district_name IN VARCHAR2,
        p_date_str      IN VARCHAR2,
        p_precip_str    IN VARCHAR2,
        p_rain_str      IN VARCHAR2,
        p_hours_str     IN VARCHAR2
    ) RETURN VARCHAR2;

    -- 4. Count non-closed alerts for a district
    FUNCTION fn_district_open_alerts (
        p_district_id IN NUMBER
    ) RETURN NUMBER;

    -- 5. Bulk validate STG_RAIN rows, reject invalid/duplicate dates, and load RAIN_READING
    PROCEDURE sp_process_staging_bulk (
        p_loaded_count   OUT NUMBER,
        p_rejected_count OUT NUMBER,
        p_data_source    IN  VARCHAR2 DEFAULT 'OPEN_METEO_ERA5'
    );

    -- 6. Recalculate P95 (MEDIUM) and P99 (HIGH) district thresholds from historical data
    PROCEDURE sp_recompute_thresholds (
        p_officer_id    IN  NUMBER DEFAULT NULL,
        p_rules_updated OUT NUMBER
    );

    -- 7. Screen daily rainfall and generate NEW alerts for MEDIUM/HIGH risk
    PROCEDURE sp_screen_daily_risk (
        p_target_date    IN  DATE,
        p_alerts_created OUT NUMBER
    );

    -- 8. Advance alert lifecycle with strict District Jurisdiction & Role enforcement
    PROCEDURE sp_advance_alert_workflow (
        p_alert_id    IN     NUMBER,
        p_officer_id  IN     NUMBER,
        p_action_type IN     VARCHAR2,
        p_action_note IN     VARCHAR2 DEFAULT NULL,
        p_status_msg  IN OUT VARCHAR2
    );

    -- 9. Validate and update a district threshold rule (enforces 3D >= 1D & tier ordering)
    PROCEDURE sp_update_threshold_rule (
        p_rule_id    IN  NUMBER,
        p_min_1d_mm  IN  NUMBER,
        p_min_3d_mm  IN  NUMBER,
        p_officer_id IN  NUMBER,
        p_status_msg OUT VARCHAR2
    );

    -- 10. End-to-End Nightly Screening Orchestrator
    PROCEDURE sp_run_nightly_pipeline (
        p_run_date       IN  DATE DEFAULT TRUNC(SYSDATE) - 1,
        p_summary_report OUT VARCHAR2,
        p_data_source    IN  VARCHAR2 DEFAULT 'OPEN_METEO_ERA5'
    );

END pkg_rainwatch;
/