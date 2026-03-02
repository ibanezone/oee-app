# OEE & TEEP Calculator

A web application for calculating and analysing **OEE** (Overall Equipment Effectiveness), **TEEP** (Total Effective Equipment Performance), and **OOE** (Overall Operations Effectiveness) from production order data.

## Features

- **Order-level input** — upload production data at order granularity (start/end timestamps); the app splits orders across shifts automatically.
- **Configurable shift schedule** — define any number of shifts; midnight-crossing shifts (e.g. Night 22:00–06:00) are handled natively.
- **Line operating calendar** — set operating days and scheduled hours per line to drive correct Utilisation and TEEP calculations.
- **Automatic stop attribution** — stop events are assigned to shifts from timestamps; no manual shift column required.
- **Industry benchmarks** — compare against world-class targets for 9 sectors (Automotive, Pharma, F&B, Electronics, etc.).
- **Interactive dashboard** — KPI gauges, waterfall of time losses, Six Big Losses, trend charts, shift×line heatmap, Pareto of stop reasons.
- **Excel & PDF export** — one-click report generation.

## Pages

| Page | Description |
|------|-------------|
| **Upload** | Load production orders + stops, configure shifts, line calendar and industry |
| **Dashboard** | OEE / TEEP / OOE KPIs, benchmark comparison, 8 interactive charts |
| **Stop Analysis** | Pareto of stop reasons, event table, frequency vs. duration scatter |
| **Shift Comparison** | Side-by-side comparison of shifts and lines, OEE heatmap |
| **Benchmark Report** | Gap to world-class, prioritised improvement roadmap, TEEP opportunity |

## Input Format

### Production file (one row per order)

| Column | Required | Description |
|--------|----------|-------------|
| `line` | Yes | Machine / production line identifier |
| `order_start` | Yes | Order start datetime |
| `order_end` | Yes | Order end datetime |
| `total_units_produced` | Yes | Total units produced in the order |
| `good_units` | Yes | Conforming (non-defective) units |
| `ideal_cycle_time_sec` | Yes | Theoretical minimum cycle time in seconds |
| `order_id` | No | Order reference |

### Stops file (one row per stop event)

| Column | Required | Description |
|--------|----------|-------------|
| `line` | Yes | Line where the stop occurred |
| `stop_start` | Yes | Stop start datetime |
| `stop_end` | Yes | Stop end datetime |
| `stop_type` | Recommended | `planned` or `unplanned` |
| `stop_category` | Recommended | e.g. Breakdown, Changeover, Maintenance |
| `stop_reason` | Recommended | Specific reason description |
| `shift` | No | Derived automatically from timestamps if omitted |

Column names are matched automatically via fuzzy matching — exact names are not required.

## Quick Start

```bash
# 1. Clone
git clone https://github.com/ibanezone/oee-app.git
cd oee-app

# 2. Install dependencies
pip install -r requirements.txt

# 3. Generate sample data
python sample_data/generate_samples.py

# 4. Run
streamlit run app.py
```

Then open [http://localhost:8501](http://localhost:8501), go to **Upload**, and load the generated sample files from `sample_data/`.

## Requirements

- Python 3.9+
- See `requirements.txt`

## Calculations

| Metric | Formula |
|--------|---------|
| Availability | Run Time / Planned Production Time |
| Performance | (Units × Ideal Cycle Time) / (Run Time × 60) |
| Quality | Good Units / Total Units Produced |
| OEE | Availability × Performance × Quality |
| Utilisation | Planned Production Time / Scheduled Hours per Day |
| TEEP | OEE × Utilisation |

OEE is always aggregated by summing component values (run time, productive seconds, units) — never by averaging rates — to ensure mathematically correct results across any grouping dimension.

## Benchmark Sources

- [OEE.com / Vorne Industries](https://www.oee.com/world-class-oee/) — OEE methodology and world-class definition
- [Evocon Global OEE Benchmark Report 2023/2024](https://evocon.com/articles/oee-benchmarks/) — industry-specific averages
- [MESA International](https://www.mesa.org) — enterprise KPI targets
- [Shingo Institute](https://shingo.org) — Lean/TPM component benchmarks
- [McKinsey & Company](https://www.mckinsey.com/capabilities/operations) — process industry benchmarks

## License

MIT
