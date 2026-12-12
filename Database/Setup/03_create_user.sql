-- Phase III - Script 03: Create Project Admin User & Grant Privileges

ALTER SESSION SET CONTAINER = b_20251sen067_nathan_rw_db;

CREATE USER nathan_admin IDENTIFIED BY "RainWatchAdmin#2025"
  DEFAULT TABLESPACE rainwatch_data
  TEMPORARY TABLESPACE rainwatch_temp
  QUOTA UNLIMITED ON rainwatch_data
  QUOTA UNLIMITED ON rainwatch_idx;

GRANT CONNECT, RESOURCE, DBA TO nathan_admin;
GRANT CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE SEQUENCE,
      CREATE PROCEDURE, CREATE TRIGGER, CREATE JOB TO nathan_admin;

SELECT username, default_tablespace, temporary_tablespace, account_status
FROM dba_users
WHERE username = 'NATHAN_ADMIN';