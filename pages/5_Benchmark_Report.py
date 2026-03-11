import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

from core.benchmarks import INDUSTRY_BENCHMARKS, BENCHMARK_SOURCES
from core.metrics import aggregate_metrics
from core.export import export_excel, export_pdf

st.set_page_config(page_title="Benchmark Report", page_icon="🏭", layout="wide")
st.title("🏭 Benchmark Report & Improvement Roadmap")

if not st.session_state.get("data_loaded"):
    st.warning("⚠️ No data loaded. Go to **Upload** first.")
    st.stop()

metrics_df: pd.DataFrame = st.session_state.metrics_df
stops_df = st.session_state.stops_df
benchmark: dict = st.session_state.benchmark
industry: str = st.session_state.selected_industry

# Allow changing industry without re-uploading
new_industry = st.selectbox("Compare against industry", list(INDUSTRY_BENCHMARKS.keys()),
                             index=list(INDUSTRY_BENCHMARKS.keys()).index(industry))
benchmark = INDUSTRY_BENCHMARKS[new_industry]

# ── Overall figures ────────────────────────────────────────────────────────────
ppt = metrics_df["planned_production_time_min"].sum()
run = metrics_df["run_time_min"].sum()
prod_sec = metrics_df["productive_seconds"].sum()
good = metrics_df["good_units"].sum()
total_u = metrics_df["total_units_produced"].sum()
cal = metrics_df["total_calendar_minutes"].sum()
op = metrics_df["operating_time_min"].sum()

avail = min(run / ppt, 1.0) if ppt > 0 else 0
perf = min(prod_sec / (run * 60), 1.0) if run > 0 else 0
qual = min(good / total_u, 1.0) if total_u > 0 else 0
oee = avail * perf * qual
util = min(ppt / cal, 1.0) if cal > 0 else 0
teep = oee * util
ooe_av = min(run / op, 1.0) if op > 0 else 0
ooe = ooe_av * perf * qual

bm = benchmark

# ── Benchmark table ────────────────────────────────────────────────────────────
st.subheader(f"Your Performance vs {new_industry} Industry")

rows = [
    ("OEE", oee * 100, bm["oee_average"], bm["oee_good"], bm["oee_world_class"]),
    ("Availability", avail * 100, bm["availability_target"] - 10, bm["availability_target"] - 2, bm["availability_target"]),
    ("Performance", perf * 100, bm["performance_target"] - 10, bm["performance_target"] - 3, bm["performance_target"]),
    ("Quality", qual * 100, bm["quality_target"] - 5, bm["quality_target"] - 1, bm["quality_target"]),
    ("TEEP", teep * 100, bm["teep_average"], bm["teep_average"] + 10, bm["teep_world_class"]),
    ("OOE", ooe * 100, bm["oee_average"] - 5, bm["oee_good"] - 5, bm["oee_world_class"] - 5),
    ("Utilization", util * 100, 40, 55, 70),
]

table_data = []
for label, val, ind_avg, good_t, wc_t in rows:
    gap_wc = val - wc_t
    status = "✅ World Class" if val >= wc_t else ("🟡 Good" if val >= good_t else ("🟠 Average" if val >= ind_avg else "🔴 Below Average"))
    table_data.append({
        "Metric": label,
        "Your Value %": round(val, 1),
        "Industry Average %": ind_avg,
        "Good %": good_t,
        "World Class %": wc_t,
        "Gap to WC (pp)": round(gap_wc, 1),
        "Status": status,
    })

bm_df = pd.DataFrame(table_data)
st.dataframe(bm_df, use_container_width=True, hide_index=True)

# ── Visual gap chart ───────────────────────────────────────────────────────────
st.subheader("Gap to World Class — Visual")

metrics_list = [r for r in rows if r[0] in ("OEE", "Availability", "Performance", "Quality", "TEEP")]
labels = [r[0] for r in metrics_list]
your_vals = [r[1] for r in metrics_list]
wc_vals = [r[4] for r in metrics_list]
gaps = [v - w for v, w in zip(your_vals, wc_vals)]
colors = ["#2ecc71" if g >= 0 else "#e74c3c" for g in gaps]

fig = go.Figure()
fig.add_trace(go.Bar(
    name="Your Value", x=labels, y=your_vals,
    marker_color="#3498db", text=[f"{v:.1f}%" for v in your_vals], textposition="outside",
))
fig.add_trace(go.Scatter(
    name="World Class", x=labels, y=wc_vals,
    mode="markers", marker=dict(symbol="line-ew", size=20, color="black", line=dict(width=3)),
))
fig.update_layout(title="Your Metrics vs World-Class Target",
                  yaxis_title="%", yaxis_range=[0, 110],
                  template="plotly_white", legend=dict(x=0.7, y=1))
st.plotly_chart(fig, use_container_width=True)

# ── Gap analysis & prioritized recommendations ─────────────────────────────────
st.markdown("---")
st.subheader("Prioritized Improvement Recommendations")

component_gaps = {
    "Availability": (avail * 100, bm["availability_target"]),
    "Performance": (perf * 100, bm["performance_target"]),
    "Quality": (qual * 100, bm["quality_target"]),
}
sorted_gaps = sorted(component_gaps.items(), key=lambda x: x[1][0] - x[1][1])

