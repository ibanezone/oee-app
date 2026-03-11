from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd

from core.benchmarks import INDUSTRY_BENCHMARKS
from core.column_mapper import (
    auto_map_columns, apply_mapping,
    PRODUCTION_COLUMNS, STOPS_COLUMNS,
)
from core.metrics import (
    calculate_metrics, validate_data,
    explode_orders_to_shifts, DEFAULT_SHIFT_SCHEDULE,
)

st.set_page_config(page_title="Upload Data", page_icon="📤", layout="wide")
st.title("📤 Data Upload & Configuration")

# ── Session-state defaults ────────────────────────────────────────────────────
for key, val in [
    ("data_loaded", False), ("production_df", None), ("stops_df", None),
    ("metrics_df", None), ("selected_industry", "Automotive"),
    ("benchmark", INDUSTRY_BENCHMARKS["Automotive"]),
    ("shift_schedule", None),
]:
    if key not in st.session_state:
        st.session_state[key] = val


# ── Helper ────────────────────────────────────────────────────────────────────
def load_df(uploaded_file, sheet_name=0) -> pd.DataFrame | None:
    name = uploaded_file.name.lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(uploaded_file, sheet_name=sheet_name)
    elif name.endswith(".csv"):
        return pd.read_csv(uploaded_file)
    st.error(f"Unsupported file type: {uploaded_file.name}")
    return None


def mapping_ui(file_df: pd.DataFrame, target_cols: dict, prefix: str) -> dict:
    """Render a mapping table and return {expected_col: selected_file_col_or_None}."""
    auto = auto_map_columns(list(file_df.columns), target_cols)
    options = [None] + list(file_df.columns)
    mapping = {}
    cols_ui = st.columns(3)
    for i, (expected, detected) in enumerate(auto.items()):
        default_idx = options.index(detected) if detected in options else 0
        selected = cols_ui[i % 3].selectbox(
            f"`{expected}`",
            options=options,
            index=default_idx,
            format_func=lambda x: "— not mapped —" if x is None else x,
            key=f"{prefix}_{expected}",
        )
        mapping[expected] = selected
    return mapping


# ── Step 1: Production file ───────────────────────────────────────────────────
st.header("Step 1 — Production Data")
st.caption(
    "Upload an **order-level** file. Each row is one production order with a start and end "
    "timestamp. Orders that span multiple shifts are automatically split by the app."
)
prod_file = st.file_uploader(
    "Upload production CSV or Excel file",
    type=["csv", "xlsx", "xls"],
    key="prod_uploader",
)

prod_raw: pd.DataFrame | None = None
prod_mapping: dict = {}

if prod_file:
    # Sheet selection for Excel
    sheet_prod = 0
    if prod_file.name.lower().endswith((".xlsx", ".xls")):
        xl = pd.ExcelFile(prod_file)
        sheets = xl.sheet_names
        sheet_prod = st.selectbox("Select production sheet", sheets, key="sheet_prod")
        prod_file.seek(0)

    prod_raw = load_df(prod_file, sheet_name=sheet_prod)

    if prod_raw is not None:
        st.success(f"Loaded {len(prod_raw)} rows × {len(prod_raw.columns)} columns")
        with st.expander("Preview raw data (first 5 rows)"):
            st.dataframe(prod_raw.head())

        st.subheader("Column Mapping — Production")
        st.caption(
            "Map your file's columns to the expected names. "
            "`order_id` is optional. "
            "`order_start` / `order_end` must be datetime columns."
        )
        prod_mapping = mapping_ui(prod_raw, PRODUCTION_COLUMNS, "prod")


# ── Step 2: Stops file ────────────────────────────────────────────────────────
st.header("Step 2 — Stops / Downtime Data  *(optional)*")
stops_source = st.radio(
    "Where is your stops data?",
    ["Second sheet in same Excel file", "Separate CSV/Excel file", "No stops data"],
    horizontal=True,
    key="stops_source",
)

stops_raw: pd.DataFrame | None = None
stops_mapping: dict = {}

if stops_source == "Second sheet in same Excel file" and prod_file:
    prod_file.seek(0)
    if prod_file.name.lower().endswith((".xlsx", ".xls")):
        xl2 = pd.ExcelFile(prod_file)
        available = [s for s in xl2.sheet_names if s != st.session_state.get("sheet_prod", xl2.sheet_names[0])]
        if available:
            sheet_stops = st.selectbox("Select stops sheet", available, key="sheet_stops")
            prod_file.seek(0)
            stops_raw = pd.read_excel(prod_file, sheet_name=sheet_stops)
        else:
            st.warning("No other sheets found in the uploaded file.")
    else:
        st.warning("Stops-in-same-file only works for Excel uploads.")

