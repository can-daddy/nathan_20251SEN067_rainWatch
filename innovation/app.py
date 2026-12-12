"""
File: innovation/app.py
Purpose: Role-based Streamlit dashboard for RainWatch Rwanda connected directly
         to Oracle Database PDB (b_20251sen067_nathan_rw_db). Enforces district
         jurisdiction filtering, sequential alert lifecycle actions, and live
         governance trigger verification.
"""

import streamlit as st
import pandas as pd
import oracledb
import requests
from datetime import date, timedelta

st.set_page_config(page_title="RainWatch Rwanda", layout="wide")

# Oracle Database connection parameters (PDB: b_20251sen067_nathan_rw_db)
DB_USER = "nathan_admin"
DB_PASS = "RainWatchAdmin#2025"
DB_DSN  = "localhost:1521/b_20251sen067_nathan_rw_db"


def get_conn():
    """Open a thin-mode Oracle Database connection."""
    return oracledb.connect(user=DB_USER, password=DB_PASS, dsn=DB_DSN)


def run_query(sql, params=None):
    """Execute a read-only SELECT query and return a pandas DataFrame."""
    try:
        with get_conn() as conn:
            return pd.read_sql(sql, conn, params=params or {})
    except Exception as exc:
        st.error(f"Database query failed: {exc}")
        return pd.DataFrame()


st.title("RainWatch Rwanda – District Rainfall Risk & Response Console")
st.caption("Connected to Oracle PDB: b_20251sen067_nathan_rw_db | Jurisdiction, workflow & governance enforced in PL/SQL")

tab1, tab2, tab3, tab4 = st.tabs([
    "1. Rainfall & Risk Analytics",
    "2. District Officer (Acknowledge)",
    "3. Sector Officer (Field Actions & Close)",
    "4. Manager & Auditor (Thresholds & Audit Log)"
])

