"""
Purpose: Role-based Streamlit dashboard for RainWatch Rwanda connected directly
         to Oracle Database PDB. Implements external secret management (F1),
         true missing-value preservation (F2), forecast data_source tagging (F3),
         CC BY 4.0 Open-Meteo attribution & risk-screening notice (F4),
         PL/SQL threshold governance updates (F5), explicit commits (F6),
         post-rerun flash banners (F7), empty-list guards (F8), duplicate
         staging protection (F9), and bounded audit log queries (F10).
"""

import os
from datetime import date, timedelta
import streamlit as st
import pandas as pd
import oracledb
import requests

st.set_page_config(page_title="RainWatch Rwanda", layout="wide")


def get_db_config():
    """Load Oracle credentials from Streamlit secrets or environment variables (Fix F1)."""
    try:
        if "oracle" in st.secrets:
            cfg = st.secrets["oracle"]
            return cfg["user"], cfg["password"], cfg["dsn"]
    except Exception:
        pass

    user = os.getenv("RAINWATCH_DB_USER")
    password = os.getenv("RAINWATCH_DB_PASS")
    dsn = os.getenv("RAINWATCH_DB_DSN")
    if user and password and dsn:
        return user, password, dsn

    st.error(
        "Database credentials are not configured. Create `.streamlit/secrets.toml` "
        "(copied from `.streamlit/secrets.toml.example`) or set `RAINWATCH_DB_USER`, "
        "`RAINWATCH_DB_PASS`, and `RAINWATCH_DB_DSN` environment variables."
    )
    st.stop()


DB_USER, DB_PASS, DB_DSN = get_db_config()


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


# Header, Open-Meteo CC BY 4.0 Attribution, and Operational Disclaimer (Fix F4)
st.title("RainWatch Rwanda – District Rainfall Risk & Response Console")
st.caption(
    "Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0) | "
    "Connected to Oracle PDB (`b_20251sen067_nathan_rw_db`) | Business rules enforced in PL/SQL"
)
st.info(
    "**Operational Notice:** RainWatch Rwanda is a district-level rainfall risk-screening and response-tracking "
    "tool designed to support local disaster officers; it does not replace official Meteo Rwanda weather forecasts or warnings."
)

# Display post-rerun flash messages so users always see confirmation banners (Fix F7)
if "flash_success" in st.session_state:
    st.success(st.session_state.pop("flash_success"))
if "flash_warning" in st.session_state:
    st.warning(st.session_state.pop("flash_warning"))

tab1, tab2, tab3, tab4 = st.tabs([
    "1. Rainfall & Risk Analytics",
    "2. District Officer (Acknowledge)",
    "3. Sector Officer (Field Actions & Close)",
    "4. Manager & Auditor (Thresholds & Audit Log)"
])