elif stops_source == "Separate CSV/Excel file":
    stops_file = st.file_uploader(
        "Upload stops CSV or Excel file",
        type=["csv", "xlsx", "xls"],
        key="stops_uploader",
    )
    if stops_file:
        sheet_stops2 = 0
        if stops_file.name.lower().endswith((".xlsx", ".xls")):
            xl3 = pd.ExcelFile(stops_file)
            sheet_stops2 = st.selectbox("Select stops sheet", xl3.sheet_names, key="sheet_stops2")
            stops_file.seek(0)
        stops_raw = load_df(stops_file, sheet_name=sheet_stops2)

if stops_raw is not None:
    st.success(f"Stops loaded: {len(stops_raw)} rows × {len(stops_raw.columns)} columns")
    with st.expander("Preview stops data (first 5 rows)"):
        st.dataframe(stops_raw.head())
    st.subheader("Column Mapping — Stops")
    st.caption(
        "`shift` and `date` are optional — if not mapped, they are derived from `stop_start` "
        "using the shift schedule below."
    )
    stops_mapping = mapping_ui(stops_raw, STOPS_COLUMNS, "stops")


# ── Step 3: Shift Schedule ────────────────────────────────────────────────────
st.header("Step 3 — Shift Schedule")
st.caption(
    "Define your production shifts. Orders that span multiple shifts are split proportionally "
    "by the time they overlap each shift window. "
    "If **End Hour < Start Hour** the shift crosses midnight (e.g., Night 22 → 6)."
)

_default_sched = pd.DataFrame([
    {"Shift Name": s["name"], "Start Hour (0-23)": s["start_hour"], "End Hour (0-23)": s["end_hour"]}
    for s in DEFAULT_SHIFT_SCHEDULE
])

sched_df = st.data_editor(
    _default_sched,
    num_rows="dynamic",
    column_config={
        "Shift Name":        st.column_config.TextColumn("Shift Name", required=True),
        "Start Hour (0-23)": st.column_config.NumberColumn("Start Hour (0-23)", min_value=0, max_value=23, step=1),
        "End Hour (0-23)":   st.column_config.NumberColumn("End Hour (0-23)",   min_value=0, max_value=23, step=1),
    },
    use_container_width=True,
    key="shift_sched_editor",
)

shift_schedule = [
    {
        "name":        row["Shift Name"],
        "start_hour":  int(row["Start Hour (0-23)"]),
        "end_hour":    int(row["End Hour (0-23)"]),
    }
    for _, row in sched_df.iterrows()
    if pd.notna(row["Shift Name"]) and str(row["Shift Name"]).strip()
]

if not shift_schedule:
    st.error("Please define at least one shift.")


# ── Step 4: Line Operating Calendar ──────────────────────────────────────────
st.header("Step 4 — Line Operating Calendar")
st.caption(
    "Define which days each line operates and how many hours per operating day. "
    "This drives **Utilization** and **TEEP** (Planned Production Time ÷ Scheduled Hours)."
)

_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# Build default calendar rows from detected lines (if production file is uploaded)
_detected_lines: list[str] = []
if prod_raw is not None and prod_mapping.get("line") is not None:
    _line_col = prod_mapping["line"]
    _detected_lines = sorted(prod_raw[_line_col].dropna().astype(str).unique().tolist())

if _detected_lines:
    _cal_key = "line_cal__" + "_".join(_detected_lines)   # changes if file changes → resets editor

    _default_cal = pd.DataFrame([
        {
            "Line":                line,
            "Mon": True, "Tue": True, "Wed": True, "Thu": True, "Fri": True,
            "Sat": False, "Sun": False,
            "Scheduled Hours/Day": 16,
        }
        for line in _detected_lines
    ])

    cal_df = st.data_editor(
        _default_cal,
        use_container_width=True,
        key=_cal_key,
        column_config={
            "Line":                 st.column_config.TextColumn("Line", disabled=True),
            "Mon":                  st.column_config.CheckboxColumn("Mon"),
            "Tue":                  st.column_config.CheckboxColumn("Tue"),
            "Wed":                  st.column_config.CheckboxColumn("Wed"),
            "Thu":                  st.column_config.CheckboxColumn("Thu"),
            "Fri":                  st.column_config.CheckboxColumn("Fri"),
            "Sat":                  st.column_config.CheckboxColumn("Sat"),
            "Sun":                  st.column_config.CheckboxColumn("Sun"),
            "Scheduled Hours/Day":  st.column_config.NumberColumn(
                "Scheduled Hours/Day", min_value=1, max_value=24, step=0.5
            ),
        },
    )

    # Build line_calendar dict: {line → {days: [weekday ints 0-6], hours_per_day: float}}
    line_calendar = {
        row["Line"]: {
            "days":         [i for i, d in enumerate(_DAYS) if row[d]],
            "hours_per_day": float(row["Scheduled Hours/Day"]),
        }
        for _, row in cal_df.iterrows()
    }

    # Show a quick summary
    with st.expander("Calendar summary"):
        for line, cfg in line_calendar.items():
            day_names = [_DAYS[d] for d in cfg["days"]]
            st.markdown(
                f"**{line}**: {', '.join(day_names) if day_names else '— no operating days —'} "
                f"· **{cfg['hours_per_day']:.0f} h/day** "
                f"· {len(cfg['days']) * cfg['hours_per_day']:.0f} h/week"
            )
