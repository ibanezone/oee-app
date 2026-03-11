# ── Benchmark data sources ────────────────────────────────────────────────────
# The figures below are derived from the following publicly available references:
BENCHMARK_SOURCES = [
    {
        "name": "OEE.com / Vorne Industries — OEE Methodology & World-Class Definition",
        "url": "https://www.oee.com/world-class-oee/",
        "note": (
            "Defines world-class OEE at ≥ 85% for discrete manufacturing and establishes the "
            "A × P × Q framework. The 85 % threshold is the most widely cited industry standard."
        ),
        "key_figures": [
            "World-class OEE: 85%",
            "World-class Availability: 90%",
            "World-class Performance: 95%",
            "World-class Quality: 99%",
            "Typical manufacturing average: ~60% OEE",
            "More facilities operate below 45% than above 85%",
            "Source: Seiichi Nakajima, Introduction to TPM (1984) — validated by Vorne/OEE.com",
        ],
    },
    {
        "name": "Evocon — World-Class OEE: Industry Benchmarks from 50+ Countries (2024)",
        "url": "https://evocon.com/articles/world-class-oee-industry-benchmarks-from-more-than-50-countries/",
        "note": (
            "Industry-specific OEE averages based on anonymised data from 3,500+ machines "
            "connected to Evocon across 50+ countries (June 2023 – May 2024). "
            "Reports a global average of 55–60% OEE."
        ),
        "key_figures": [
            "Dataset: 3,500+ machines, 50+ countries, June 2023 – May 2024",
            "Global OEE average: 55–60% (most common distribution peak)",
            "World-class threshold: ≥ 85% (per Nakajima 1984)",
            "~6% of manufacturers achieve ≥ 85% OEE on yearly averages",
            "~3% achieve world-class when accounting for measurement errors",
            "Improvement potential: 10–20% OEE uplift within 6 months of systematic tracking",
        ],
    },
    {
        "name": "MESA International — Manufacturing Enterprise Solutions & KPI Survey",
        "url": "https://www.mesa.org",
        "note": (
            "Enterprise OEE and TEEP targets for regulated and high-volume industries, including "
            "pharmaceutical and medical device sectors."
        ),
        "key_figures": [
            "OEE target range (regulated industries): 65–75%",
            "TEEP benchmark for high-utilisation plants: 45–55%",
            "Note: MESA benchmarks focus on enterprise-wide performance across multi-site operations",
            "Source: MESA KPI survey aggregated from member plant data",
        ],
    },
    {
        "name": "Lean Production / Shingo Institute — Availability, Performance & Quality targets",
        "url": "https://shingo.org",
        "note": (
            "Component-level benchmarks (A, P, Q) used in lean and TPM programmes. "
            "Basis for the 90 / 95 / 99 component targets in automotive and electronics."
        ),
        "key_figures": [
            "Lean / TPM world-class Availability: 90%",
            "Lean / TPM world-class Performance: 95%",
            "Lean / TPM world-class Quality: 99%",
            "Planned Maintenance Percentage (PMP) world-class: ≥ 85%",
            "PM Compliance world-class: ≥ 90%",
            "TPM potential: 15–25% improvement in equipment efficiency within 3 years",
        ],
    },
    {
        "name": "McKinsey & Company — Industry 4.0 and OEE in Process Industries",
        "url": "https://www.mckinsey.com/capabilities/operations",
        "note": (
            "Continuous-process (chemical) benchmarks and context for TEEP in 24/7 operations. "
            "Indicates world-class OEE of 90–95% for continuous processes."
        ),
        "key_figures": [
            "World-class OEE for continuous/chemical processes: 90–95%",
            "Typical TEEP for 24/7 continuous operations: 75–85%",
            "Industry 4.0 uplift from real-time monitoring: 10–15% OEE improvement reported",
            "Note: continuous processes have higher OEE potential due to minimal setup/changeover",
        ],
    },
]

