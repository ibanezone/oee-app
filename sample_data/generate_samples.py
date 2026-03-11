"""
Generate realistic sample production and stops data for OEE/TEEP testing.

Production data is at ORDER level:
  - Each row is one production order with order_start / order_end timestamps.
  - Orders are NOT shift-aligned — they can start and end at arbitrary times
    and freely span multiple shifts.  The OEE app splits them automatically.

Stops data is at EVENT level with exact timestamps (no shift column).
The OEE app derives which shift each stop belongs to from the timestamps.

Run from the oee_app/ folder:
    python sample_data/generate_samples.py           # sequential (no overlap)
    python sample_data/generate_samples.py --overlap  # overlapping orders
"""
from __future__ import annotations

import argparse
import os
import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

random.seed(42)
np.random.seed(42)

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

# ── Config ────────────────────────────────────────────────────────────────────
START_DATE = datetime(2024, 1, 1, 0, 0, 0)
NUM_DAYS   = 14

LINES = {
    "Line A": {
        "ict_sec": 45,
        "avail": 0.88, "perf": 0.94, "qual": 0.92,
        "breakdown_prob": 0.25, "unplanned_share": 0.35,
    },
    "Line B": {   # problem line
        "ict_sec": 30,
        "avail": 0.77, "perf": 0.89, "qual": 0.85,
        "breakdown_prob": 0.50, "unplanned_share": 0.60,
    },
    "Line C": {   # best line
        "ict_sec": 60,
        "avail": 0.92, "perf": 0.95, "qual": 0.96,
        "breakdown_prob": 0.15, "unplanned_share": 0.25,
    },
}

STOP_TEMPLATES = {
    "breakdown":     {"stop_type": "unplanned", "stop_category": "Breakdown",
                      "reasons": ["Hydraulic failure", "Electrical fault", "Motor overload",
                                  "Sensor malfunction", "Conveyor jam"],
                      "duration_range": (45, 180)},
    "changeover":    {"stop_type": "planned",   "stop_category": "Changeover",
                      "reasons": ["Product changeover", "Size changeover", "Format change"],
                      "duration_range": (20, 60)},
    "maintenance":   {"stop_type": "planned",   "stop_category": "Scheduled Maintenance",
                      "reasons": ["Preventive maintenance", "Lubrication", "Filter replacement"],
                      "duration_range": (15, 45)},
    "material":      {"stop_type": "unplanned", "stop_category": "Material Shortage",
                      "reasons": ["Material shortage", "Late delivery", "Feeder empty"],
                      "duration_range": (10, 45)},
    "quality_check": {"stop_type": "planned",   "stop_category": "Quality Check",
                      "reasons": ["Quality inspection", "First article inspection", "In-process check"],
                      "duration_range": (10, 25)},
    "small_stop":    {"stop_type": "unplanned", "stop_category": "Small Stop",
                      "reasons": ["Sensor fault", "Part jam", "Air pressure drop", "Operator intervention"],
                      "duration_range": (2, 8)},
}


# ── Stop generation ───────────────────────────────────────────────────────────

def generate_stops_for_order(
    line: str,
    cfg: dict,
    order_start: datetime,
    order_end: datetime,
    target_stop_min: float,
) -> list[dict]:
    """Generate stop events within an order window summing ~target_stop_min."""
    stops = []
    remaining = target_stop_min
    cursor    = order_start + timedelta(minutes=random.uniform(10, 30))

    while remaining > 5 and cursor < order_end - timedelta(minutes=30):
        if remaining > 30 and random.random() < cfg["breakdown_prob"]:
            ttype = "breakdown"
        elif random.random() < cfg["unplanned_share"]:
            ttype = random.choice(["material", "small_stop", "breakdown"])
        else:
            ttype = random.choice(["changeover", "maintenance", "quality_check", "small_stop"])

        tmpl = STOP_TEMPLATES[ttype]
        d_min, d_max = tmpl["duration_range"]
        duration = min(random.uniform(d_min, d_max), remaining, 180)
        duration = max(duration, 2)

        stop_start = cursor
        stop_end   = cursor + timedelta(minutes=duration)
        if stop_end > order_end:
            break

        stops.append({
            "line":          line,
            "stop_start":    stop_start,
            "stop_end":      stop_end,
            "stop_type":     tmpl["stop_type"],
            "stop_category": tmpl["stop_category"],
            "stop_reason":   random.choice(tmpl["reasons"]),
        })

        remaining -= duration
        cursor     = stop_end + timedelta(minutes=random.uniform(10, 40))

    return stops


# ── Production order generation ───────────────────────────────────────────────

