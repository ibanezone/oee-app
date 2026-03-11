# Changelog — OEE & TEEP Calculator

All notable changes to this project are documented here.
Format: `vMAJOR.MINOR.PATCH` — **Major**: breaking change · **Minor**: new feature · **Patch**: bug fix / small improvement

---

## [v1.2.0] — 2026-03-11

### Added
- New sidebar page **🔧 Maintenance Analysis** — distinguishes Preventive (PM) vs Corrective (CM) maintenance stops per production line
  - Gauge KPIs: Planned Maintenance % (PMP), PM:CM Ratio, MTTR
  - Grouped bar charts per line (time + event count)
  - Per-line KPI table with status labels and MTBF
  - Daily PM vs CM trend chart
  - Prioritized improvement recommendations
  - Benchmarks: PMP ≥ 85% (world-class), PM:CM > 4:1, MTTR ≤ 15 min
- `MAINTENANCE_BENCHMARKS` dict added to `core/benchmarks.py`

### Fixed
- Evocon benchmark URL was returning 404 — updated to correct article URL
- All 5 benchmark sources now include a `key_figures` list with the exact numbers scraped from each reference (visible in the Benchmark Report expanders)

---

## [v1.1.0] — 2026-03-11

### Added
- Sample data generator now offers a choice between two dataset types:
  - **Sequential (no overlap)**: one order finishes before the next begins on the same line (previous behavior)
  - **With overlap**: multiple orders run concurrently on the same production line (overlapping timestamps)
- Radio selector added above the sample download buttons on the Upload page
- `generate_samples.py` now accepts an `--overlap` CLI flag
- Overlap files saved with `_overlap` suffix to distinguish them

### Fixed
- Benchmark source URLs in Benchmark Report were rendered as plain text — now clickable hyperlinks

---

## [v1.0.1] — 2026-03-02

### Fixed
- PDF export: Unicode characters in stop reasons caused encoding errors — replaced with ASCII-safe equivalents
- In-memory sample data generation on the Upload page now works without writing to disk

---

## [v1.0.0] — 2026-03-02

### Initial Release
- Multi-page Streamlit app: Upload, Dashboard, Stop Analysis, Shift Comparison, Benchmark Report
- Order-level production data upload (CSV / Excel) with auto column mapping
- Shift exploder: splits orders proportionally across shift windows
- Line operating calendar (scheduled hours/day, operating days)
- OEE, TEEP, OOE, Availability, Performance, Quality calculation
- Stop/downtime analysis with Pareto and frequency-vs-duration charts
- Industry benchmark comparison (9 industries) with gap-to-world-class analysis
- TEEP opportunity scenarios (+2h/+4h/+8h per day simulation)
- Excel and PDF export
- Sample data generator (3 lines × 14 days, cross-shift orders)
