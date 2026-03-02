from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

SHIFT_ORDER = ["Morning", "Afternoon", "Night", "Shift 1", "Shift 2", "Shift 3"]
DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

SIX_LOSS_COLORS = {
    "Unplanned Stops": "#e74c3c",
    "Planned Stops": "#e67e22",
    "Small Stops": "#f39c12",
    "Reduced Speed": "#f1c40f",
    "Production Rejects": "#9b59b6",
    "Startup Rejects": "#8e44ad",
}

STOP_CATEGORY_TO_LOSS = {
    "breakdown": "Unplanned Stops",
    "unplanned downtime": "Unplanned Stops",
    "material shortage": "Unplanned Stops",
    "changeover": "Planned Stops",
    "scheduled maintenance": "Planned Stops",
    "quality check": "Planned Stops",
    "planned maintenance": "Planned Stops",
    "small stop": "Small Stops",
    "small stops": "Small Stops",
    "reduced speed": "Reduced Speed",
    "production rejects": "Production Rejects",
    "startup rejects": "Startup Rejects",
}


def _oee_color(pct: float, world_class: float, good: float, poor: float) -> str:
    if pct >= world_class:
        return "#2ecc71"
    if pct >= good:
        return "#f39c12"
    if pct >= poor:
        return "#e67e22"
    return "#e74c3c"


# ── KPI Cards ──────────────────────────────────────────────────────────────────

def kpi_gauge(value: float, title: str, world_class: float, good: float, poor: float):
    pct = value * 100
    color = _oee_color(pct, world_class, good, poor)
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=pct,
            title={"text": title, "font": {"size": 13}},
            number={"suffix": "%", "font": {"size": 24}},
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": color},
                "steps": [
                    {"range": [0, poor], "color": "#fde8e8"},
                    {"range": [poor, good], "color": "#fef3e0"},
                    {"range": [good, world_class], "color": "#e8f8ee"},
                    {"range": [world_class, 100], "color": "#c8f0d8"},
                ],
                "threshold": {
                    "line": {"color": "black", "width": 2},
                    "thickness": 0.75,
                    "value": world_class,
                },
            },
        )
    )
    fig.update_layout(height=200, margin=dict(l=10, r=10, t=40, b=10))
    return fig


def bullet_benchmark(value: float, title: str, industry_avg: float, good: float, world_class: float):
    pct = value * 100
    fig = go.Figure(
        go.Indicator(
            mode="number+gauge",
            value=pct,
            title={"text": title},
            number={"suffix": "%", "font": {"size": 16}},
            gauge={
                "shape": "bullet",
                "axis": {"range": [0, 100]},
                "threshold": {
                    "line": {"color": "black", "width": 2},
                    "thickness": 0.75,
                    "value": world_class,
                },
                "steps": [
                    {"range": [0, industry_avg], "color": "#fde8e8"},
                    {"range": [industry_avg, good], "color": "#fef3e0"},
                    {"range": [good, world_class], "color": "#e8f8ee"},
                    {"range": [world_class, 100], "color": "#c8f0d8"},
                ],
                "bar": {"color": "#2c3e50", "thickness": 0.5},
            },
        )
    )
    fig.update_layout(height=100, margin=dict(l=10, r=10, t=25, b=5))
    return fig


# ── Page 2 charts ─────────────────────────────────────────────────────────────

def bar_oee_per_line(metrics_df: pd.DataFrame, benchmark: dict):
    from core.metrics import aggregate_metrics
    agg = aggregate_metrics(metrics_df, ["line"]).sort_values("oee", ascending=False)
    colors = [
        _oee_color(v * 100, benchmark["oee_world_class"], benchmark["oee_good"], benchmark["oee_poor"])
        for v in agg["oee"]
    ]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=agg["line"], y=agg["oee"] * 100, marker_color=colors,
            text=[f"{v*100:.1f}%" for v in agg["oee"]], textposition="outside",
        )
    )
    fig.add_hline(y=benchmark["oee_world_class"], line_dash="dash", line_color="green",
                  annotation_text=f"World Class ({benchmark['oee_world_class']}%)")
    fig.add_hline(y=benchmark["oee_good"], line_dash="dot", line_color="orange",
                  annotation_text=f"Good ({benchmark['oee_good']}%)")
    fig.update_layout(title="OEE by Production Line", yaxis_title="OEE %",
                      yaxis_range=[0, 110], template="plotly_white", showlegend=False)
    return fig


