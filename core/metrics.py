from __future__ import annotations

from datetime import datetime, timedelta, time as dt_time

import numpy as np
import pandas as pd


DEFAULT_SHIFT_SCHEDULE = [
    {"name": "Morning",   "start_hour": 6,  "end_hour": 14},
    {"name": "Afternoon", "start_hour": 14, "end_hour": 22},
    {"name": "Night",     "start_hour": 22, "end_hour": 6},
]


# ── Shift schedule helpers ───────────────────────────────────────────────────

def _shift_window(date, shift: dict) -> tuple:
    """Return (start_dt, end_dt) for a shift on a given calendar date."""
    from datetime import date as date_type
    if isinstance(date, pd.Timestamp):
        date = date.date()
    s_dt = pd.Timestamp(datetime.combine(date, dt_time(shift["start_hour"], 0)))
    if shift["end_hour"] <= shift["start_hour"]:   # crosses midnight
        e_dt = pd.Timestamp(datetime.combine(date + timedelta(days=1), dt_time(shift["end_hour"], 0)))
    else:
        e_dt = pd.Timestamp(datetime.combine(date, dt_time(shift["end_hour"], 0)))
    return s_dt, e_dt


def assign_shift_to_timestamp(ts, shift_schedule: list) -> tuple:
    """
    Return (shift_name, date_label) for a timestamp given the shift schedule.
    Checks current day and previous day so that night shifts crossing midnight
    are correctly attributed to the day they started on.
    Falls back to the first shift of the current day if no match.
    """
    ts = pd.Timestamp(ts)
    date = ts.date()
    for check_date in [date - timedelta(days=1), date]:
        for shift in shift_schedule:
            s_dt, e_dt = _shift_window(check_date, shift)
            if s_dt <= ts < e_dt:
                return shift["name"], check_date
    return shift_schedule[0]["name"], date


# ── Order → shift explosion ──────────────────────────────────────────────────

def explode_orders_to_shifts(
    orders_df: pd.DataFrame,
    shift_schedule: list,
) -> pd.DataFrame:
    """
    Convert order-level production data into shift-level rows.

    Each order (defined by order_start / order_end) may span multiple shifts.
    Units (total_units_produced, good_units) are distributed proportionally
    by the time the order overlaps each shift window.
    The weighted-average ideal_cycle_time_sec is preserved so that
    performance calculations remain correct even when orders with different
    cycle times are mixed in the same shift.

    Required columns in orders_df:
        line, order_start, order_end,
        total_units_produced, good_units, ideal_cycle_time_sec
    Optional:
        order_id

    Returns a DataFrame at (line, shift, date) granularity with:
        line, shift, date, planned_production_time_min,
        total_units_produced, good_units, ideal_cycle_time_sec,
        total_calendar_minutes
    """
    _EMPTY_COLS = [
        "line", "shift", "date", "planned_production_time_min",
        "total_units_produced", "good_units", "ideal_cycle_time_sec",
        "total_calendar_minutes",
    ]

    orders = orders_df.copy()
    orders["order_start"] = pd.to_datetime(orders["order_start"])
    orders["order_end"] = pd.to_datetime(orders["order_end"])

    if orders.empty:
        return pd.DataFrame(columns=_EMPTY_COLS)

    global_start = orders["order_start"].min().date()
    global_end = orders["order_end"].max().date()

    # Build the full list of shift windows for the date range.
    # Add one extra day so night shifts that end the next morning are captured.
    windows = []
    cur = global_start
    while cur <= global_end + timedelta(days=1):
        for shift in shift_schedule:
            s_dt, e_dt = _shift_window(cur, shift)
            windows.append({
                "shift": shift["name"],
                "date":  cur,
                "w_start": s_dt,
                "w_end":   e_dt,
            })
        cur += timedelta(days=1)
    windows_df = pd.DataFrame(windows)

    result_rows = []

    for _, order in orders.iterrows():
        o_start = order["order_start"]
        o_end   = order["order_end"]
        o_dur   = (o_end - o_start).total_seconds() / 60
        if o_dur <= 0:
            continue

        total_u = float(order["total_units_produced"])
        good_u  = float(order["good_units"])
        ict     = float(order["ideal_cycle_time_sec"])
        line    = order["line"]

        # Only consider windows that overlap with this order
        mask     = (windows_df["w_start"] < o_end) & (windows_df["w_end"] > o_start)
        relevant = windows_df[mask]

        overlaps = []
        for _, w in relevant.iterrows():
            ov_start = max(o_start, w["w_start"])
            ov_end   = min(o_end,   w["w_end"])
            ov_min   = (ov_end - ov_start).total_seconds() / 60
            if ov_min > 0:
                overlaps.append({
                    "shift": w["shift"],
                    "date":  w["date"],
                    "overlap_min": ov_min,
                })

        if not overlaps:
            continue

        total_overlap = sum(x["overlap_min"] for x in overlaps)

        for ov in overlaps:
            frac = ov["overlap_min"] / total_overlap
            result_rows.append({
                "line":                       line,
                "shift":                      ov["shift"],
                "date":                       ov["date"],
                "planned_production_time_min": ov["overlap_min"],
                "total_units_produced":       total_u * frac,
                "good_units":                 good_u  * frac,
                # Keep productive_seconds pre-split so we can derive
                # the correct weighted-average ICT after aggregation.
                "_productive_sec":            total_u * frac * ict,
            })

    if not result_rows:
        return pd.DataFrame(columns=_EMPTY_COLS)

    df = pd.DataFrame(result_rows)

    # Aggregate: sum up multiple orders that fall in the same (line, shift, date)
    agg = (
        df.groupby(["line", "shift", "date"])
        .agg(
            planned_production_time_min=("planned_production_time_min", "sum"),
            total_units_produced=("total_units_produced", "sum"),
            good_units=("good_units", "sum"),
            _productive_sec=("_productive_sec", "sum"),
        )
        .reset_index()
    )

    # Weighted-average ICT: ensures that total_units * ict == productive_seconds
    agg["ideal_cycle_time_sec"] = np.where(
        agg["total_units_produced"] > 0,
        agg["_productive_sec"] / agg["total_units_produced"],
        0.0,
    )
    agg.drop(columns=["_productive_sec"], inplace=True)

    # Round fractional units resulting from proportional split, then drop rows
    # where the fragment was too small to round to even 1 unit — these would
    # cause NaN quality and performance and are not meaningful to analyse.
    agg["total_units_produced"] = agg["total_units_produced"].round().astype(int)
    agg["good_units"]           = agg["good_units"].round().astype(int)
    agg = agg[agg["total_units_produced"] > 0].copy()

    agg["total_calendar_minutes"] = 1440.0
    agg["date"] = pd.to_datetime(agg["date"])

    return agg