# ============================================================================
# TAB 1: 10-Year District Baselines & Rolling 3-Day Rainfall Trend
# ============================================================================
with tab1:
    with st.expander("Live Open-Meteo Ingestion: Sync Last 3 Days & Screen Yesterday's Risk", expanded=False):
        yesterday = date.today() - timedelta(days=1)
        window_days = [(yesterday - timedelta(days=offset)).isoformat() for offset in (2, 1, 0)]
        st.write(
            f"Fetches real daily precipitation for **{window_days[0]} to {window_days[2]}** across all 12 districts "
            "(36 rows) so Oracle's 3-day rolling sum (`fn_get_rolling_3d_rain`) has a complete 3-day window, "
            "stages them in `STG_RAIN`, and runs `pkg_rainwatch.sp_run_nightly_pipeline`."
        )
        if st.button("Fetch Last 3 Days & Run Oracle Screening Pipeline", type="primary"):
            try:
                df_dists = run_query("SELECT district_name, latitude, longitude FROM district ORDER BY district_id")
                staged_rows = []
                for _, row in df_dists.iterrows():
                    resp = requests.get(
                        "https://api.open-meteo.com/v1/forecast",
                        params={
                            "latitude": float(row["LATITUDE"]),
                            "longitude": float(row["LONGITUDE"]),
                            "daily": "precipitation_sum,rain_sum,precipitation_hours",
                            "timezone": "Africa/Kigali",
                            "past_days": 4,
                            "forecast_days": 1,
                        },
                        timeout=15,
                    )
                    resp.raise_for_status()
                    daily = resp.json().get("daily", {})
                    dates = daily.get("time", [])
                    for target_day in window_days:
                        if target_day in dates:
                            idx = dates.index(target_day)
                            staged_rows.append({
                                "dname": row["DISTRICT_NAME"],
                                "rdate": target_day,
                                "precip": str(daily["precipitation_sum"][idx] or 0.0),
                                "rain": str(daily["rain_sum"][idx] or 0.0),
                                "hours": str(daily["precipitation_hours"][idx] or 0.0),
                            })

                with get_conn() as conn:
                    cur = conn.cursor()
                    cur.executemany(
                        """
                        INSERT INTO stg_rain (
                            raw_district_name, raw_reading_date, raw_precipitation_mm, raw_rain_mm, raw_precip_hours
                        ) VALUES (:dname, :rdate, :precip, :rain, :hours)
                        """,
                        staged_rows,
                    )
                    conn.commit()

                    report = cur.var(str)
                    cur.callproc("pkg_rainwatch.sp_run_nightly_pipeline", [yesterday, report])
                    st.success(f"Pipeline Completed -> {report.getvalue()}")

                df_latest = run_query("""
                    SELECT d.district_name,
                           r.reading_date,
                           r.precipitation_mm AS rain_1d_mm,
                           pkg_rainwatch.fn_get_rolling_3d_rain(d.district_id, r.reading_date) AS rolling_3d_mm,
                           rl.risk_code AS screened_risk
                    FROM rain_reading r
                    JOIN district d ON r.district_id = d.district_id
                    JOIN risk_level rl ON rl.risk_level_id = pkg_rainwatch.fn_evaluate_risk_level(
                        d.district_id,
                        r.precipitation_mm,
                        pkg_rainwatch.fn_get_rolling_3d_rain(d.district_id, r.reading_date)
                    )
                    WHERE r.reading_date = :ydt
                    ORDER BY rolling_3d_mm DESC
                """, {"ydt": yesterday})
                if not df_latest.empty:
                    st.dataframe(df_latest, use_container_width=True, hide_index=True)
            except Exception as exc:
                st.error(f"Live ingestion failed: {exc}")

    st.subheader("10-Year District Rainfall Baselines (P95 / P99 Thresholds)")
    df_summary = run_query("SELECT * FROM vw_district_rain_summary ORDER BY p95_1d_mm DESC")
    st.dataframe(df_summary, use_container_width=True, hide_index=True)

    if not df_summary.empty:
        col1, col2 = st.columns([1, 2])
        with col1:
            sel_dist = st.selectbox("Select District for Trend Chart", df_summary["DISTRICT_NAME"].tolist())
            start_dt = st.date_input("Start Date", pd.to_datetime("2023-04-25"))
            end_dt   = st.date_input("End Date", pd.to_datetime("2023-05-10"))
        with col2:
            df_rain = run_query("""
                SELECT r.reading_date,
                       r.precipitation_mm AS rain_1d_mm,
                       SUM(r.precipitation_mm) OVER (
                           PARTITION BY r.district_id ORDER BY r.reading_date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
                       ) AS rolling_3d_mm
                FROM rain_reading r
                JOIN district d ON r.district_id = d.district_id
                WHERE d.district_name = :dist
                  AND r.reading_date BETWEEN :s_dt AND :e_dt
                ORDER BY r.reading_date
            """, {"dist": sel_dist, "s_dt": start_dt, "e_dt": end_dt})
            if not df_rain.empty:
                df_rain["READING_DATE"] = pd.to_datetime(df_rain["READING_DATE"])
                st.line_chart(df_rain.set_index("READING_DATE")[["RAIN_1D_MM", "ROLLING_3D_MM"]])

