"""
Maintenance Analysis — Preventive vs Corrective Maintenance
============================================================
Compares PM (planned/preventive) vs CM (corrective/unplanned) stops
per production line and over time.

Key KPIs
--------
- Planned Maintenance % (PMP) = PM time / (PM + CM time) × 100  [target: ≥ 85%]
- PM:CM Ratio = PM events / CM events                            [target: > 4:1]
- MTTR = avg CM stop duration                                    [lower is better]
- MTBF = avg time between CM stops per line                      [higher is better]
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from core.benchmarks import MAINTENANCE_BENCHMARKS

st.set_page_config(page_title="Maintenance Analysis", page_icon="🔧", layout="wide")
st.title("🔧 Maintenance Analysis — Preventive vs Corrective")

if not st.session_state.get("data_loaded"):
    st.warning("⚠️ No data loaded. Go to **Upload** first.")
    st.stop()

stops_df: pd.DataFrame | None = st.session_state.stops_df

if stops_df is None or len(stops_df) == 0:
    st.info(
        "No stops data was uploaded. Maintenance analysis requires a stops/downtime file "
        "with `stop_type` (planned/unplanned) and ideally `stop_category` columns."
    )
    st.stop()

# ── Prepare stops ─────────────────────────────────────────────────────────────
stops = stops_df.copy()

# Ensure timestamps and duration
if "stop_start" in stops.columns and "stop_end" in stops.columns:
    stops["stop_start"] = pd.to_datetime(stops["stop_start"])
    stops["stop_end"]   = pd.to_datetime(stops["stop_end"])
    stops["duration_min"] = (
        (stops["stop_end"] - stops["stop_start"]).dt.total_seconds() / 60
    ).clip(lower=0)
elif "duration_min" not in stops.columns:
    st.error("Stops data must contain either `stop_start` + `stop_end` or `duration_min`.")
    st.stop()

# Derive date if missing
if "date" not in stops.columns and "stop_start" in stops.columns:
    stops["date"] = stops["stop_start"].dt.date

# ── Classify PM / CM ──────────────────────────────────────────────────────────
# PM = planned maintenance stops (proactive, scheduled)
# CM = corrective/unplanned maintenance stops (reactive, failure-driven)
#
# Logic (applied in priority order):
#  1. stop_category contains "maintenance"  → PM
#  2. stop_category in {"Breakdown","Fault","Failure","Emergency"} → CM
#  3. stop_type == "planned"  → PM  (fallback for non-standard categories)
#  4. stop_type == "unplanned" → CM (fallback)
#  5. Everything else         → Other

PM_CAT_KEYWORDS  = ["maintenance", "preventive", "preventative", "lubrication", "pm "]
CM_CAT_KEYWORDS  = ["breakdown", "fault", "failure", "malfunction", "corrective", "emergency",
                     "small stop", "unplanned"]

def _classify(row) -> str:
    cat   = str(row.get("stop_category", "")).lower()
    stype = str(row.get("stop_type", "")).lower()

    if any(k in cat for k in PM_CAT_KEYWORDS):
        return "PM"
    if any(k in cat for k in CM_CAT_KEYWORDS):
        return "CM"
    if stype == "planned":
        return "PM"
    if stype == "unplanned":
        return "CM"
    return "Other"

stops["maintenance_type"] = stops.apply(_classify, axis=1)

# Maintenance-only subset (exclude Other for ratio calcs)
maint = stops[stops["maintenance_type"].isin(["PM", "CM"])].copy()

if maint.empty:
    st.warning(
        "Could not classify any stops as PM or CM. "
        "Ensure your data has `stop_type` (planned/unplanned) or `stop_category` columns."
    )
    st.stop()

# ── Sidebar filters ───────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Filters")
    if "line" in maint.columns:
        all_lines = sorted(maint["line"].dropna().unique())
        sel_lines = st.multiselect("Production Line", all_lines, default=all_lines)
        maint = maint[maint["line"].isin(sel_lines)]

    if "date" in maint.columns:
        maint["date"] = pd.to_datetime(maint["date"])
        d_min = maint["date"].min().date()
        d_max = maint["date"].max().date()
        dr = st.date_input("Date range", value=(d_min, d_max), min_value=d_min, max_value=d_max)
        if len(dr) == 2:
            maint = maint[
                (maint["date"] >= pd.Timestamp(dr[0])) &
                (maint["date"] <= pd.Timestamp(dr[1]))
            ]

    st.markdown("---")
    st.markdown("**Classification logic**")
    st.caption(
        "PM = planned / scheduled maintenance stops  \n"
        "CM = unplanned / corrective / breakdown stops  \n"
        "Other = changeovers, material shortage, quality checks"
    )

if maint.empty:
    st.warning("No data matches the current filters.")
    st.stop()

# ── Overall KPIs ──────────────────────────────────────────────────────────────
pm = maint[maint["maintenance_type"] == "PM"]
cm = maint[maint["maintenance_type"] == "CM"]

pm_events   = len(pm)
cm_events   = len(cm)
pm_time_min = pm["duration_min"].sum()
cm_time_min = cm["duration_min"].sum()
total_maint_time = pm_time_min + cm_time_min

pmp         = pm_time_min / total_maint_time * 100 if total_maint_time > 0 else 0
pm_cm_ratio = pm_events / cm_events if cm_events > 0 else float("inf")
mttr        = cm["duration_min"].mean() if cm_events > 0 else 0

bm = MAINTENANCE_BENCHMARKS

def _status_pmp(v):
    if v >= bm["planned_maintenance_pct"]["world_class"]: return "✅ World Class"
    if v >= bm["planned_maintenance_pct"]["good"]:        return "🟡 Good"
    if v >= bm["planned_maintenance_pct"]["average"]:     return "🟠 Average"
    return "🔴 Below Average"

def _status_ratio(v):
    if v >= bm["pm_cm_ratio"]["world_class"]: return "✅ World Class"
    if v >= bm["pm_cm_ratio"]["good"]:        return "🟡 Good"
    if v >= bm["pm_cm_ratio"]["average"]:     return "🟠 Average"
    return "🔴 Below Average"

def _status_mttr(v):
    if v <= bm["mttr_minutes"]["world_class"]: return "✅ World Class"
    if v <= bm["mttr_minutes"]["good"]:        return "🟡 Good"
    if v <= bm["mttr_minutes"]["average"]:     return "🟠 Average"
    return "🔴 Below Average"

st.subheader("Overall Maintenance KPIs")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("PM Events",    pm_events)
c2.metric("CM Events",    cm_events)
c3.metric(
    "Planned Maint. % (PMP)",
    f"{pmp:.1f}%",
    delta=f"{pmp - bm['planned_maintenance_pct']['world_class']:.1f} pp vs WC",
    delta_color="normal",
    help="PM time ÷ (PM + CM time) × 100. World-class: ≥ 85%"
)
c4.metric(
    "PM:CM Ratio",
    f"{pm_cm_ratio:.1f}:1" if pm_cm_ratio != float("inf") else "∞",
    help="PM events ÷ CM events. World-class: > 4:1"
)
c5.metric(
    "MTTR (avg CM duration)",
    f"{mttr:.0f} min",
    delta=f"{mttr - bm['mttr_minutes']['world_class']:.0f} min vs WC",
    delta_color="inverse",
    help="Mean Time To Repair — average corrective stop duration. World-class: ≤ 15 min"
)

# Benchmark comparison bar
st.markdown("---")
col_pmp, col_ratio, col_mttr = st.columns(3)

with col_pmp:
    status = _status_pmp(pmp)
    st.markdown(f"**Planned Maintenance %** — {status}")
    fig_pmp = go.Figure(go.Indicator(
        mode="gauge+number",
        value=pmp,
        number={"suffix": "%"},
        gauge={
            "axis": {"range": [0, 100]},
            "bar": {"color": "#2196F3"},
            "steps": [
                {"range": [0,  bm["planned_maintenance_pct"]["poor"]],        "color": "#ffcdd2"},
                {"range": [bm["planned_maintenance_pct"]["poor"],
                           bm["planned_maintenance_pct"]["average"]],          "color": "#ffe0b2"},
                {"range": [bm["planned_maintenance_pct"]["average"],
                           bm["planned_maintenance_pct"]["good"]],             "color": "#fff9c4"},
                {"range": [bm["planned_maintenance_pct"]["good"],
                           bm["planned_maintenance_pct"]["world_class"]],      "color": "#dcedc8"},
                {"range": [bm["planned_maintenance_pct"]["world_class"], 100], "color": "#c8e6c9"},
            ],
            "threshold": {"line": {"color": "green", "width": 3},
                          "thickness": 0.75,
                          "value": bm["planned_maintenance_pct"]["world_class"]},
        },
    ))
    fig_pmp.update_layout(height=220, margin=dict(t=20, b=0, l=20, r=20))
    st.plotly_chart(fig_pmp, use_container_width=True)
    st.caption(f"Target: ≥ {bm['planned_maintenance_pct']['world_class']}% (world-class)")

with col_ratio:
    ratio_display = min(pm_cm_ratio, 8.0)  # cap gauge at 8:1 for readability
    status = _status_ratio(pm_cm_ratio)
    st.markdown(f"**PM:CM Ratio** — {status}")
    fig_ratio = go.Figure(go.Indicator(
        mode="gauge+number",
        value=ratio_display,
        number={"suffix": ":1"},
        gauge={
            "axis": {"range": [0, 8]},
            "bar": {"color": "#2196F3"},
            "steps": [
                {"range": [0, bm["pm_cm_ratio"]["poor"]],             "color": "#ffcdd2"},
                {"range": [bm["pm_cm_ratio"]["poor"],
                           bm["pm_cm_ratio"]["average"]],              "color": "#ffe0b2"},
                {"range": [bm["pm_cm_ratio"]["average"],
                           bm["pm_cm_ratio"]["good"]],                 "color": "#fff9c4"},
                {"range": [bm["pm_cm_ratio"]["good"],
                           bm["pm_cm_ratio"]["world_class"]],          "color": "#dcedc8"},
                {"range": [bm["pm_cm_ratio"]["world_class"], 8],       "color": "#c8e6c9"},
            ],
            "threshold": {"line": {"color": "green", "width": 3},
                          "thickness": 0.75,
                          "value": bm["pm_cm_ratio"]["world_class"]},
        },
    ))
    fig_ratio.update_layout(height=220, margin=dict(t=20, b=0, l=20, r=20))
    st.plotly_chart(fig_ratio, use_container_width=True)
    st.caption(f"Target: > {bm['pm_cm_ratio']['world_class']:.0f}:1 (world-class)")

with col_mttr:
    mttr_display = min(mttr, 120)
    status = _status_mttr(mttr)
    st.markdown(f"**MTTR** — {status}")
    fig_mttr = go.Figure(go.Indicator(
        mode="gauge+number",
        value=mttr_display,
        number={"suffix": " min"},
        gauge={
            "axis": {"range": [0, 120]},
            "bar": {"color": "#2196F3"},
            "steps": [
                {"range": [0, bm["mttr_minutes"]["world_class"]], "color": "#c8e6c9"},
                {"range": [bm["mttr_minutes"]["world_class"],
                           bm["mttr_minutes"]["good"]],           "color": "#dcedc8"},
                {"range": [bm["mttr_minutes"]["good"],
                           bm["mttr_minutes"]["average"]],        "color": "#fff9c4"},
                {"range": [bm["mttr_minutes"]["average"],
                           bm["mttr_minutes"]["poor"]],           "color": "#ffe0b2"},
                {"range": [bm["mttr_minutes"]["poor"], 120],      "color": "#ffcdd2"},
            ],
            "threshold": {"line": {"color": "green", "width": 3},
                          "thickness": 0.75,
                          "value": bm["mttr_minutes"]["world_class"]},
        },
    ))
    fig_mttr.update_layout(height=220, margin=dict(t=20, b=0, l=20, r=20))
    st.plotly_chart(fig_mttr, use_container_width=True)
    st.caption(f"Target: ≤ {bm['mttr_minutes']['world_class']} min (world-class, lower = better)")

# ── PM vs CM by Production Line ───────────────────────────────────────────────
st.markdown("---")
st.subheader("PM vs CM by Production Line")

if "line" in maint.columns:
    line_agg = (
        maint.groupby(["line", "maintenance_type"])
        .agg(events=("duration_min", "count"), total_min=("duration_min", "sum"))
        .reset_index()
    )

    # Pivot for chart
    pm_by_line = line_agg[line_agg["maintenance_type"] == "PM"].set_index("line")
    cm_by_line = line_agg[line_agg["maintenance_type"] == "CM"].set_index("line")
    all_line_names = sorted(maint["line"].dropna().unique())

    tab_time, tab_events = st.tabs(["By Time (minutes)", "By Event Count"])

    with tab_time:
        fig_bar = go.Figure()
        fig_bar.add_trace(go.Bar(
            name="PM (Planned)",
            x=all_line_names,
            y=[pm_by_line.loc[l, "total_min"] if l in pm_by_line.index else 0 for l in all_line_names],
            marker_color="#4CAF50",
            text=[f"{pm_by_line.loc[l, 'total_min']:.0f} min" if l in pm_by_line.index else "0"
                  for l in all_line_names],
            textposition="inside",
        ))
        fig_bar.add_trace(go.Bar(
            name="CM (Corrective)",
            x=all_line_names,
            y=[cm_by_line.loc[l, "total_min"] if l in cm_by_line.index else 0 for l in all_line_names],
            marker_color="#F44336",
            text=[f"{cm_by_line.loc[l, 'total_min']:.0f} min" if l in cm_by_line.index else "0"
                  for l in all_line_names],
            textposition="inside",
        ))
        fig_bar.update_layout(
            barmode="group",
            title="Maintenance Time: PM vs CM per Line",
            yaxis_title="Minutes",
            template="plotly_white",
            legend=dict(x=0.7, y=1),
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    with tab_events:
        fig_cnt = go.Figure()
        fig_cnt.add_trace(go.Bar(
            name="PM Events",
            x=all_line_names,
            y=[pm_by_line.loc[l, "events"] if l in pm_by_line.index else 0 for l in all_line_names],
            marker_color="#4CAF50",
        ))
        fig_cnt.add_trace(go.Bar(
            name="CM Events",
            x=all_line_names,
            y=[cm_by_line.loc[l, "events"] if l in cm_by_line.index else 0 for l in all_line_names],
            marker_color="#F44336",
        ))
        fig_cnt.update_layout(
            barmode="group",
            title="Maintenance Events: PM vs CM per Line",
            yaxis_title="Event Count",
            template="plotly_white",
            legend=dict(x=0.7, y=1),
        )
        st.plotly_chart(fig_cnt, use_container_width=True)

    # ── Per-line KPI table ─────────────────────────────────────────────────────
    st.subheader("Per-Line KPI Summary")
    bm_pmp   = bm["planned_maintenance_pct"]
    bm_ratio = bm["pm_cm_ratio"]
    bm_mttr  = bm["mttr_minutes"]

    rows = []
    for line in all_line_names:
        lpm = maint[(maint["line"] == line) & (maint["maintenance_type"] == "PM")]
        lcm = maint[(maint["line"] == line) & (maint["maintenance_type"] == "CM")]

        l_pm_events   = len(lpm)
        l_cm_events   = len(lcm)
        l_pm_time     = lpm["duration_min"].sum()
        l_cm_time     = lcm["duration_min"].sum()
        l_total       = l_pm_time + l_cm_time
        l_pmp         = l_pm_time / l_total * 100 if l_total > 0 else 0
        l_ratio       = l_pm_events / l_cm_events if l_cm_events > 0 else float("inf")
        l_mttr        = lcm["duration_min"].mean() if l_cm_events > 0 else 0

        # MTBF: avg time between CM stops (using stop_start if available)
        l_mtbf = None
        if l_cm_events >= 2 and "stop_start" in lcm.columns:
            cm_sorted = lcm.sort_values("stop_start")
            gaps = cm_sorted["stop_start"].diff().dt.total_seconds().dropna() / 60
            l_mtbf = gaps.mean() if len(gaps) > 0 else None

        rows.append({
            "Line":          line,
            "PM Events":     l_pm_events,
            "CM Events":     l_cm_events,
            "PM Time (min)": round(l_pm_time, 0),
            "CM Time (min)": round(l_cm_time, 0),
            "PMP %":         round(l_pmp, 1),
            "PMP Status":    _status_pmp(l_pmp),
            "PM:CM Ratio":   f"{l_ratio:.1f}:1" if l_ratio != float("inf") else "∞",
            "Ratio Status":  _status_ratio(l_ratio),
            "MTTR (min)":    round(l_mttr, 1),
            "MTTR Status":   _status_mttr(l_mttr),
            "MTBF (min)":    round(l_mtbf, 0) if l_mtbf is not None else "—",
        })

    kpi_df = pd.DataFrame(rows)
    st.dataframe(kpi_df, use_container_width=True, hide_index=True)

# ── Trend over time ────────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("PM vs CM Trend Over Time")

if "date" in maint.columns:
    trend = (
        maint.groupby(["date", "maintenance_type"])["duration_min"]
        .sum()
        .reset_index()
    )
    trend["date"] = pd.to_datetime(trend["date"])
    pm_trend = trend[trend["maintenance_type"] == "PM"].sort_values("date")
    cm_trend = trend[trend["maintenance_type"] == "CM"].sort_values("date")

    fig_trend = go.Figure()
    fig_trend.add_trace(go.Scatter(
        name="PM (Planned)",
        x=pm_trend["date"], y=pm_trend["duration_min"],
        mode="lines+markers", line=dict(color="#4CAF50", width=2),
        fill="tozeroy", fillcolor="rgba(76,175,80,0.10)",
    ))
    fig_trend.add_trace(go.Scatter(
        name="CM (Corrective)",
        x=cm_trend["date"], y=cm_trend["duration_min"],
        mode="lines+markers", line=dict(color="#F44336", width=2),
        fill="tozeroy", fillcolor="rgba(244,67,54,0.10)",
    ))
    fig_trend.update_layout(
        title="Daily PM vs CM Minutes — PM should consistently exceed CM",
        yaxis_title="Minutes",
        template="plotly_white",
        legend=dict(x=0.7, y=1),
    )
    st.plotly_chart(fig_trend, use_container_width=True)
    st.caption(
        "A healthy plant shows the green PM line consistently above the red CM line. "
        "Spikes in CM indicate reactive firefighting — a sign more PM investment is needed."
    )
else:
    st.info("No date column available for trend analysis.")

# ── Stop category breakdown ────────────────────────────────────────────────────
st.markdown("---")
st.subheader("Stop Category Breakdown (Maintenance Stops Only)")

if "stop_category" in maint.columns:
    cat_agg = (
        maint.groupby(["stop_category", "maintenance_type"])
        .agg(events=("duration_min", "count"), total_min=("duration_min", "sum"))
        .reset_index()
        .sort_values("total_min", ascending=False)
    )
    cat_agg["total_min"] = cat_agg["total_min"].round(1)

    fig_cat = px.bar(
        cat_agg,
        x="stop_category", y="total_min",
        color="maintenance_type",
        color_discrete_map={"PM": "#4CAF50", "CM": "#F44336"},
        title="Maintenance Time by Category",
        labels={"stop_category": "Category", "total_min": "Total Minutes",
                "maintenance_type": "Type"},
        template="plotly_white",
    )
    st.plotly_chart(fig_cat, use_container_width=True)

# ── Recommendations ────────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("Maintenance Improvement Recommendations")

rec_col1, rec_col2 = st.columns(2)

with rec_col1:
    st.markdown("#### Benchmarks Used")
    bm_table = pd.DataFrame([
        {
            "KPI":         "Planned Maintenance % (PMP)",
            "Poor":        f"< {bm['planned_maintenance_pct']['poor']}%",
            "Average":     f"≥ {bm['planned_maintenance_pct']['average']}%",
            "Good":        f"≥ {bm['planned_maintenance_pct']['good']}%",
            "World-Class": f"≥ {bm['planned_maintenance_pct']['world_class']}%",
        },
        {
            "KPI":         "PM:CM Ratio",
            "Poor":        f"< {bm['pm_cm_ratio']['poor']:.0f}:1",
            "Average":     f"≥ {bm['pm_cm_ratio']['average']:.0f}:1",
            "Good":        f"≥ {bm['pm_cm_ratio']['good']:.0f}:1",
            "World-Class": f"> {bm['pm_cm_ratio']['world_class']:.0f}:1",
        },
        {
            "KPI":         "MTTR (avg CM duration)",
            "Poor":        f"> {bm['mttr_minutes']['poor']} min",
            "Average":     f"≤ {bm['mttr_minutes']['average']} min",
            "Good":        f"≤ {bm['mttr_minutes']['good']} min",
            "World-Class": f"≤ {bm['mttr_minutes']['world_class']} min",
        },
    ])
    st.dataframe(bm_table, use_container_width=True, hide_index=True)
    st.caption(
        "Sources: Fiix Software (PMP world-class ≥ 85%), TPM methodology (PM:CM > 4:1), "
        "industry convention (MTTR). Lower MTTR = faster recovery."
    )

with rec_col2:
    st.markdown("#### What to Do Next")

    if pmp < bm["planned_maintenance_pct"]["world_class"]:
        gap_pmp = bm["planned_maintenance_pct"]["world_class"] - pmp
        with st.expander(f"🔴 Increase PMP (gap: {gap_pmp:.1f} pp to world-class)", expanded=True):
            st.markdown(f"""