def bar_oee_per_shift(metrics_df: pd.DataFrame, benchmark: dict):
    from core.metrics import aggregate_metrics
    agg = aggregate_metrics(metrics_df, ["shift"])
    agg["_order"] = agg["shift"].apply(lambda s: SHIFT_ORDER.index(s) if s in SHIFT_ORDER else 99)
    agg = agg.sort_values("_order")
    colors = [
        _oee_color(v * 100, benchmark["oee_world_class"], benchmark["oee_good"], benchmark["oee_poor"])
        for v in agg["oee"]
    ]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(x=agg["shift"], y=agg["oee"] * 100, marker_color=colors,
               text=[f"{v*100:.1f}%" for v in agg["oee"]], textposition="outside")
    )
    fig.add_hline(y=benchmark["oee_world_class"], line_dash="dash", line_color="green",
                  annotation_text=f"World Class ({benchmark['oee_world_class']}%)")
    fig.update_layout(title="OEE by Shift", yaxis_title="OEE %",
                      yaxis_range=[0, 110], template="plotly_white", showlegend=False)
    return fig


def line_oee_trend(metrics_df: pd.DataFrame):
    df = metrics_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    daily = df.groupby(["date", "line"])["oee"].mean().reset_index()
    fig = px.line(daily, x="date", y="oee", color="line",
                  title="OEE Trend Over Time by Line",
                  labels={"oee": "OEE", "date": "Date", "line": "Line"},
                  template="plotly_white")
    fig.update_yaxes(tickformat=".0%", range=[0, 1.1])
    return fig


def grouped_bar_oee_teep_ooe(metrics_df: pd.DataFrame):
    from core.metrics import aggregate_metrics
    agg = aggregate_metrics(metrics_df, ["line"])
    fig = go.Figure()
    for metric, color, label in [
        ("oee", "#3498db", "OEE"),
        ("teep", "#9b59b6", "TEEP"),
        ("ooe", "#1abc9c", "OOE"),
    ]:
        fig.add_trace(
            go.Bar(name=label, x=agg["line"], y=agg[metric] * 100,
                   marker_color=color,
                   text=[f"{v*100:.1f}%" for v in agg[metric]], textposition="outside")
        )
    fig.update_layout(barmode="group", title="OEE vs TEEP vs OOE by Line",
                      yaxis_title="%", yaxis_range=[0, 115], template="plotly_white")
    return fig


def waterfall_time_losses(metrics_df: pd.DataFrame):
    total_cal = metrics_df["total_calendar_minutes"].sum()
    ppt = metrics_df["planned_production_time_min"].sum()
    run_time = metrics_df["run_time_min"].sum()
    perf_loss = metrics_df["performance_loss_min"].sum()
    qual_loss = metrics_df["quality_loss_min"].sum()
    fully_prod = metrics_df["fully_productive_time_min"].sum()

    schedule_loss = total_cal - ppt
    avail_loss = ppt - run_time

    def h(m):
        return f"{m/60:.0f}h"

    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=["absolute", "relative", "relative", "relative", "relative", "total"],
            x=["Total Calendar", "Schedule Loss", "Availability Loss",
               "Performance Loss", "Quality Loss", "Fully Productive"],
            textposition="outside",
            text=[h(total_cal), f"−{h(schedule_loss)}", f"−{h(avail_loss)}",
                  f"−{h(perf_loss)}", f"−{h(qual_loss)}", h(fully_prod)],
            y=[total_cal, -schedule_loss, -avail_loss, -perf_loss, -qual_loss, fully_prod],
            connector={"line": {"color": "rgba(63,63,63,0.4)"}},
            increasing={"marker": {"color": "#2ecc71"}},
            decreasing={"marker": {"color": "#e74c3c"}},
            totals={"marker": {"color": "#3498db"}},
        )
    )
    fig.update_layout(
        title="Time-Loss Waterfall: Calendar → Fully Productive",
        yaxis_title="Minutes", template="plotly_white",
    )
    return fig