# ============================================================================
# TAB 2: District Disaster Officer (Strict District Jurisdiction)
# ============================================================================
with tab2:
    st.subheader("Active & Historical District Risk Alerts")
    df_alerts = run_query("SELECT * FROM vw_alert_details ORDER BY alert_id")
    st.dataframe(df_alerts, use_container_width=True, hide_index=True)

    new_alerts = df_alerts[df_alerts["STATUS"] == "NEW"] if not df_alerts.empty else pd.DataFrame()
    if not new_alerts.empty:
        st.markdown("### Acknowledge a `NEW` Alert")
        test_cross = st.checkbox(
            "Test Mode: Show officers from other districts (to verify ORA-20012 cross-district block)",
            value=False
        )
        c1, c2, c3 = st.columns(3)
        alert_id = c1.selectbox(
            "Alert ID",
            new_alerts["ALERT_ID"].tolist(),
            format_func=lambda x: f"Alert #{x} — {new_alerts.loc[new_alerts['ALERT_ID']==x, 'DISTRICT_NAME'].values[0]}"
        )
        target_dist = new_alerts.loc[new_alerts["ALERT_ID"] == alert_id, "DISTRICT_NAME"].values[0]

        if test_cross:
            officers = run_query("""
                SELECT o.officer_id, o.full_name, d.district_name
                FROM officer o LEFT JOIN district d ON o.district_id = d.district_id
                WHERE o.role_name = 'District Disaster Officer'
                ORDER BY d.district_name
            """)
        else:
            officers = run_query("""
                SELECT o.officer_id, o.full_name, d.district_name
                FROM officer o JOIN district d ON o.district_id = d.district_id
                WHERE o.role_name = 'District Disaster Officer'
                  AND d.district_name = :dist
            """, {"dist": target_dist})

        off_map = dict(zip(officers["FULL_NAME"], officers["OFFICER_ID"]))
        off_name = c2.selectbox("Authorized District Officer", list(off_map.keys()))

        if c3.button("Acknowledge Alert", type="primary"):
            try:
                with get_conn() as conn:
                    cur = conn.cursor()
                    msg = cur.var(str)
                    cur.callproc(
                        "pkg_rainwatch.sp_advance_alert_workflow",
                        [int(alert_id), int(off_map[off_name]), "ACKNOWLEDGE", None, msg]
                    )
                    st.success(msg.getvalue())
                    st.rerun()
            except oracledb.DatabaseError as e:
                st.error(f"Oracle Jurisdiction Guard Blocked Action: {e}")
    else:
        st.info("No NEW alerts waiting for acknowledgment.")

# ============================================================================
# TAB 3: Sector Officer (Field Actions & Verified Closure)
# ============================================================================
with tab3:
    st.subheader("Field Response Logging & Alert Closure")
    df_alerts_3 = run_query("SELECT * FROM vw_alert_details ORDER BY alert_id")
    open_for_action = df_alerts_3[df_alerts_3["STATUS"].isin(["ACKNOWLEDGED", "ACTION_TAKEN"])] if not df_alerts_3.empty else pd.DataFrame()
    ready_to_close  = df_alerts_3[df_alerts_3["STATUS"] == "ACTION_TAKEN"] if not df_alerts_3.empty else pd.DataFrame()

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("### 1. Log Field Response (`ALERT_ACTION`)")
        if not open_for_action.empty:
            act_alert_id = st.selectbox(
                "Select Acknowledged Alert",
                open_for_action["ALERT_ID"].tolist(),
                format_func=lambda x: f"Alert #{x} — {open_for_action.loc[open_for_action['ALERT_ID']==x, 'DISTRICT_NAME'].values[0]} ({open_for_action.loc[open_for_action['ALERT_ID']==x, 'STATUS'].values[0]})",
                key="act_sel"
            )
            act_dist = open_for_action.loc[open_for_action["ALERT_ID"] == act_alert_id, "DISTRICT_NAME"].values[0]
            sec_officers = run_query("""
                SELECT o.officer_id, o.full_name
                FROM officer o JOIN district d ON o.district_id = d.district_id
                WHERE o.role_name = 'Sector Officer' AND d.district_name = :dist
            """, {"dist": act_dist})
            sec_map = dict(zip(sec_officers["FULL_NAME"], sec_officers["OFFICER_ID"]))
            sec_name = st.selectbox("District's Sector Officer", list(sec_map.keys()))
            note = st.text_input("Action Taken", "Cleared drainage channels and notified flood-zone households.")
            if st.button("Save Field Action", type="primary"):
                try:
                    with get_conn() as conn:
                        cur = conn.cursor()
                        msg = cur.var(str)
                        cur.callproc(
                            "pkg_rainwatch.sp_advance_alert_workflow",
                            [int(act_alert_id), int(sec_map[sec_name]), "LOG_ACTION", note, msg]
                        )
                        st.success(msg.getvalue())
                        st.rerun()
                except oracledb.DatabaseError as e:
                    st.error(str(e))
        else:
            st.info("Acknowledge a NEW alert in Tab 2 first.")

    with c2:
        st.markdown("### 2. Close Verified Alert (`ACTION_TAKEN` Only)")
        if not ready_to_close.empty:
            close_id = st.selectbox(
                "Alert Ready to Close",
                ready_to_close["ALERT_ID"].tolist(),
                format_func=lambda x: f"Alert #{x} — {ready_to_close.loc[ready_to_close['ALERT_ID']==x, 'DISTRICT_NAME'].values[0]}",
                key="close_sel"
            )
            close_dist = ready_to_close.loc[ready_to_close["ALERT_ID"] == close_id, "DISTRICT_NAME"].values[0]
            dist_off = run_query("""
                SELECT o.officer_id, o.full_name
                FROM officer o JOIN district d ON o.district_id = d.district_id
                WHERE o.role_name = 'District Disaster Officer' AND d.district_name = :dist
            """, {"dist": close_dist})
            close_off_id = int(dist_off["OFFICER_ID"].values[0])
            st.caption(f"Closing Officer: **{dist_off['FULL_NAME'].values[0]}**")

            if st.button("Close Alert", type="primary"):
                try:
                    with get_conn() as conn:
                        cur = conn.cursor()
                        msg = cur.var(str)
                        cur.callproc(
                            "pkg_rainwatch.sp_advance_alert_workflow",
                            [int(close_id), close_off_id, "CLOSE", None, msg]
                        )
                        st.success(msg.getvalue())
                        st.rerun()
                except oracledb.DatabaseError as e:
                    st.error(f"Oracle Trigger / Procedure Blocked Closure: {e}")
        else:
            st.info("No alerts at ACTION_TAKEN status yet. Log a field action on the left first.")

    st.markdown("### Recorded Field Actions (`ALERT_ACTION`)")
    df_actions = run_query("""
        SELECT aa.action_id, aa.alert_id, d.district_name, o.full_name AS recorded_by, aa.action_taken, aa.action_time
        FROM alert_action aa
        JOIN officer o ON aa.recorded_by = o.officer_id
        JOIN alert a ON aa.alert_id = a.alert_id
        JOIN rain_reading r ON a.reading_id = r.reading_id
        JOIN district d ON r.district_id = d.district_id
        ORDER BY aa.action_id
    """)
    st.dataframe(df_actions, use_container_width=True, hide_index=True)

