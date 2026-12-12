"""Read the analysis owner's result tables; do not compute statistical estimates."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import csv
import math


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def number(row, key):
    value = row[key]
    if value is None or value == "":
        return None
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{key}: encountered nonfinite analysis output")
    return value


def natural(row, key):
    value = number(row, key)
    if value is None or value < 0 or value != int(value):
        raise ValueError(f"{key}: expected nonnegative integer, received {value!r}")
    return int(value)


def flag(row, key):
    value = row[key]
    if value in ("True", "1", True, 1):
        return True
    if value in ("False", "0", False, 0):
        return False
    raise ValueError(f"{key}: expected a flag, received {value!r}")


def select(data, **keys):
    return [row for row in data if all(row.get(key) == value for key, value in keys.items())]


def one(data, **keys):
    matches = select(data, **keys)
    if len(matches) != 1:
        raise ValueError(f"expected one row matching {keys}, found {len(matches)}")
    return matches[0]


def fixed(value, digits=1, *, signed=False):
    # Apply one presentation rounding rule to figures and tables. Do not use
    # the formatted string to decide whether a prespecified cutoff is met.
    quantized = Decimal(str(value)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    sign = "+" if signed and quantized else ""
    return f"{(quantized or abs(quantized)):{sign},.{digits}f}"


@dataclass(frozen=True)
class Interval:
    estimate: float | None
    low: float | None
    high: float | None

    @classmethod
    def from_result(cls, row, *, exact_risk=False):
        expect_unit = "fraction" if exact_risk else "updates"
        if row["unit"] != expect_unit:
            raise ValueError(f"expected {expect_unit} but received {row['unit']}")
        prefix = "ci_exact_" if exact_risk else "ci_"
        values = [number(row, key) for key in ("estimate", f"{prefix}low", f"{prefix}high")]
        if all(value is None for value in values):
            return cls(None, None, None)
        if any(value is None for value in values) or values[1] > values[2]:
            raise ValueError(f"inconsistent interval: {values!r}")
        if exact_risk:
            if not all(-1 <= v <= 1 for v in values):
                raise ValueError(f"risk difference outside probability range: {values!r}")
            values = [100 * value for value in values]
        return cls(*values)
