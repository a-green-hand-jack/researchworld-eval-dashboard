"""Read analysis-owned summaries without changing the analysis estimands."""

from __future__ import annotations

import csv
from math import isfinite
from pathlib import Path


def index_csv(path: Path, keys: tuple[str, ...]) -> dict[tuple[str, ...], dict[str, str]]:
    rows = {}
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or not set(keys) <= set(reader.fieldnames):
            raise ValueError(f"{path}: expected unique keys {keys}")
        if len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(f"{path}: duplicate column name")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path}:{reader.line_num}: number of fields does not match header")
            key = tuple(row[k] for k in keys)
            if any(not value for value in key) or key in rows:
                raise ValueError(f"{path}:{reader.line_num}: blank or duplicate key {key}")
            rows[key] = row
    if not rows:
        raise ValueError(f"{path}: no data rows")
    return rows


def value(row: dict[str, str], field: str) -> float | None:
    raw = row[field].strip()
    if raw == "" or raw.lower() == "nan":
        return None
    number = float(raw)
    if not isfinite(number):
        raise ValueError(f"Non-finite summary {field} = {raw!r}")
    return number


def count(row: dict[str, str], field: str) -> int:
    number = int(row[field])
    if number < 0:
        raise ValueError(f"Negative count {field} = {number}")
    return number


def triple(row: dict[str, str], field: str, scale: float = 1) -> tuple[float | None, float | None, float | None]:
    vals = tuple(value(row, field + suffix) for suffix in ("", "_lo", "_hi"))
    estimate, lo, hi = vals
    if (lo is None) != (hi is None) or (lo is not None and (lo > hi or estimate is None)):
        raise ValueError(f"Invalid point or interval {field} = {vals}")
    return tuple(x * scale if x is not None else None for x in vals)
