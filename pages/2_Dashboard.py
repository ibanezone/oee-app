import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd

from core.benchmarks import INDUSTRY_BENCHMARKS
from core.metrics import aggregate_metrics
from utils.charts import (
    kpi_gauge, bullet_benchmark,
    bar_oee_per_line, bar_oee_per_shift, line_oee_trend,
    grouped_bar_oee_teep_ooe, waterfall_time_losses,
    stacked_bar_six_losses, pareto_stop_reasons, heatmap_oee_shift_day,
)

st.set_page_config(page_title="OEE Dashboard", page_icon="📊", layout="wide")
st.title("📊 OEE / TEEP / OOE Dashboard")

if not st.session_state.get("data_loaded"):
    st.warning("⚠️ No data loaded. Go to **Upload** first.")
    st.stop()

metrics_df: pd.DataFrame = st.session_state.metrics_df
stops_df = st.session_state.stops_df
benchmark: dict = st.session_state.benchmark
industry: str = st.session_state.selected_industry

# ── Date filter ───────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Filters")
    metrics_df["date"] = pd.to_datetime(metrics_df["date"])
    d_min, d_max = metrics_df["date"].min().date(), metrics_df["date"].max().date()
    date_range = st.date_input("Date range", value=(d_min, d_max), min_value=d_min, max_value=d_max)
    lines = st.multiselect("Lines", sorted(metrics_df["line"].unique()), default=sorted(metrics_df["line"].unique()))
    shifts = st.multiselect("Shifts", sorted(metrics_df["shift"].unique()), default=sorted(metrics_df["shift"].unique()))

if len(date_range) == 2:
    start_d, end_d = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
    metrics_df = metrics_df[
        (metrics_df["date"] >= start_d) & (metrics_df["date"] <= end_d)
    ]

if lines:
    metrics_df = metrics_df[metrics_df["line"].isin(lines)]
if shifts:
    metrics_df = metrics_df[metrics_df["shift"].isin(shifts)]

if metrics_df.empty:
    st.warning("No data matches current filters.")
    st.stop()

# ── Overall aggregated metrics ────────────────────────────────────────────────
total = aggregate_metrics(metrics_df, ["line"]).iloc[:0].copy()  # empty template
# Re-aggregate across everything
import numpy as np

def overall(df):
    ppt = df["planned_production_time_min"].sum()
    run = df["run_time_min"].sum()
    prod_sec = df["productive_seconds"].sum()
    good = df["good_units"].sum()
    total_u = df["total_units_produced"].sum()
    cal = df["total_calendar_minutes"].sum()
    op = df["operating_time_min"].sum()

    avail = run / ppt if ppt > 0 else 0
    perf = (prod_sec / (run * 60)) if run > 0 else 0
    perf = min(perf, 1.0)
    qual = good / total_u if total_u > 0 else 0
    oee = avail * perf * qual
    util = ppt / cal if cal > 0 else 0
    teep = oee * util
    ooe_av = run / op if op > 0 else 0
    ooe = ooe_av * perf * qual
    return avail, perf, qual, oee, teep, util, ooe

avail, perf, qual, oee, teep, util, ooe = overall(metrics_df)

# ── Top KPI Row ───────────────────────────────────────────────────────────────
st.subheader(f"Overall KPIs — {industry}")
c1, c2, c3, c4, c5, c6 = st.columns(6)

bm = benchmark
oee_wc = bm["oee_world_class"]
oee_good = bm["oee_good"]
oee_poor = bm["oee_poor"]

with c1:
    fig = kpi_gauge(oee, "OEE", oee_wc, oee_good, oee_poor)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
with c2:
    fig = kpi_gauge(avail, "Availability", bm["availability_target"], bm["availability_target"] - 5, bm["availability_target"] - 15)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
with c3:
    fig = kpi_gauge(perf, "Performance", bm["performance_target"], bm["performance_target"] - 5, bm["performance_target"] - 15)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
with c4:
    fig = kpi_gauge(qual, "Quality", bm["quality_target"], bm["quality_target"] - 1, bm["quality_target"] - 5)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