# ============================================================================
# TAB 4: Manager & Auditor Governance (Weekend/Holiday Lock & AUDIT_LOG)
# ============================================================================
with tab4:
    st.subheader("Threshold Governance (Weekend & Holiday Trigger Test)")
    df_rules = run_query("""
        SELECT tr.rule_id, d.district_name, rl.risk_code, tr.min_1d_rain_mm, tr.min_3d_rain_mm, tr.updated_at
        FROM threshold_rule tr
        JOIN district d ON tr.district_id = d.district_id
        JOIN risk_level rl ON tr.risk_level_id = rl.risk_level_id
        ORDER BY d.district_name, rl.severity_rank
    """)
    if not df_rules.empty:
        c1, c2, c3, c4 = st.columns(4)
        rule_id = c1.selectbox("Rule ID", df_rules["RULE_ID"].tolist())
        new_1d  = c2.number_input("New 1-Day Limit (mm)", min_value=1.0, value=26.5, step=0.5)
        new_3d  = c3.number_input("New 3-Day Limit (mm)", min_value=1.0, value=48.0, step=0.5)
        if c4.button("Update Threshold Rule"):
            try:
                with get_conn() as conn:
                    cur = conn.cursor()
                    cur.execute(
                        "UPDATE threshold_rule SET min_1d_rain_mm = :m1, min_3d_rain_mm = :m3, updated_by = 7, updated_at = SYSTIMESTAMP WHERE rule_id = :rid",
                        {"m1": new_1d, "m3": new_3d, "rid": int(rule_id)}
                    )
                    conn.commit()
                    st.success("Threshold rule updated.")
                    st.rerun()
            except oracledb.DatabaseError as e:
                st.error(f"Oracle Governance Trigger Blocked Edit: {e}")

        st.dataframe(df_rules, use_container_width=True, hide_index=True)

    st.subheader("Immutable Compliance Trail (`AUDIT_LOG`)")
    df_audit = run_query("SELECT * FROM audit_log ORDER BY audit_id DESC")
    st.dataframe(df_audit, use_container_width=True, hide_index=True)