-- Phase III - Script 05: Full Verification Check for Screenshots & Defense

ALTER SESSION SET CONTAINER = CDB$ROOT;
SHOW PDBS;
ARCHIVE LOG LIST;

ALTER SESSION SET CONTAINER = b_20251sen067_nathan_rw_db;
SHOW CON_NAME;

SELECT tablespace_name, file_name, bytes/1024/1024 AS size_mb, autoextensible
FROM dba_data_files
UNION ALL
SELECT tablespace_name, file_name, bytes/1024/1024 AS size_mb, autoextensible
FROM dba_temp_files;

SELECT username, default_tablespace, temporary_tablespace, account_status
FROM dba_users
WHERE username = 'NATHAN_ADMIN';

SELECT grantee, granted_role
FROM dba_role_privs
WHERE grantee = 'NATHAN_ADMIN';