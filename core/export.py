from __future__ import annotations

import io

import numpy as np
import pandas as pd
from fpdf import FPDF


# ── Excel export ─────────────────────────────────────────────────────────────

def export_excel(metrics_df: pd.DataFrame, stops_df: pd.DataFrame | None, benchmark: dict, industry: str) -> io.BytesIO:
    buf = io.BytesIO()

    pct_cols = ["availability", "performance", "quality", "oee", "teep", "utilization", "ooe"]

    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        # Sheet 1 – Summary KPIs per line
        summary_rows = []
        for line, g in metrics_df.groupby("line"):
            row = {"Line": line}
            for col in pct_cols:
                if col in g.columns:
                    row[col.upper() + " %"] = round(g[col].mean() * 100, 1)
            row["Total Shifts"] = len(g)
            row["Total Units"] = int(g["total_units_produced"].sum())
            row["Good Units"] = int(g["good_units"].sum())
            summary_rows.append(row)
        summary_df = pd.DataFrame(summary_rows)
        summary_df.to_excel(writer, sheet_name="Summary KPIs", index=False)

        # Sheet 2 – Per-shift detail
        detail_cols = [
            "line", "shift", "date",
            "planned_production_time_min", "total_stop_time_min",
            "planned_stop_time_min", "unplanned_stop_time_min", "run_time_min",
            "total_units_produced", "good_units",
            "availability", "performance", "quality", "oee", "teep", "ooe",
        ]
        avail = [c for c in detail_cols if c in metrics_df.columns]
        detail = metrics_df[avail].copy()
        for c in pct_cols:
            if c in detail.columns:
                detail[c] = (detail[c] * 100).round(1)
        detail.to_excel(writer, sheet_name="Per-Shift Detail", index=False)

        # Sheet 3 – Stop analysis
        if stops_df is not None and len(stops_df) > 0:
            sc = stops_df.copy()
            if "stop_start" in sc.columns and "stop_end" in sc.columns:
                sc["duration_min"] = (
                    pd.to_datetime(sc["stop_end"]) - pd.to_datetime(sc["stop_start"])
                ).dt.total_seconds() / 60
            sc.to_excel(writer, sheet_name="Stop Analysis", index=False)

        # Sheet 4 – Benchmark comparison
        bm_rows = []
        for metric, label in [
            ("oee", "OEE"), ("availability", "Availability"),
            ("performance", "Performance"), ("quality", "Quality"),
            ("teep", "TEEP"),
        ]:
            if metric in metrics_df.columns:
                actual = metrics_df[metric].mean() * 100
                target_key = f"{metric}_world_class" if metric in ("oee", "teep") else f"{metric}_target"
                target = benchmark.get(target_key, np.nan)
                bm_rows.append({
                    "Metric": label,
                    "Your Value %": round(actual, 1),
                    "Industry Average %": benchmark.get(f"{metric}_average", benchmark.get("oee_average", "–")),
                    "World-Class Target %": target,
                    "Gap pp": round(actual - target, 1) if not np.isnan(target) else "–",
                })
        bm_df = pd.DataFrame(bm_rows)
        bm_df.to_excel(writer, sheet_name="Benchmark Comparison", index=False)

    buf.seek(0)
    return buf


# ── PDF export ────────────────────────────────────────────────────────────────

def _safe(text: str) -> str:
    """Replace Unicode characters that FPDF's core fonts cannot encode."""
    replacements = {
        "\u2013": "-", "\u2014": "-",   # en-dash, em-dash
        "\u2019": "'", "\u2018": "'",   # curly quotes
        "\u201c": '"', "\u201d": '"',   # curly double quotes
        "\u2265": ">=", "\u2264": "<=", # >= <=
        "\u00d7": "x",                  # multiplication sign
        "\u2192": "->",                 # right arrow
        "\u00b0": " deg",               # degree sign
        "\u00e9": "e", "\u00e8": "e",   # accented e
        "\u00fc": "u", "\u00f6": "o", "\u00e4": "a",  # umlauts
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    # Strip anything still outside Latin-1
    return text.encode("latin-1", errors="replace").decode("latin-1")


def export_pdf(metrics_df: pd.DataFrame, industry: str, benchmark: dict) -> io.BytesIO:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", style="B", size=18)
    pdf.cell(0, 12, "OEE & TEEP Summary Report", ln=True, align="C")
    pdf.set_font("Helvetica", size=11)
    pdf.cell(0, 7, _safe(f"Industry: {industry}"), ln=True, align="C")
    pdf.ln(4)

    # Overall KPIs
    pdf.set_font("Helvetica", style="B", size=13)
    pdf.cell(0, 9, "Overall KPIs", ln=True)
    pdf.set_font("Helvetica", size=10)

    kpis = [
        ("OEE", "oee", "oee_world_class"),
        ("TEEP", "teep", "teep_world_class"),
        ("Availability", "availability", "availability_target"),
        ("Performance", "performance", "performance_target"),
        ("Quality", "quality", "quality_target"),
        ("Utilization", "utilization", None),
        ("OOE", "ooe", None),
    ]

    pdf.set_fill_color(220, 220, 220)
    for header, w in [("Metric", 55), ("Your Value", 35), ("Target", 35), ("Gap", 35)]:
        pdf.cell(w, 7, header, border=1, fill=True)
    pdf.ln()

    pdf.set_fill_color(255, 255, 255)
    for label, col, bm_key in kpis:
        if col not in metrics_df.columns:
            continue
        val = metrics_df[col].mean() * 100
        target = benchmark.get(bm_key) if bm_key else None
        gap = f"{val - target:+.1f} pp" if target is not None else "N/A"
        target_str = f"{target}%" if target is not None else "N/A"
        pdf.cell(55, 7, _safe(label), border=1)
        pdf.cell(35, 7, f"{val:.1f}%", border=1)
        pdf.cell(35, 7, _safe(target_str), border=1)
        pdf.cell(35, 7, _safe(gap), border=1)
        pdf.ln()

    pdf.ln(6)

    # Per-line summary
    pdf.set_font("Helvetica", style="B", size=13)
    pdf.cell(0, 9, "Performance by Line", ln=True)
    pdf.set_font("Helvetica", size=10)

    pdf.set_fill_color(220, 220, 220)
    for header, w in [("Line", 40), ("OEE%", 25), ("Avail%", 25), ("Perf%", 25), ("Qual%", 25), ("TEEP%", 25), ("Shifts", 25)]:
        pdf.cell(w, 7, header, border=1, fill=True)
    pdf.ln()

    for line, g in metrics_df.groupby("line"):
        pdf.cell(40, 7, _safe(str(line)), border=1)
        for col in ["oee", "availability", "performance", "quality", "teep"]:
            v = g[col].mean() * 100 if col in g.columns else 0
            pdf.cell(25, 7, f"{v:.1f}%", border=1)
        pdf.cell(25, 7, str(len(g)), border=1)
        pdf.ln()

    pdf.ln(6)

    # Benchmark notes
    pdf.set_font("Helvetica", style="B", size=11)
    pdf.cell(0, 8, "Industry Notes", ln=True)
    pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(0, 6, _safe(benchmark.get("notes", "")))

    buf = io.BytesIO(pdf.output())
    buf.seek(0)
    return buf