def generate_order(
    order_id: str,
    line: str,
    cfg: dict,
    order_start: datetime,
    order_end: datetime,
    actual_stop_min: float,
) -> dict:
    """Return one order-level production row."""
    avail = np.clip(cfg["avail"] + np.random.normal(0, 0.025), 0.5, 1.0)
    perf  = np.clip(cfg["perf"]  + np.random.normal(0, 0.015), 0.5, 1.0)
    qual  = np.clip(cfg["qual"]  + np.random.normal(0, 0.010), 0.5, 1.0)

    order_duration_min = (order_end - order_start).total_seconds() / 60
    run_time_min       = max(order_duration_min - actual_stop_min, 0)

    total_units = int(run_time_min * 60 * perf / cfg["ict_sec"])
    good_units  = int(total_units * qual)

    return {
        "order_id":             order_id,
        "line":                 line,
        "order_start":          order_start,
        "order_end":            order_end,
        "total_units_produced": max(total_units, 0),
        "good_units":           max(good_units, 0),
        "ideal_cycle_time_sec": cfg["ict_sec"],
    }


# ── Main generation ────────────────────────────────────────────────────────────

def generate(overlap: bool = False):
    """
    Generate sample production and stop data.

    Parameters
    ----------
    overlap : bool
        False (default) — orders run sequentially with a 0-3 h gap between them.
        True            — next order starts 0.5–2 h after the *previous start*,
                          so multiple orders can run simultaneously on the same
                          production line (overlapping timestamps).
    """
    prod_rows = []
    all_stops = []
    order_counter = 1

    for day_offset in range(NUM_DAYS):
        day_start = START_DATE + timedelta(days=day_offset)

        for line, cfg in LINES.items():
            # Generate 2–4 orders per line per day.
            # Orders start at an arbitrary hour and run 3–10 hours,
            # so they naturally cross shift boundaries.
            num_orders = random.randint(2, 4)
            cursor = day_start + timedelta(hours=random.uniform(0, 6))

            for _ in range(num_orders):
                order_duration_h = random.uniform(3, 10)
                order_start = cursor
                order_end   = order_start + timedelta(hours=order_duration_h)

                # Don't go more than 2 days ahead
                if order_end > day_start + timedelta(days=2):
                    break

                # Target stop time based on configured availability
                target_stop = (order_end - order_start).total_seconds() / 60 * (1 - cfg["avail"])
                target_stop = max(target_stop + np.random.normal(0, 10), 0)
                target_stop = min(target_stop, (order_end - order_start).total_seconds() / 60 * 0.6)

                stops = generate_stops_for_order(line, cfg, order_start, order_end, target_stop)
                actual_stop_min = sum(
                    (s["stop_end"] - s["stop_start"]).total_seconds() / 60
                    for s in stops
                )

                order_id = f"ORD-{order_counter:04d}"
                prod_rows.append(
                    generate_order(order_id, line, cfg, order_start, order_end, actual_stop_min)
                )
                all_stops.extend(stops)
                order_counter += 1

                if overlap:
                    # Next order starts 0.5–2 h after this one started → orders overlap
                    cursor = order_start + timedelta(hours=random.uniform(0.5, 2.0))
                else:
                    # Sequential: next order starts 0–3 h after this one ends
                    cursor = order_end + timedelta(hours=random.uniform(0, 3))

    prod_df  = pd.DataFrame(prod_rows)
    stops_df = pd.DataFrame(all_stops)

    suffix = "_overlap" if overlap else ""
    prod_path  = os.path.join(OUT_DIR, f"sample_production{suffix}.xlsx")
    stops_path = os.path.join(OUT_DIR, f"sample_stops{suffix}.xlsx")

    prod_df.to_excel(prod_path,  index=False)
    stops_df.to_excel(stops_path, index=False)

    print(f"✅ Generated {len(prod_df)} production orders → {prod_path}")
    print(f"   Columns: {list(prod_df.columns)}")
    print(f"✅ Generated {len(stops_df)} stop events    → {stops_path}")
    print(f"   Columns: {list(stops_df.columns)}")
    print()

    # Quick sanity check
    prod_df["duration_h"] = (
        pd.to_datetime(prod_df["order_end"]) - pd.to_datetime(prod_df["order_start"])
    ).dt.total_seconds() / 3600
    cross = prod_df[prod_df["duration_h"] > 7]
    print(f"  Orders spanning >7 h (likely crossing shifts): {len(cross)}")
    if overlap:
        overlapping = prod_df.groupby("line").apply(
            lambda g: (g.sort_values("order_start")["order_start"].shift(-1) < g.sort_values("order_start")["order_end"]).sum()
        ).sum()
        print(f"  Overlapping order pairs: {overlapping}")
    print()
    print("  Sample orders:")
    print(prod_df[["order_id", "line", "order_start", "order_end", "total_units_produced"]].head(8).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate OEE sample data")
    parser.add_argument("--overlap", action="store_true",
                        help="Generate overlapping orders on the same production line")
    args = parser.parse_args()
    generate(overlap=args.overlap)