# ── Stop aggregation ─────────────────────────────────────────────────────────

def _stop_aggregates(
    stops_df: pd.DataFrame,
    shift_schedule: list | None = None,
) -> pd.DataFrame:
    """
    Sum stop durations by (line, date, shift) split by planned/unplanned.

    If the stops DataFrame has no 'shift' column (or no 'date' column),
    both are derived from 'stop_start' using shift_schedule.
    """
    stops = stops_df.copy()
    stops["duration_min"] = (
        pd.to_datetime(stops["stop_end"]) - pd.to_datetime(stops["stop_start"])
    ).dt.total_seconds() / 60
    stops["duration_min"] = stops["duration_min"].clip(lower=0)

    # Derive shift / date from timestamps when not explicitly provided
    needs_shift = "shift" not in stops.columns
    needs_date  = "date"  not in stops.columns
    if (needs_shift or needs_date) and shift_schedule and "stop_start" in stops.columns:
        assigned = stops["stop_start"].apply(
            lambda ts: pd.Series(
                assign_shift_to_timestamp(ts, shift_schedule),
                index=["shift", "date"],
            )
        )
        if needs_shift:
            stops["shift"] = assigned["shift"]
        if needs_date:
            stops["date"] = assigned["date"]

    if "date" not in stops.columns:
        # No way to group; return empty aggregation
        return pd.DataFrame(columns=[
            "line", "date", "shift",
            "total_stop_time_min", "planned_stop_time_min", "unplanned_stop_time_min",
        ])

    stops["date"] = pd.to_datetime(stops["date"]).dt.date

    total = (
        stops.groupby(["line", "date", "shift"])["duration_min"]
        .sum()
        .reset_index()
        .rename(columns={"duration_min": "total_stop_time_min"})
    )

    if "stop_type" in stops.columns:
        planned = (
            stops[stops["stop_type"].str.lower() == "planned"]
            .groupby(["line", "date", "shift"])["duration_min"]
            .sum()
            .reset_index()
            .rename(columns={"duration_min": "planned_stop_time_min"})
        )
        unplanned = (
            stops[stops["stop_type"].str.lower() == "unplanned"]
            .groupby(["line", "date", "shift"])["duration_min"]
            .sum()
            .reset_index()
            .rename(columns={"duration_min": "unplanned_stop_time_min"})
        )
        result = total.merge(planned,   on=["line", "date", "shift"], how="left")
        result = result.merge(unplanned, on=["line", "date", "shift"], how="left")
    else:
        result = total.copy()
        result["planned_stop_time_min"]   = 0.0
        result["unplanned_stop_time_min"] = 0.0

    result[["planned_stop_time_min", "unplanned_stop_time_min"]] = result[
        ["planned_stop_time_min", "unplanned_stop_time_min"]
    ].fillna(0)
    return result


