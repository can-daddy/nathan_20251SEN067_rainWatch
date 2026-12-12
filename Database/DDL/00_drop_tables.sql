-- Drop views and tables in child-to-parent order for clean rebuilds
DROP VIEW vw_officer_workload;
DROP VIEW vw_district_rain_summary;
DROP VIEW vw_alert_details;

DROP TABLE audit_log CASCADE CONSTRAINTS;
DROP TABLE alert_action CASCADE CONSTRAINTS;
DROP TABLE alert CASCADE CONSTRAINTS;
DROP TABLE rain_reading CASCADE CONSTRAINTS;
DROP TABLE stg_rain CASCADE CONSTRAINTS;
DROP TABLE threshold_rule CASCADE CONSTRAINTS;
DROP TABLE officer CASCADE CONSTRAINTS;
DROP TABLE risk_level CASCADE CONSTRAINTS;
DROP TABLE district CASCADE CONSTRAINTS;