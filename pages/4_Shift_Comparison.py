import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd
import numpy as np

from core.metrics import aggregate_metrics
from utils.charts import grouped_bar_shift_metrics, grouped_bar_line_metrics

st.set_page_config(page_title="Shift Comparison", page_icon="📋", layout="wide")
st.title("📋 Shift & Line Comparison")

if not st.session_state.get("data_loaded"):
    st.warning("⚠️ No data loaded. Go to **Upload** first.")
    st.stop()

metrics_df: pd.DataFrame = st.session_state.metrics_df
metrics_df["date"] = pd.to_datetime(metrics_df["date"])

# ── Shift comparison ──────────────────────────────────────────────────────────
st.subheader("OEE Components by Shift")
st.plotly_chart(grouped_bar_shift_metrics(metrics_df), use_container_width=True)

shift_agg = aggregate_metrics(metrics_df, ["shift"])
shift_agg_pct = shift_agg.copy()
for col in ["oee", "availability", "performance", "quality", "teep"]:
    if col in shift_agg_pct.columns:
        shift_agg_pct[col] = (shift_agg_pct[col] * 100).round(1)

st.dataframe(
    shift_agg_pct[["shift", "oee", "availability", "performance", "quality", "teep",
                    "total_units_produced", "good_units"]].rename(columns={
        "oee": "OEE %", "availability": "Availability %",
        "performance": "Performance %", "quality": "Quality %", "teep": "TEEP %",
        "total_units_produced": "Total Units", "good_units": "Good Units",
    }),
    use_container_width=True,
)

# Best / worst shift
if len(shift_agg) >= 2:
    best_shift = shift_agg.loc[shift_agg["oee"].idxmax(), "shift"]
    worst_shift = shift_agg.loc[shift_agg["oee"].idxmin(), "shift"]
    best_oee = shift_agg["oee"].max() * 100
    worst_oee = shift_agg["oee"].min() * 100
    delta = best_oee - worst_oee

    col1, col2, col3 = st.columns(3)
    col1.metric("Best Shift", best_shift, f"{best_oee:.1f}% OEE")
    col2.metric("Worst Shift", worst_shift, f"{worst_oee:.1f}% OEE")
    col3.metric("Shift OEE Gap", f"{delta:.1f} pp")

# ── Line comparison ───────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("OEE Components by Line")
st.plotly_chart(grouped_bar_line_metrics(metrics_df), use_container_width=True)

line_agg = aggregate_metrics(metrics_df, ["line"])
line_agg_pct = line_agg.copy()
for col in ["oee", "availability", "performance", "quality", "teep", "ooe"]:
    if col in line_agg_pct.columns:
        line_agg_pct[col] = (line_agg_pct[col] * 100).round(1)

st.dataframe(
    line_agg_pct[["line", "oee", "availability", "performance", "quality", "teep", "ooe",
                   "total_units_produced", "good_units"]].rename(columns={
        "oee": "OEE %", "availability": "Availability %",
        "performance": "Performance %", "quality": "Quality %",
        "teep": "TEEP %", "ooe": "OOE %",
        "total_units_produced": "Total Units", "good_units": "Good Units",
    }),
    use_container_width=True,
)

# Best / worst line insight
if len(line_agg) >= 2:
    best_line = line_agg.loc[line_agg["oee"].idxmax(), "line"]
    worst_line = line_agg.loc[line_agg["oee"].idxmin(), "line"]
    best_oee_l = line_agg["oee"].max()
    worst_oee_l = line_agg["oee"].min()

    col1, col2, col3 = st.columns(3)
    col1.metric("Best Line", best_line, f"{best_oee_l*100:.1f}% OEE")
    col2.metric("Worst Line", worst_line, f"{worst_oee_l*100:.1f}% OEE")

    # If all lines ran at best-line OEE, how much more output?
    current_units = metrics_df["total_units_produced"].sum()
    best_line_oee = best_oee_l
    avg_oee = line_agg["oee"].mean()
    if avg_oee > 0:
        uplift_pct = (best_line_oee / avg_oee - 1) * 100
        col3.metric("Output uplift if all lines = best line", f"+{uplift_pct:.1f}%")

    st.info(
        f"💡 If all lines performed like **{best_line}** ({best_oee_l*100:.1f}% OEE), "
        f"estimated total output would increase by **{uplift_pct:.1f}%**."
    )

# ── Shift × Line heatmap ──────────────────────────────────────────────────────
st.markdown("---")
st.subheader("OEE by Shift × Line")

pivot = (
    metrics_df.groupby(["shift", "line"])["oee"]
    .mean()
    .unstack(fill_value=np.nan)
    * 100
)

import plotly.graph_objects as go

z = pivot.values
text = [[f"{v:.1f}%" if not np.isnan(v) else "" for v in row] for row in z]

fig = go.Figure(
    go.Heatmap(
        z=z, x=pivot.columns.tolist(), y=pivot.index.tolist(),
        colorscale="RdYlGn", zmin=0, zmax=100,
        colorbar=dict(title="OEE %"),
        text=text, texttemplate="%{text}", textfont={"size": 12},
    )
)
fig.update_layout(title="OEE % by Shift × Line", xaxis_title="Line",
                  yaxis_title="Shift", template="plotly_white")
st.plotly_chart(fig, use_container_width=True)

# ── Per-shift detail table ────────────────────────────────────────────────────
st.markdown("---")
st.subheader("Detailed Metrics per Line × Shift")

detail = aggregate_metrics(metrics_df, ["line", "shift"])
for col in ["oee", "availability", "performance", "quality", "teep"]:
    if col in detail.columns:
        detail[col] = (detail[col] * 100).round(1)

st.dataframe(detail[["line", "shift", "oee", "availability", "performance", "quality", "teep",
                       "total_units_produced", "good_units", "total_stop_time_min", "run_time_min"]],
             use_container_width=True)