else:
    st.info("Upload and map production data above to configure the line calendar.")
    line_calendar = {}


# ── Step 5: Industry & Configuration ──────────────────────────────────────────
st.header("Step 5 — Industry & Configuration")
col1, col2 = st.columns(2)

with col1:
    industry = st.selectbox(
        "Industry (for benchmark comparison)",
        list(INDUSTRY_BENCHMARKS.keys()),
        index=list(INDUSTRY_BENCHMARKS.keys()).index(st.session_state.selected_industry),
    )
    st.caption(f"ℹ️ {INDUSTRY_BENCHMARKS[industry]['notes']}")

with col2:
    st.info(
        "Calendar time per line is now configured above (Step 4). "
        "Utilization = Planned Production Time ÷ Scheduled Hours/Day."
    )


# ── Step 6: Process ───────────────────────────────────────────────────────────
st.header("Step 6 — Process & Validate")

if st.button("▶  Process Data", type="primary",
             disabled=(prod_raw is None or not shift_schedule or not _detected_lines)):

    # --- validate production mapping ---
    required_prod = ["line", "order_start", "order_end",
                     "total_units_produced", "good_units", "ideal_cycle_time_sec"]
    unmapped = [c for c in required_prod if prod_mapping.get(c) is None]
    if unmapped:
        st.error(f"Please map these required production columns first: {unmapped}")
        st.stop()

    # --- apply production mapping ---
    prod_df = apply_mapping(prod_raw.copy(), {k: v for k, v in prod_mapping.items() if v})
    prod_df["order_start"] = pd.to_datetime(prod_df["order_start"])
    prod_df["order_end"]   = pd.to_datetime(prod_df["order_end"])

    # --- explode orders → shift-level rows ---
    with st.spinner("Splitting orders across shifts …"):
        prod_shifted = explode_orders_to_shifts(prod_df, shift_schedule)

    if prod_shifted.empty:
        st.error(
            "No orders could be matched to any shift window. "
            "Check that your order timestamps and shift schedule are correct."
        )
        st.stop()

    # Apply line-specific calendar (scheduled hours/day → total_calendar_minutes)
    if line_calendar:
        def _cal_min(row):
            cfg = line_calendar.get(str(row["line"]))
            return (cfg["hours_per_day"] * 60) if cfg else 1440.0

        prod_shifted["total_calendar_minutes"] = prod_shifted.apply(_cal_min, axis=1)
    else:
        prod_shifted["total_calendar_minutes"] = 1440.0

    # --- apply stops mapping ---
    stops_df_clean = None
    if stops_raw is not None and any(v for v in stops_mapping.values()):
        stops_df_clean = apply_mapping(stops_raw.copy(), {k: v for k, v in stops_mapping.items() if v})
        for col in ["stop_start", "stop_end"]:
            if col in stops_df_clean.columns:
                stops_df_clean[col] = pd.to_datetime(stops_df_clean[col])
        if "date" in stops_df_clean.columns:
            stops_df_clean["date"] = pd.to_datetime(stops_df_clean["date"])

    # --- calculate metrics ---
    with st.spinner("Calculating OEE / TEEP / OOE …"):
        metrics_df = calculate_metrics(prod_shifted, stops_df_clean, shift_schedule=shift_schedule)

    # --- validate ---
    warnings, errors = validate_data(metrics_df, stops_df_clean)

    if errors:
        for e in errors:
            st.error(f"❌ {e}")
        st.warning("Fix errors above before proceeding. Metrics may be unreliable.")
    else:
        st.success("✅ Data processed successfully!")

    for w in warnings:
        st.warning(f"⚠️ {w}")

    # --- store in session state ---
    st.session_state.production_df      = prod_df        # order-level (raw)
    st.session_state.stops_df           = stops_df_clean
    st.session_state.metrics_df         = metrics_df     # shift-level metrics
    st.session_state.selected_industry  = industry
    st.session_state.benchmark          = INDUSTRY_BENCHMARKS[industry]
    st.session_state.shift_schedule     = shift_schedule
    st.session_state.line_calendar      = line_calendar
    st.session_state.data_loaded        = True

    # --- summary ---
    st.subheader("Data Summary")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Orders uploaded",    len(prod_df))
    c2.metric("Shift-level records", len(metrics_df))
    c3.metric("Production Lines",   metrics_df["line"].nunique())
    c4.metric("Days",               metrics_df["date"].nunique())
    c5.metric("Stop Events",        len(stops_df_clean) if stops_df_clean is not None else 0)

    st.subheader("Shift Split Preview")
    st.caption(
        "Each order row has been split into one row per shift it overlapped. "
        "Units are distributed proportionally by time."
    )
    preview_cols = ["line", "shift", "date", "planned_production_time_min",
                    "availability", "performance", "quality", "oee", "teep"]
    disp = metrics_df[[c for c in preview_cols if c in metrics_df.columns]].copy()
    for c in ["availability", "performance", "quality", "oee", "teep"]:
        if c in disp.columns:
            disp[c] = (disp[c] * 100).round(1).astype(str) + "%"
    disp["planned_production_time_min"] = disp["planned_production_time_min"].round(1)
    st.dataframe(disp.head(20), use_container_width=True)

    st.info("Navigate to **Dashboard** in the sidebar to see full analysis.")