def stacked_bar_six_losses(metrics_df: pd.DataFrame, stops_df: pd.DataFrame | None):
    from core.metrics import aggregate_metrics

    # Build per-line loss breakdown
    if stops_df is not None and len(stops_df) > 0:
        sc = stops_df.copy()
        sc["duration_min"] = (
            pd.to_datetime(sc["stop_end"]) - pd.to_datetime(sc["stop_start"])
        ).dt.total_seconds() / 60
        sc["duration_min"] = sc["duration_min"].clip(lower=0)

        if "stop_category" in sc.columns:
            sc["loss_cat"] = sc["stop_category"].str.lower().map(STOP_CATEGORY_TO_LOSS)
        sc["loss_cat"] = sc.get("loss_cat", pd.Series(dtype=str))
        sc["loss_cat"] = sc["loss_cat"].fillna(
            sc["stop_type"].str.lower().map(
                {"planned": "Planned Stops", "unplanned": "Unplanned Stops"}
            )
        )

        pivot = (
            sc.groupby(["line", "loss_cat"])["duration_min"]
            .sum()
            .unstack(fill_value=0)
            .reset_index()
        )
        # Add performance & quality losses from metrics
        mline = aggregate_metrics(metrics_df, ["line"])
        pivot = pivot.merge(mline[["line", "performance_loss_min", "quality_loss_min"]], on="line", how="left")
        if "Reduced Speed" not in pivot.columns:
            pivot["Reduced Speed"] = pivot["performance_loss_min"].fillna(0)
        if "Production Rejects" not in pivot.columns:
            pivot["Production Rejects"] = (pivot["quality_loss_min"] * 0.7).fillna(0)
        if "Startup Rejects" not in pivot.columns:
            pivot["Startup Rejects"] = (pivot["quality_loss_min"] * 0.3).fillna(0)
    else:
        mline = aggregate_metrics(metrics_df, ["line"])
        pivot = mline[["line", "planned_stop_time_min", "unplanned_stop_time_min",
                        "performance_loss_min", "quality_loss_min"]].copy()
        pivot = pivot.rename(columns={
            "planned_stop_time_min": "Planned Stops",
            "unplanned_stop_time_min": "Unplanned Stops",
            "performance_loss_min": "Reduced Speed",
        })
        pivot["Production Rejects"] = pivot["quality_loss_min"] * 0.7
        pivot["Startup Rejects"] = pivot["quality_loss_min"] * 0.3

    fig = go.Figure()
    for cat, color in SIX_LOSS_COLORS.items():
        if cat in pivot.columns:
            fig.add_trace(
                go.Bar(name=cat, x=pivot["line"], y=pivot[cat], marker_color=color)
            )
    fig.update_layout(barmode="stack", title="Six Big Losses by Line (minutes)",
                      yaxis_title="Time Lost (min)", template="plotly_white")
    return fig


def pareto_stop_reasons(stops_df: pd.DataFrame | None):
    if stops_df is None or len(stops_df) == 0:
        return go.Figure().add_annotation(text="No stops data available", showarrow=False)

    sc = stops_df.copy()
    sc["duration_min"] = (
        pd.to_datetime(sc["stop_end"]) - pd.to_datetime(sc["stop_start"])
    ).dt.total_seconds() / 60
    sc["duration_min"] = sc["duration_min"].clip(lower=0)

    reason_col = "stop_reason" if "stop_reason" in sc.columns else "stop_category"
    totals = sc.groupby(reason_col)["duration_min"].sum().sort_values(ascending=False)
    cum_pct = totals.cumsum() / totals.sum() * 100

    fig = go.Figure()
    fig.add_trace(
        go.Bar(x=totals.index, y=totals.values, name="Time Lost (min)",
               marker_color="#3498db", yaxis="y")
    )
    fig.add_trace(
        go.Scatter(x=totals.index, y=cum_pct.values, name="Cumulative %",
                   line=dict(color="#e74c3c", width=2), yaxis="y2", mode="lines+markers")
    )
    fig.add_hline(y=80, line_dash="dash", line_color="red", yref="y2",
                  annotation_text="80%", annotation_position="right")
    fig.update_layout(
        title="Pareto: Top Stop Reasons by Time Lost",
        xaxis_title="Stop Reason", yaxis_title="Time Lost (min)",
        yaxis2=dict(title="Cumulative %", overlaying="y", side="right", range=[0, 110]),
        template="plotly_white", legend=dict(x=0.65, y=0.95),
    )
    return fig


