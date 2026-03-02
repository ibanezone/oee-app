from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd

from utils.charts import pareto_stop_reasons, scatter_freq_duration

st.set_page_config(page_title="Stop Analysis", page_icon="🛑", layout="wide")
st.title("🛑 Stop Analysis")

if not st.session_state.get("data_loaded"):
    st.warning("⚠️ No data loaded. Go to **Upload** first.")
    st.stop()

stops_df: pd.DataFrame | None = st.session_state.stops_df
metrics_df: pd.DataFrame = st.session_state.metrics_df

if stops_df is None or len(stops_df) == 0:
    st.info("No stops data was uploaded. Stop analysis requires a stops/downtime file.")
    st.subheader("Estimated Loss Breakdown (from production metrics)")
    loss_cols = ["line", "shift", "date", "planned_stop_time_min", "unplanned_stop_time_min",
                 "performance_loss_min", "quality_loss_min"]
    avail = [c for c in loss_cols if c in metrics_df.columns]
    st.dataframe(metrics_df[avail].head(50), use_container_width=True)
    st.stop()

# Prepare stops
stops = stops_df.copy()
if "stop_start" in stops.columns and "stop_end" in stops.columns:
    stops["stop_start"] = pd.to_datetime(stops["stop_start"])
    stops["stop_end"] = pd.to_datetime(stops["stop_end"])
    stops["duration_min"] = (stops["stop_end"] - stops["stop_start"]).dt.total_seconds() / 60
    stops["duration_min"] = stops["duration_min"].clip(lower=0)

# ── Sidebar filters ───────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Filters")
    if "line" in stops.columns:
        sel_lines = st.multiselect("Line", sorted(stops["line"].unique()), default=sorted(stops["line"].unique()))
        stops = stops[stops["line"].isin(sel_lines)]

    if "date" in stops.columns:
        stops["date"] = pd.to_datetime(stops["date"])
        d_min, d_max = stops["date"].min().date(), stops["date"].max().date()
        dr = st.date_input("Date range", value=(d_min, d_max), min_value=d_min, max_value=d_max)
        if len(dr) == 2:
            stops = stops[(stops["date"] >= pd.Timestamp(dr[0])) & (stops["date"] <= pd.Timestamp(dr[1]))]

    if "stop_type" in stops.columns:
        types = st.multiselect("Stop Type", stops["stop_type"].unique(), default=list(stops["stop_type"].unique()))
        stops = stops[stops["stop_type"].isin(types)]

    if "stop_category" in stops.columns:
        cats = st.multiselect("Category", stops["stop_category"].unique(), default=list(stops["stop_category"].unique()))
        stops = stops[stops["stop_category"].isin(cats)]

# ── KPI row ───────────────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Stop Events", len(stops))
if "duration_min" in stops.columns:
    c2.metric("Total Time Lost", f"{stops['duration_min'].sum():.0f} min")
    c3.metric("Avg Duration", f"{stops['duration_min'].mean():.1f} min")
    if "stop_type" in stops.columns:
        unplanned_pct = (stops["stop_type"].str.lower() == "unplanned").mean() * 100
        c4.metric("Unplanned %", f"{unplanned_pct:.1f}%")

# ── Full stops table ──────────────────────────────────────────────────────────
st.subheader("All Stop Events")
display_cols = [c for c in ["line", "shift", "date", "stop_start", "stop_end",
                              "duration_min", "stop_type", "stop_category", "stop_reason"]
                if c in stops.columns]
st.dataframe(
    stops[display_cols].sort_values("duration_min", ascending=False) if "duration_min" in stops.columns
    else stops[display_cols],
    use_container_width=True,
)

# ── Aggregated by reason ──────────────────────────────────────────────────────
if "stop_reason" in stops.columns and "duration_min" in stops.columns:
    st.subheader("Total Time Lost by Reason (sorted)")
    reason_agg = (
        stops.groupby("stop_reason")
        .agg(events=("duration_min", "count"), total_min=("duration_min", "sum"),
             avg_min=("duration_min", "mean"))
        .sort_values("total_min", ascending=False)
        .reset_index()
    )
    reason_agg["total_min"] = reason_agg["total_min"].round(1)
    reason_agg["avg_min"] = reason_agg["avg_min"].round(1)
    st.dataframe(reason_agg, use_container_width=True)

# ── Charts ────────────────────────────────────────────────────────────────────
st.subheader("Charts")
tab1, tab2 = st.tabs(["Pareto", "Frequency vs Duration"])

with tab1:
    st.plotly_chart(pareto_stop_reasons(stops), use_container_width=True)

with tab2:
    st.plotly_chart(scatter_freq_duration(stops), use_container_width=True)

# ── Avg duration by category ──────────────────────────────────────────────────
if "stop_category" in stops.columns and "duration_min" in stops.columns:
    st.subheader("Average Stop Duration by Category")
    cat_agg = (
        stops.groupby("stop_category")["duration_min"]
        .agg(["count", "mean", "sum"])
        .rename(columns={"count": "Events", "mean": "Avg Duration (min)", "sum": "Total (min)"})
        .round(1)
        .sort_values("Total (min)", ascending=False)
    )
    st.dataframe(cat_agg, use_container_width=True)