# ============================================================================
# TAB 1: 10-Year District Baselines & Live 3-Day Open-Meteo Ingestion
# ============================================================================
with tab1:
    with st.expander("Live Open-Meteo Ingestion: Sync Last 3 Days & Screen Yesterday's Risk", expanded=False):
        yesterday = date.today() - timedelta(days=1)
        window_days = [(yesterday - timedelta(days=offset)).isoformat() for offset in (2, 1, 0)]
        st.write(
            f"Fetches daily precipitation for **{window_days[0]} to {window_days[2]}** across all 12 districts "
            "(36 rows) from Open-Meteo's forecast archive (`OPEN_METEO_FORECAST`), preserves any missing values "
            "for PL/SQL rejection, skips duplicate dates, and runs `pkg_rainwatch.sp_run_nightly_pipeline`."
        )
        simulate_null = st.checkbox(
            "QA Test: Simulate 1 missing precipitation value (verifies PL/SQL MISSING_REQUIRED_FIELD rejection)",
            value=False
        )
        if st.button("Fetch Last 3 Days & Run Oracle Screening Pipeline", type="primary"):
            try:
                df_dists = run_query("SELECT district_name, latitude, longitude FROM district ORDER BY district_id")
                if df_dists.empty:
                    st.warning("No districts found in DISTRICT table.")
                else:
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
                                raw_precip = daily["precipitation_sum"][idx]
                                raw_rain   = daily["rain_sum"][idx]
                                raw_hours  = daily["precipitation_hours"][idx]

                                # Preserve None as NULL instead of turning missing values into 0.0 (Fix F2)
                                staged_rows.append({
                                    "dname": row["DISTRICT_NAME"],
                                    "rdate": target_day,
                                    "precip": None if raw_precip is None else str(raw_precip),
                                    "rain":   None if raw_rain is None else str(raw_rain),
                                    "hours":  None if raw_hours is None else str(raw_hours),
                                })

                    if simulate_null and staged_rows:
                        staged_rows[0]["precip"] = None

                    with get_conn() as conn:
                        cur = conn.cursor()
                        # Clear any leftover unprocessed staging rows before inserting (Fix F9)
                        cur.execute("DELETE FROM stg_rain")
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
                        cur.callproc(
                            "pkg_rainwatch.sp_run_nightly_pipeline",
                            [yesterday, report, "OPEN_METEO_FORECAST"]
                        )
                        conn.commit()  # Explicit commit guarantee (Fix F6)
                        st.success(f"Pipeline Completed -> {report.getvalue()}")

                    df_latest = run_query("""
                        SELECT d.district_name,
                               r.reading_date,
                               r.data_source,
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

        # Empty-list guard before rendering dropdown/button (Fix F8)
        if officers.empty:
            c2.warning(f"No District Disaster Officer is assigned to {target_dist}.")
        else:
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
                        conn.commit()  # Explicit commit (Fix F6)
                        st.session_state["flash_success"] = msg.getvalue()  # Persist across rerun (Fix F7)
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

            # Empty-list guard (Fix F8)
            if sec_officers.empty:
                st.warning(f"No Sector Officer is assigned to {act_dist}.")
            else:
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
                            conn.commit()  # Explicit commit (Fix F6)
                            st.session_state["flash_success"] = msg.getvalue()  # Persist across rerun (Fix F7)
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

            # Empty-list guard (Fix F8)
            if dist_off.empty:
                st.warning(f"No District Disaster Officer is assigned to {close_dist} to close this alert.")
            else:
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
                            conn.commit()  # Explicit commit (Fix F6)
                            st.session_state["flash_success"] = msg.getvalue()  # Persist across rerun (Fix F7)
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
    st.subheader("Threshold Governance (PL/SQL Validation & Weekend/Holiday Trigger)")
    df_rules = run_query("""
        SELECT tr.rule_id, d.district_name, rl.risk_code, tr.min_1d_rain_mm, tr.min_3d_rain_mm, tr.updated_at
        FROM threshold_rule tr
        JOIN district d ON tr.district_id = d.district_id
        JOIN risk_level rl ON tr.risk_level_id = rl.risk_level_id
        ORDER BY d.district_name, rl.severity_rank
    """)
    df_mgrs = run_query("""
        SELECT officer_id, full_name
        FROM officer
        WHERE role_name = 'System Manager / Auditor'
        ORDER BY officer_id
    """)

    if df_rules.empty:
        st.warning("No threshold rules found in THRESHOLD_RULE.")
    elif df_mgrs.empty:
        st.warning("No System Manager / Auditor officer is configured in OFFICER.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        rule_id = c1.selectbox(
            "Rule ID",
            df_rules["RULE_ID"].tolist(),
            format_func=lambda r: (
                f"#{r} — {df_rules.loc[df_rules['RULE_ID']==r, 'DISTRICT_NAME'].values[0]} "
                f"({df_rules.loc[df_rules['RULE_ID']==r, 'RISK_CODE'].values[0]})"
            )
        )
        # Load the selected rule's current limits as defaults (Fix F5)
        sel_row = df_rules[df_rules["RULE_ID"] == rule_id].iloc[0]
        cur_1d = float(sel_row["MIN_1D_RAIN_MM"])
        cur_3d = float(sel_row["MIN_3D_RAIN_MM"])

        new_1d = c2.number_input("New 1-Day Limit (mm)", min_value=1.0, value=cur_1d, step=0.5, key=f"m1_{rule_id}")
        new_3d = c3.number_input("New 3-Day Limit (mm)", min_value=1.0, value=cur_3d, step=0.5, key=f"m3_{rule_id}")
        mgr_id = int(df_mgrs["OFFICER_ID"].iloc[0])
        c4.caption(f"Manager: **{df_mgrs['FULL_NAME'].iloc[0]}**")

        if c4.button("Update Threshold Rule", type="primary"):
            if new_3d < new_1d:
                st.error("Validation Error: 3-day limit must be greater than or equal to 1-day limit.")
            else:
                try:
                    with get_conn() as conn:
                        cur = conn.cursor()
                        msg = cur.var(str)
                        # Execute threshold update through PL/SQL procedure (Fix F5)
                        cur.callproc(
                            "pkg_rainwatch.sp_update_threshold_rule",
                            [int(rule_id), float(new_1d), float(new_3d), mgr_id, msg]
                        )
                        conn.commit()
                        st.session_state["flash_success"] = msg.getvalue()
                        st.rerun()
                except oracledb.DatabaseError as e:
                    st.error(f"Oracle Governance Trigger Blocked Edit: {e}")

        st.dataframe(df_rules, use_container_width=True, hide_index=True)

    st.subheader("Immutable Compliance Trail (`AUDIT_LOG` — Latest 150 Entries)")
    # Limit audit log query to latest 150 rows for scalability (Fix F10)
    df_audit = run_query("SELECT * FROM audit_log ORDER BY audit_id DESC FETCH FIRST 150 ROWS ONLY")
    st.dataframe(df_audit, use_container_width=True, hide_index=True)