def heatmap_oee_shift_day(metrics_df: pd.DataFrame):
    df = metrics_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df["day_of_week"] = df["date"].dt.day_name()

    pivot = df.groupby(["shift", "day_of_week"])["oee"].mean().unstack(fill_value=np.nan)
    avail_days = [d for d in DAY_ORDER if d in pivot.columns]
    avail_shifts = [s for s in SHIFT_ORDER if s in pivot.index]
    pivot = pivot.reindex(index=avail_shifts, columns=avail_days)

    z = pivot.values * 100
    text = [[f"{v:.1f}%" if not np.isnan(v) else "" for v in row] for row in z]

    fig = go.Figure(
        go.Heatmap(z=z, x=pivot.columns.tolist(), y=pivot.index.tolist(),
                   colorscale="RdYlGn", zmin=0, zmax=100,
                   colorbar=dict(title="OEE %"),
                   text=text, texttemplate="%{text}", textfont={"size": 11})
    )
    fig.update_layout(title="OEE Heatmap: Shift × Day of Week",
                      xaxis_title="Day of Week", yaxis_title="Shift",
                      template="plotly_white")
    return fig


# ── Page 3 charts ─────────────────────────────────────────────────────────────

def scatter_freq_duration(stops_df: pd.DataFrame | None):
    if stops_df is None or len(stops_df) == 0:
        return go.Figure().add_annotation(text="No stops data available", showarrow=False)

    sc = stops_df.copy()
    sc["duration_min"] = (
        pd.to_datetime(sc["stop_end"]) - pd.to_datetime(sc["stop_start"])
    ).dt.total_seconds() / 60

    reason_col = "stop_reason" if "stop_reason" in sc.columns else "stop_category"
    grouped = sc.groupby(reason_col).agg(
        frequency=("duration_min", "count"),
        avg_duration=("duration_min", "mean"),
        total_loss=("duration_min", "sum"),
    ).reset_index()

    fig = px.scatter(
        grouped, x="frequency", y="avg_duration", size="total_loss",
        text=reason_col, color="total_loss", color_continuous_scale="Reds",
        title="Stop Frequency vs Average Duration (bubble = total time lost)",
        labels={"frequency": "Frequency (events)", "avg_duration": "Avg Duration (min)"},
        template="plotly_white",
    )
    fig.update_traces(textposition="top center")
    return fig


# ── Page 4 charts ─────────────────────────────────────────────────────────────

def grouped_bar_shift_metrics(metrics_df: pd.DataFrame):
    from core.metrics import aggregate_metrics
    agg = aggregate_metrics(metrics_df, ["shift"])
    agg["_order"] = agg["shift"].apply(lambda s: SHIFT_ORDER.index(s) if s in SHIFT_ORDER else 99)
    agg = agg.sort_values("_order")

    fig = go.Figure()
    for col, color, label in [
        ("oee", "#3498db", "OEE"), ("availability", "#2ecc71", "Availability"),
        ("performance", "#f39c12", "Performance"), ("quality", "#9b59b6", "Quality"),
    ]:
        fig.add_trace(
            go.Bar(name=label, x=agg["shift"], y=agg[col] * 100,
                   marker_color=color,
                   text=[f"{v*100:.1f}%" for v in agg[col]], textposition="outside")
        )
    fig.update_layout(barmode="group", title="OEE Components by Shift",
                      yaxis_title="%", yaxis_range=[0, 115], template="plotly_white")
    return fig


def grouped_bar_line_metrics(metrics_df: pd.DataFrame):
    from core.metrics import aggregate_metrics
    agg = aggregate_metrics(metrics_df, ["line"])

    fig = go.Figure()
    for col, color, label in [
        ("oee", "#3498db", "OEE"), ("availability", "#2ecc71", "Availability"),
        ("performance", "#f39c12", "Performance"), ("quality", "#9b59b6", "Quality"),
    ]:
        fig.add_trace(
            go.Bar(name=label, x=agg["line"], y=agg[col] * 100,
                   marker_color=color,
                   text=[f"{v*100:.1f}%" for v in agg[col]], textposition="outside")
        )
    fig.update_layout(barmode="group", title="OEE Components by Line",
                      yaxis_title="%", yaxis_range=[0, 115], template="plotly_white")
    return fig