# ── Row-level metrics ────────────────────────────────────────────────────────

def calculate_metrics(
    prod_df: pd.DataFrame,
    stops_df: pd.DataFrame | None = None,
    shift_schedule: list | None = None,
) -> pd.DataFrame:
    """
    Calculate OEE / TEEP / OOE for every (line, shift, date) row.

    prod_df is expected to already be at shift level — either supplied
    directly or produced by explode_orders_to_shifts().

    Required prod_df columns:
        line, shift, date, planned_production_time_min,
        total_units_produced, good_units, ideal_cycle_time_sec
    Optional:
        total_calendar_minutes
    """
    df = prod_df.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date

    # ── Stop times ───────────────────────────────────────────────────────────
    if stops_df is not None and len(stops_df) > 0:
        sc = stops_df.copy()
        agg = _stop_aggregates(sc, shift_schedule=shift_schedule)
        agg["date"] = pd.to_datetime(agg["date"]).dt.date
        df = df.merge(agg, on=["line", "date", "shift"], how="left")
    else:
        df["total_stop_time_min"]     = 0.0
        df["planned_stop_time_min"]   = 0.0
        df["unplanned_stop_time_min"] = 0.0

    for col in ["total_stop_time_min", "planned_stop_time_min", "unplanned_stop_time_min"]:
        df[col] = df[col].fillna(0)

    # ── Run time ─────────────────────────────────────────────────────────────
    df["run_time_min"] = (
        df["planned_production_time_min"] - df["total_stop_time_min"]
    ).clip(lower=0)

    # ── Data quality flags ────────────────────────────────────────────────────
    df["flag_stops_exceed_ppt"]      = df["total_stop_time_min"] > df["planned_production_time_min"]
    df["flag_good_units_exceed_total"] = df["good_units"] > df["total_units_produced"]

    # ── Availability ─────────────────────────────────────────────────────────
    df["availability"] = np.where(
        df["planned_production_time_min"] > 0,
        df["run_time_min"] / df["planned_production_time_min"],
        np.nan,
    ).clip(0, 1)

    # ── Performance ──────────────────────────────────────────────────────────
    df["productive_seconds"] = df["total_units_produced"] * df["ideal_cycle_time_sec"]
    df["performance_raw"] = np.where(
        df["run_time_min"] > 0,
        df["productive_seconds"] / (df["run_time_min"] * 60),
        np.nan,
    )
    df["flag_performance_over_100"] = df["performance_raw"] > 1.0
    df["performance"] = df["performance_raw"].clip(0, 1)

    # ── Quality ───────────────────────────────────────────────────────────────
    df["quality"] = np.where(
        df["total_units_produced"] > 0,
        df["good_units"] / df["total_units_produced"],
        np.nan,
    ).clip(0, 1)

    # ── OEE ──────────────────────────────────────────────────────────────────
    df["oee"] = df["availability"] * df["performance"] * df["quality"]

    # ── Utilization & TEEP ────────────────────────────────────────────────────
    if "total_calendar_minutes" not in df.columns:
        df["total_calendar_minutes"] = 1440.0
    df["total_calendar_minutes"] = df["total_calendar_minutes"].fillna(1440.0)

    df["utilization"] = np.where(
        df["total_calendar_minutes"] > 0,
        df["planned_production_time_min"] / df["total_calendar_minutes"],
        np.nan,
    ).clip(0, 1)
    df["teep"] = df["oee"] * df["utilization"]

    # ── OOE ───────────────────────────────────────────────────────────────────
    # OOE uses planned_production_time_min as operating time
    # (order-based input: PPT already = actual order duration per shift slot)
    df["operating_time_min"] = df["planned_production_time_min"].clip(lower=1)

    df["ooe_availability"] = np.where(
        df["operating_time_min"] > 0,
        df["run_time_min"] / df["operating_time_min"],
        np.nan,
    ).clip(0, 1)
    df["ooe"] = df["ooe_availability"] * df["performance"] * df["quality"]

    # ── Time-loss breakdown (minutes) ─────────────────────────────────────────
    df["schedule_loss_min"]      = (df["total_calendar_minutes"] - df["planned_production_time_min"]).clip(lower=0)
    df["availability_loss_min"]  = df["total_stop_time_min"]
    df["performance_loss_min"]   = (df["run_time_min"] * (1 - df["performance"])).clip(lower=0)
    df["quality_loss_min"]       = (df["run_time_min"] * df["performance"] * (1 - df["quality"])).clip(lower=0)
    df["fully_productive_time_min"] = (df["run_time_min"] * df["performance"] * df["quality"]).clip(lower=0)

    return df