for rank, (component, (val, target)) in enumerate(sorted_gaps, 1):
    gap = val - target
    icon = "🔴" if gap < -10 else ("🟡" if gap < 0 else "✅")

    with st.expander(f"#{rank} — {icon} {component}: {val:.1f}% (target {target}%, gap {gap:+.1f} pp)", expanded=(rank == 1)):
        if component == "Availability":
            st.markdown(f"""
**Root Cause Focus:** Reducing downtime (currently losing ~{metrics_df['total_stop_time_min'].sum():.0f} min total).

**Actions:**
- 🔧 **Implement TPM** (Total Productive Maintenance) — target zero breakdowns
- 📊 **Track MTBF and MTTR** — mean time between/to repair
- 📋 **Standardize changeovers** using SMED methodology to cut planned stop time
- 🚨 **Set up real-time downtime alerts** to reduce response time
""")
            if stops_df is not None and len(stops_df) > 0 and "stop_reason" in stops_df.columns:
                sc = stops_df.copy()
                sc["duration_min"] = (
                    pd.to_datetime(sc["stop_end"]) - pd.to_datetime(sc["stop_start"])
                ).dt.total_seconds() / 60
                top_reasons = sc.groupby("stop_reason")["duration_min"].sum().nlargest(3)
                st.markdown("**Top 3 stop reasons contributing to downtime:**")
                for reason, mins in top_reasons.items():
                    st.markdown(f"- **{reason}**: {mins:.0f} min total lost")

        elif component == "Performance":
            st.markdown(f"""
**Root Cause Focus:** Speed losses — ideal cycle time misalignment or micro-stoppages.

**Actions:**
- ⚙️ **Verify ideal cycle time** setting — performance > 100% means it's set too high
- 📈 **Map speed loss by shift and time of day** to find patterns
- 🔍 **Capture micro-stops** (< 5 min) that don't appear in downtime logs
- 🛠️ **Address bottleneck constraints** — find the slowest stage in the flow
""")
            high_perf = metrics_df.get("flag_performance_over_100", pd.Series([False])).sum()
            if high_perf:
                st.warning(f"⚠️ {high_perf} shift records show Performance > 100% — check your ideal cycle time settings!")

        elif component == "Quality":
            bad_units = total_u - good
            reject_rate = (1 - qual) * 100
            st.markdown(f"""
**Root Cause Focus:** {bad_units:,.0f} rejected units ({reject_rate:.1f}% reject rate).

**Actions:**
- 🔬 **Run SPC (Statistical Process Control)** to detect process drift early
- 🏭 **Investigate startup rejects** — first-off inspections at shift start
- 📊 **Pareto your defect types** — fix the top 20% causing 80% of rejects
- 🔄 **Review process parameters** (temperature, pressure, speed) for drift
""")

# ── TEEP Opportunity ───────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("TEEP Opportunity Analysis")

col1, col2 = st.columns(2)

with col1:
    st.markdown(f"""
**Current TEEP: {teep*100:.1f}%**
**Current Utilization: {util*100:.1f}%** *(Planned Production / Calendar Time)*

The gap between OEE ({oee*100:.1f}%) and TEEP ({teep*100:.1f}%) represents **schedule loss** —
time when equipment isn't even planned to run.
""")

with col2:
    # Simulate adding shifts
    days = metrics_df["date"].nunique()
    current_ppt_per_day = ppt / days if days > 0 else 480
    calendar_per_day = cal / days if days > 0 else 1440

    scenarios = []
    for extra_hours in [0, 2, 4, 8]:
        new_ppt_per_day = min(current_ppt_per_day + extra_hours * 60, calendar_per_day)
        new_util = new_ppt_per_day / calendar_per_day
        new_teep = oee * new_util
        scenarios.append({
            "Scenario": f"+{extra_hours}h/day" if extra_hours > 0 else "Current",
            "PPT/day (min)": round(new_ppt_per_day),
            "Utilization %": round(new_util * 100, 1),
            "TEEP %": round(new_teep * 100, 1),
            "TEEP uplift pp": round((new_teep - teep) * 100, 1),
        })

    sc_df = pd.DataFrame(scenarios)
    st.dataframe(sc_df, use_container_width=True, hide_index=True)
    st.caption("Assumes OEE stays constant at current level. Uplift from scheduling more production time.")

# Industry notes
st.markdown("---")
st.info(f"**{new_industry} Industry Note:** {bm['notes']}")

# ── Benchmark Sources ──────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("Benchmark Data Sources")
st.caption(
    "The industry benchmarks used throughout this app are aggregated from the following "
    "publicly available research and industry reports."
)
for src in BENCHMARK_SOURCES:
    with st.expander(f"**{src['name']}**"):
        st.markdown(f"**URL:** [{src['url']}]({src['url']})")
        st.markdown(src["note"])
        if src.get("key_figures"):
            st.markdown("**Key figures used in this app:**")
            for fig in src["key_figures"]:
                st.markdown(f"- {fig}")

st.info(
    "Benchmarks are indicative and based on published industry surveys. "
    "Actual world-class thresholds vary by plant configuration, product mix, and measurement methodology. "
    "Always validate targets against your own historical data and peer benchmarks."
)

# ── Export ─────────────────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("Export Full Report")

col_e1, col_e2 = st.columns(2)
with col_e1:
    if st.button("📥 Generate Excel Report"):
        buf = export_excel(metrics_df, stops_df, benchmark, new_industry)
        st.download_button("⬇ Download Excel", buf, "oee_full_report.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

with col_e2:
    if st.button("📄 Generate PDF Summary"):
        buf = export_pdf(metrics_df, new_industry, benchmark)
        st.download_button("⬇ Download PDF", buf, "oee_summary.pdf", mime="application/pdf")