with c5:
    fig = kpi_gauge(teep, "TEEP", bm["teep_world_class"], bm["teep_average"] + 10, bm["teep_average"])
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
with c6:
    fig = kpi_gauge(util, "Utilization", 80, 65, 50)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

# ── Benchmark comparison panel ────────────────────────────────────────────────
st.markdown("---")
st.subheader("Benchmark Comparison")

col_left, col_right = st.columns([2, 1])

with col_left:
    for metric, label, value, ind_avg, good_t, wc_t in [
        ("OEE", "OEE", oee, bm["oee_average"], bm["oee_good"], bm["oee_world_class"]),
        ("Availability", "Availability", avail, bm["availability_target"] - 10, bm["availability_target"] - 2, bm["availability_target"]),
        ("Performance", "Performance", perf, bm["performance_target"] - 10, bm["performance_target"] - 3, bm["performance_target"]),
        ("Quality", "Quality", qual, bm["quality_target"] - 5, bm["quality_target"] - 1, bm["quality_target"]),
        ("TEEP", "TEEP", teep, bm["teep_average"], bm["teep_average"] + 10, bm["teep_world_class"]),
    ]:
        fig = bullet_benchmark(value, label, ind_avg, good_t, wc_t)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

with col_right:
    st.markdown("### Gap to World Class")
    for label, value, target in [
        ("OEE", oee * 100, bm["oee_world_class"]),
        ("Availability", avail * 100, bm["availability_target"]),
        ("Performance", perf * 100, bm["performance_target"]),
        ("Quality", qual * 100, bm["quality_target"]),
        ("TEEP", teep * 100, bm["teep_world_class"]),
    ]:
        gap = value - target
        color = "green" if gap >= 0 else "red"
        sign = "+" if gap >= 0 else ""
        st.markdown(f"**{label}**: {value:.1f}% &nbsp; <span style='color:{color}'>{sign}{gap:.1f} pp</span>", unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 🏭 Hidden Factory")
    extra_pct = (teep * 100)
    if teep > 0:
        uplift = (oee_wc / 100 * 100) / (teep * 100) - 1 if teep < oee_wc / 100 else 0
        st.info(
            f"Your **TEEP is {teep*100:.1f}%**.  \n"
            f"If you ran 24/7 at current OEE ({oee*100:.1f}%), "
            f"you would capture **{(1/util - 1)*100:.0f}% more calendar time** "
            f"as productive output."
        )

# ── Charts ────────────────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("Charts")

tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8 = st.tabs([
    "OEE by Line", "OEE by Shift", "Trend", "OEE/TEEP/OOE",
    "Waterfall", "Six Losses", "Pareto", "Heatmap",
])

with tab1:
    st.plotly_chart(bar_oee_per_line(metrics_df, benchmark), use_container_width=True)

with tab2:
    st.plotly_chart(bar_oee_per_shift(metrics_df, benchmark), use_container_width=True)

with tab3:
    st.plotly_chart(line_oee_trend(metrics_df), use_container_width=True)

with tab4:
    st.plotly_chart(grouped_bar_oee_teep_ooe(metrics_df), use_container_width=True)

with tab5:
    st.plotly_chart(waterfall_time_losses(metrics_df), use_container_width=True)

with tab6:
    st.plotly_chart(stacked_bar_six_losses(metrics_df, stops_df), use_container_width=True)

with tab7:
    st.plotly_chart(pareto_stop_reasons(stops_df), use_container_width=True)

with tab8:
    st.plotly_chart(heatmap_oee_shift_day(metrics_df), use_container_width=True)

# ── Export ────────────────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("Export")

from core.export import export_excel, export_pdf

col_e1, col_e2 = st.columns(2)

with col_e1:
    if st.button("📥 Generate Excel Report"):
        buf = export_excel(metrics_df, stops_df, benchmark, industry)
        st.download_button("⬇ Download Excel", buf, "oee_report.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

with col_e2:
    if st.button("📄 Generate PDF Summary"):
        buf = export_pdf(metrics_df, industry, benchmark)
        st.download_button("⬇ Download PDF", buf, "oee_summary.pdf", mime="application/pdf")