# ── Maintenance benchmarks ─────────────────────────────────────────────────────
MAINTENANCE_BENCHMARKS = {
    "planned_maintenance_pct": {
        "world_class": 85,   # ≥ 85% of maintenance time is planned/preventive
        "good":        75,
        "average":     60,
        "poor":        45,
        "description": "Planned Maintenance % (PM time ÷ total maintenance time × 100)",
        "source": "Fiix Software / industry standard — world-class target ≥ 85%",
    },
    "pm_cm_ratio": {
        "world_class": 4.0,  # PM events : CM events ≥ 4:1
        "good":        3.0,
        "average":     2.0,
        "poor":        1.0,
        "description": "PM:CM Ratio (preventive events ÷ corrective events)",
        "source": "TPM methodology — world-class plants achieve > 4:1 PM to CM ratio",
    },
    "mttr_minutes": {
        "world_class": 15,   # ≤ 15 min average time to repair
        "good":        30,
        "average":     60,
        "poor":        120,
        "description": "MTTR — Mean Time To Repair (avg corrective stop duration in minutes)",
        "source": "Industry convention; lower is better",
        "lower_is_better": True,
    },
}

INDUSTRY_BENCHMARKS = {
    "Automotive": {
        "oee_world_class": 85, "oee_good": 75, "oee_average": 65, "oee_poor": 50,
        "availability_target": 90, "performance_target": 95, "quality_target": 99,
        "teep_world_class": 60, "teep_average": 40,
        "notes": "Toyota lean benchmark: 85%+. Industry avg ~65-75%."
    },
    "Food & Beverage": {
        "oee_world_class": 85, "oee_good": 75, "oee_average": 65, "oee_poor": 45,
        "availability_target": 90, "performance_target": 92, "quality_target": 98,
        "teep_world_class": 55, "teep_average": 35,
        "notes": "Nestlé world-class lines reach 80-85%. High cleaning/CIP time reduces availability."
    },
    "Pharmaceuticals": {
        "oee_world_class": 70, "oee_good": 60, "oee_average": 50, "oee_poor": 35,
        "availability_target": 80, "performance_target": 90, "quality_target": 99,
        "teep_world_class": 45, "teep_average": 25,
        "notes": "Regulatory cleaning/validation means 70% is world-class here."
    },
    "Electronics & Semiconductor": {
        "oee_world_class": 85, "oee_good": 78, "oee_average": 70, "oee_poor": 55,
        "availability_target": 92, "performance_target": 95, "quality_target": 98,
        "teep_world_class": 65, "teep_average": 45,
        "notes": "Foxconn digital transformation benchmark: 85%+."
    },
    "Medical Devices": {
        "oee_world_class": 82, "oee_good": 75, "oee_average": 68, "oee_poor": 50,
        "availability_target": 88, "performance_target": 93, "quality_target": 99,
        "teep_world_class": 58, "teep_average": 40,
        "notes": "Highest performing regulated industry. Strict QC drives quality scores up."
    },
    "Aerospace & Defense": {
        "oee_world_class": 75, "oee_good": 65, "oee_average": 55, "oee_poor": 40,
        "availability_target": 82, "performance_target": 88, "quality_target": 98,
        "teep_world_class": 50, "teep_average": 30,
        "notes": "High-mix low-volume. Complex setups reduce OEE significantly."
    },
    "Discrete / General Manufacturing": {
        "oee_world_class": 85, "oee_good": 70, "oee_average": 60, "oee_poor": 45,
        "availability_target": 90, "performance_target": 95, "quality_target": 99,
        "teep_world_class": 55, "teep_average": 35,
        "notes": "General benchmark. Global average hovers at 55-60% (Evocon 2024)."
    },
    "Plastics & Rubber": {
        "oee_world_class": 80, "oee_good": 68, "oee_average": 58, "oee_poor": 42,
        "availability_target": 88, "performance_target": 92, "quality_target": 97,
        "teep_world_class": 52, "teep_average": 33,
        "notes": "Material variability and mold changeovers are main loss drivers."
    },
    "Chemical / Process Industry": {
        "oee_world_class": 92, "oee_good": 85, "oee_average": 75, "oee_poor": 60,
        "availability_target": 95, "performance_target": 97, "quality_target": 99,
        "teep_world_class": 75, "teep_average": 55,
        "notes": "Continuous processes run 24/7 with minimal stops. Highest OEE potential."
    },
}