# ── Aggregation ──────────────────────────────────────────────────────────────

def aggregate_metrics(df: pd.DataFrame, group_by: list[str]) -> pd.DataFrame:
    """
    Correctly aggregate OEE metrics (not simple average).
    Recalculates rates from summed component values.
    """
    agg = (
        df.groupby(group_by)
        .agg(
            planned_production_time_min=("planned_production_time_min", "sum"),
            total_stop_time_min=("total_stop_time_min", "sum"),
            planned_stop_time_min=("planned_stop_time_min", "sum"),
            unplanned_stop_time_min=("unplanned_stop_time_min", "sum"),
            run_time_min=("run_time_min", "sum"),
            productive_seconds=("productive_seconds", "sum"),
            total_units_produced=("total_units_produced", "sum"),
            good_units=("good_units", "sum"),
            total_calendar_minutes=("total_calendar_minutes", "sum"),
            operating_time_min=("operating_time_min", "sum"),
            schedule_loss_min=("schedule_loss_min", "sum"),
            performance_loss_min=("performance_loss_min", "sum"),
            quality_loss_min=("quality_loss_min", "sum"),
            fully_productive_time_min=("fully_productive_time_min", "sum"),
        )
        .reset_index()
    )

    agg["availability"] = (agg["run_time_min"] / agg["planned_production_time_min"]).clip(0, 1)

    agg["performance"] = np.where(
        agg["run_time_min"] > 0,
        agg["productive_seconds"] / (agg["run_time_min"] * 60),
        np.nan,
    ).clip(0, 1)

    agg["quality"]      = (agg["good_units"] / agg["total_units_produced"]).clip(0, 1)
    agg["oee"]          = agg["availability"] * agg["performance"] * agg["quality"]

    agg["utilization"]  = (agg["planned_production_time_min"] / agg["total_calendar_minutes"]).clip(0, 1)
    agg["teep"]         = agg["oee"] * agg["utilization"]

    agg["ooe_availability"] = (agg["run_time_min"] / agg["operating_time_min"]).clip(0, 1)
    agg["ooe"]          = agg["ooe_availability"] * agg["performance"] * agg["quality"]

    return agg


# ── Data validation ───────────────────────────────────────────────────────────

def validate_data(metrics_df: pd.DataFrame, stops_df: pd.DataFrame | None = None):
    """Return (warnings, errors) lists."""
    warnings, errors = [], []

    nulls = metrics_df[["availability", "performance", "quality", "oee"]].isna().sum()
    for col, n in nulls.items():
        if n > 0:
            warnings.append(f"{n} rows could not compute '{col}' (check for zero planned time or zero units)")

    bad_good = (metrics_df["good_units"] > metrics_df["total_units_produced"]).sum()
    if bad_good:
        errors.append(f"{bad_good} row(s) have good_units > total_units_produced")

    high_perf = (metrics_df.get("performance_raw", metrics_df["performance"]) > 1.0).sum()
    if high_perf:
        warnings.append(
            f"{high_perf} row(s) have Performance > 100% — ideal_cycle_time_sec may be too high"
        )

    exceed = metrics_df["flag_stops_exceed_ppt"].sum()
    if exceed:
        warnings.append(f"{exceed} row(s) have total stop time > planned production time")

    if stops_df is not None and len(stops_df) > 0:
        if "stop_start" in stops_df.columns and "stop_end" in stops_df.columns:
            neg = (
                pd.to_datetime(stops_df["stop_end"]) <= pd.to_datetime(stops_df["stop_start"])
            ).sum()
            if neg:
                errors.append(f"{neg} stop event(s) have stop_end ≤ stop_start")

    return warnings, errors
