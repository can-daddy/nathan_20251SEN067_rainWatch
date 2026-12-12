-- Phase VI - Automated Nightly Screening Job via DBMS_SCHEDULER (00:15 Daily)

BEGIN
    DBMS_SCHEDULER.DROP_JOB(job_name => 'JOB_RAINWATCH_NIGHTLY', force => TRUE);
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

BEGIN
    DBMS_SCHEDULER.CREATE_JOB (
        job_name        => 'JOB_RAINWATCH_NIGHTLY',
        job_type        => 'PLSQL_BLOCK',
        job_action      => 'DECLARE v_rep VARCHAR2(400); BEGIN pkg_rainwatch.sp_run_nightly_pipeline(TRUNC(SYSDATE)-1, v_rep); END;',
        start_date      => TRUNC(SYSDATE) + 1 + (15 / 1440), -- Next 00:15 AM
        repeat_interval => 'FREQ=DAILY;BYHOUR=0;BYMINUTE=15;BYSECOND=0',
        enabled         => TRUE,
        comments        => 'Nightly RainWatch Rwanda staging validation and risk alert screening.'
    );
END;
/

SELECT job_name, state, repeat_interval, next_run_date
FROM user_scheduler_jobs
WHERE job_name = 'JOB_RAINWATCH_NIGHTLY';