elif st.session_state.data_loaded:
    st.success(
        f"✅ Data already loaded — {len(st.session_state.metrics_df)} shift-level records "
        f"from {len(st.session_state.production_df)} orders. Re-upload to change."
    )

# ── Sample data download ──────────────────────────────────────────────────────
st.markdown("---")
st.subheader("Need sample data to test?")
st.caption("Click to generate and download realistic sample files instantly — no setup required.")

sample_mode = st.radio(
    "Sample dataset type",
    ["Sequential (no overlap)", "With overlap (concurrent orders on same line)"],
    horizontal=True,
    help=(
        "**Sequential**: each order finishes before the next begins on the same line. "
        "**With overlap**: multiple orders run simultaneously on the same production line "
        "— useful for testing how the app handles concurrent production."
    ),
)
_overlap = sample_mode.startswith("With overlap")

col_a, col_b = st.columns(2)

@st.cache_data(show_spinner=False)
def _build_sample_files(overlap: bool = False):
    """Generate sample production and stops DataFrames in memory."""
    import io
    import sys as _sys
    _sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import random, numpy as _np
    from datetime import datetime, timedelta
    from sample_data.generate_samples import (
        LINES, generate_stops_for_order, generate_order,
    )
    random.seed(42); _np.random.seed(42)
    START = datetime(2024, 1, 1); N_DAYS = 14
    prod_rows, all_stops, order_counter = [], [], 1
    for day_off in range(N_DAYS):
        day_start = START + timedelta(days=day_off)
        for line, cfg in LINES.items():
            cursor = day_start + timedelta(hours=random.uniform(0, 6))
            for _ in range(random.randint(2, 4)):
                o_start = cursor
                o_end   = o_start + timedelta(hours=random.uniform(3, 10))
                if o_end > day_start + timedelta(days=2): break
                target_stop = (o_end - o_start).total_seconds() / 60 * (1 - cfg["avail"])
                target_stop = max(target_stop + _np.random.normal(0, 10), 0)
                stops = generate_stops_for_order(line, cfg, o_start, o_end, target_stop)
                actual_stop = sum((s["stop_end"]-s["stop_start"]).total_seconds()/60 for s in stops)
                prod_rows.append(generate_order(f"ORD-{order_counter:04d}", line, cfg, o_start, o_end, actual_stop))
                all_stops.extend(stops)
                order_counter += 1
                if overlap:
                    cursor = o_start + timedelta(hours=random.uniform(0.5, 2.0))
                else:
                    cursor = o_end + timedelta(hours=random.uniform(0, 3))

    prod_df  = pd.DataFrame(prod_rows)
    stops_df = pd.DataFrame(all_stops)

    prod_buf = io.BytesIO()
    stops_buf = io.BytesIO()
    prod_df.to_excel(prod_buf,  index=False, engine="openpyxl")
    stops_df.to_excel(stops_buf, index=False, engine="openpyxl")
    prod_buf.seek(0); stops_buf.seek(0)
    return prod_buf.getvalue(), stops_buf.getvalue()

_prod_fname  = "sample_production_overlap.xlsx"  if _overlap else "sample_production.xlsx"
_stops_fname = "sample_stops_overlap.xlsx"       if _overlap else "sample_stops.xlsx"

if col_a.button("⬇ Generate & Download production file"):
    with st.spinner("Generating sample data…"):
        prod_bytes, _ = _build_sample_files(_overlap)
    col_a.download_button(
        "⬇ Click here to download", prod_bytes,
        _prod_fname,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

if col_b.button("⬇ Generate & Download stops file"):
    with st.spinner("Generating sample data…"):
        _, stops_bytes = _build_sample_files(_overlap)
    col_b.download_button(
        "⬇ Click here to download", stops_bytes,
        _stops_fname,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
