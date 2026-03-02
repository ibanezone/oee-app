import streamlit as st

st.set_page_config(
    page_title="OEE & TEEP Calculator",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Session-state defaults (shared across all pages) ─────────────────────────
for key, val in [
    ("data_loaded", False),
    ("production_df", None),
    ("stops_df", None),
    ("metrics_df", None),
    ("selected_industry", "Automotive"),
    ("benchmark", None),
]:
    if key not in st.session_state:
        st.session_state[key] = val

# ── Home page ─────────────────────────────────────────────────────────────────
st.title("🏭 OEE & TEEP Calculator")
st.markdown("### Total Effective Equipment Performance Analysis Platform")

st.markdown("""
This tool calculates **OEE**, **TEEP**, and **OOE** from your production and downtime data,
compares results against industry benchmarks, and guides you toward improvement.

---

#### How to get started
""")

col1, col2, col3, col4, col5 = st.columns(5)
col1.info("**1. Upload**\nUpload your production CSV/Excel and stops data")
col2.info("**2. Dashboard**\nOEE/TEEP/OOE KPIs, trend charts, waterfall, heatmap")
col3.info("**3. Stop Analysis**\nPareto of stop reasons, frequency vs duration")
col4.info("**4. Shift Comparison**\nBest/worst shifts & lines, gap analysis")
col5.info("**5. Benchmark Report**\nIndustry comparison & improvement roadmap")

st.markdown("---")

if st.session_state.data_loaded and st.session_state.metrics_df is not None:
    mdf = st.session_state.metrics_df
    st.success(
        f"✅ **Data loaded** — {len(mdf)} shift records · "
        f"{mdf['line'].nunique()} lines · "
        f"{mdf['date'].nunique()} days · "
        f"Industry: {st.session_state.selected_industry}"
    )
else:
    st.warning("⚠️ No data loaded yet. Navigate to **Upload** in the sidebar to begin.")

st.markdown("""
---
#### Metric Definitions

| Metric | Formula |
|--------|---------|
| **OEE** | Availability × Performance × Quality |
| **Availability** | Run Time / Planned Production Time |
| **Performance** | (Units × Ideal Cycle Time) / Run Time |
| **Quality** | Good Units / Total Units |
| **TEEP** | OEE × Utilization |
| **Utilization** | Planned Production Time / Total Calendar Time |
| **OOE** | OOE Availability × Performance × Quality |
| **OOE Availability** | Run Time / Operating Time (shift duration) |

#### Six Big Losses
| # | Category | Loss Type |
|---|----------|-----------|
| 1 | Unplanned Stops | Availability |
| 2 | Planned Stops | Availability |
| 3 | Small Stops | Performance |
| 4 | Reduced Speed | Performance |
| 5 | Production Rejects | Quality |
| 6 | Startup Rejects | Quality |
""")