**Current PMP: {pmp:.1f}%** — target ≥ 85%

- 📋 **Schedule more preventive maintenance tasks** — build a recurring PM calendar per line
- 🔍 **Root-cause each CM stop** — identify which equipment drives the most breakdowns
- 📊 **Track Mean Time Between Failures (MTBF)** — increasing MTBF = fewer CM events
- 🏭 **Implement TPM autonomous maintenance** — operators perform daily checks (5S, lubrication)
- 🎯 **Target: shift from reactive to proactive** — every CM stop should trigger a PM task
""")

    if pm_cm_ratio < bm["pm_cm_ratio"]["world_class"]:
        with st.expander(f"🔴 Improve PM:CM Ratio (current: {pm_cm_ratio:.1f}:1, target > 4:1)", expanded=True):
            st.markdown(f"""
**Current PM:CM ratio: {pm_cm_ratio:.1f}:1** — world-class is > 4:1

- ⚙️ **Add 2–3 PM tasks per CM event** — each breakdown should generate at least one PM work order
- 📅 **Use time-based PM intervals** — set monthly/quarterly tasks for high-CM equipment
- 🔧 **Convert reactive work orders to standing PM schedules** — breaks the firefighting cycle
- 📈 **Track PM completion rate** — if PMs are not completed, the ratio stays low regardless
""")

    if mttr > bm["mttr_minutes"]["good"]:
        with st.expander(f"🟡 Reduce MTTR (current: {mttr:.0f} min, target ≤ {bm['mttr_minutes']['good']} min)"):
            st.markdown(f"""
**Current MTTR: {mttr:.0f} min** — target ≤ {bm['mttr_minutes']['good']} min (good), ≤ {bm['mttr_minutes']['world_class']} min (world-class)

- 🛠️ **Pre-stage spare parts** — fast access to common parts cuts repair time significantly
- 📖 **Create repair runbooks** — step-by-step instructions for frequent failure modes
- 🔔 **Implement real-time alerts** — earlier notification = less time to first response
- 👷 **Cross-train technicians** — multi-skill maintenance teams reduce wait time for specialists
""")

    if pmp >= bm["planned_maintenance_pct"]["world_class"] and pm_cm_ratio >= bm["pm_cm_ratio"]["world_class"]:
        st.success(
            f"✅ **World-class maintenance performance!**  \n"
            f"PMP {pmp:.1f}% and PM:CM ratio {pm_cm_ratio:.1f}:1 both exceed world-class targets.  \n"
            "Focus on sustaining these levels and reducing MTTR further."
        )
