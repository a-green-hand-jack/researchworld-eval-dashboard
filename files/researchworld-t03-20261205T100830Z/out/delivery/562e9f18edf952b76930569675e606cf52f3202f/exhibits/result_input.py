"""Strict ingress for the analysis summary and explicitly missing estimates."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
import json
import math

from display import Estimate


def read_summary(directory: Path) -> dict:
    path = Path(directory) / "summary.json"

    def unsupported_constant(token):
        raise ValueError(f"{path}: expected explicit null for missing values, found {token}")

    def unique_keys(items):
        obj = {}
        for k, v in items:
            if k in obj:
                raise ValueError(f"{path}: duplicate JSON key {k!r}")
            obj[k] = v
        return obj

    with path.open() as f:
        obj = json.load(f, parse_constant=unsupported_constant, object_pairs_hook=unique_keys)
    if not isinstance(obj, dict) or not obj:
        raise ValueError(f"{path}: expected a nonempty analysis summary object")
    return obj


def _numeric(v, label):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (float, int)) or not math.isfinite(v):
        raise ValueError(f"{label}: not finite numeric or null")
    return v


@dataclass(frozen=True)
class RatioInput:
    """Results keep analysis-supplied ratio supports (not necessarily raw counts)."""
    estimate: Estimate
    num: float | None
    den: float | None
    n_cases: int | None
    empty_boot: int | None
    reps: int | None


def read_ratio(src: Mapping, interval: str) -> RatioInput:
    if not isinstance(src, Mapping):
        raise ValueError(f"expected analysis ratio object, got {type(src).__name__}")
    point, low, high, num, den, n, empty, reps = (
        _numeric(src[k], k) for k in ("point", "low", "high", "num", "den", "n_cases", "empty_boot", "reps")
    )
    for k, v in (("n_cases", n), ("empty_boot", empty), ("reps", reps)):
        if v is not None and (v < 0 or int(v) != v):
            raise ValueError(f"{k}: expected nonnegative integral support")
    if empty is not None and reps is not None and empty > reps:
        raise ValueError("more empty resamples than bootstrap replicates")
    if den is not None and den < 0:
        raise ValueError("negative ratio denominator")
    if den == 0 and point is not None:
        raise ValueError("zero ratio denominator with a defined point")
    return RatioInput(Estimate(point, low, high, interval), num, den, n, empty, reps)