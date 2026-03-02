from thefuzz import process

PRODUCTION_COLUMNS = {
    "line": ["line", "machine", "equipment", "production_line", "line_name", "asset", "cell"],
    "order_id": ["order_id", "order", "work_order", "production_order", "order_number", "job_id", "job"],
    "order_start": ["order_start", "start_time", "start_datetime", "production_start", "order_begin", "start", "begin"],
    "order_end": ["order_end", "end_time", "end_datetime", "production_end", "finish_time", "order_finish", "end", "finish"],
    "total_units_produced": [
        "total_units_produced", "total_units", "units_produced",
        "total_parts", "production_count", "parts_produced", "quantity", "qty",
    ],
    "good_units": [
        "good_units", "good_parts", "accepted_units", "ok_units",
        "pass_units", "conforming_units",
    ],
    "ideal_cycle_time_sec": [
        "ideal_cycle_time_sec", "ict", "cycle_time_sec",
        "ideal_cycle_time", "theoretical_cycle_time",
    ],
}

STOPS_COLUMNS = {
    "line": ["line", "machine", "equipment", "production_line", "asset"],
    "date": ["date", "stop_date", "production_date", "day"],
    "shift": ["shift", "shift_name", "turn"],
    "stop_start": ["stop_start", "start_time", "downtime_start", "fault_start", "start"],
    "stop_end": ["stop_end", "end_time", "downtime_end", "fault_end", "end"],
    "stop_type": ["stop_type", "type", "planned_unplanned", "downtime_type"],
    "stop_category": ["stop_category", "category", "loss_category", "reason_category"],
    "stop_reason": ["stop_reason", "reason", "description", "fault_reason", "downtime_reason"],
}


def auto_map_columns(file_columns: list, target_columns: dict, threshold: int = 60) -> dict:
    """
    Auto-map file columns to expected columns using fuzzy matching.
    Returns {expected_col: matched_file_col_or_None}.
    """
    file_cols_norm = {c.lower().replace(" ", "_"): c for c in file_columns}
    mapping = {}

    for expected, aliases in target_columns.items():
        matched = None

        # 1. Exact match on any alias
        for alias in aliases:
            norm = alias.lower().replace(" ", "_")
            if norm in file_cols_norm:
                matched = file_cols_norm[norm]
                break

        # 2. Fuzzy match
        if matched is None:
            best_score = 0
            for alias in aliases:
                result = process.extractOne(alias, list(file_cols_norm.keys()), score_cutoff=threshold)
                if result and result[1] > best_score:
                    best_score = result[1]
                    matched = file_cols_norm[result[0]]

        mapping[expected] = matched

    return mapping


def apply_mapping(df, mapping: dict):
    """Rename df columns according to mapping and return cleaned df."""
    rename = {v: k for k, v in mapping.items() if v is not None}
    return df.rename(columns=rename)
