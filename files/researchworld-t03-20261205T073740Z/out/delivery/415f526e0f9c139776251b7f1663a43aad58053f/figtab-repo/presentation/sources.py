"""Strict readers for the experiment-owned results/summary CSV exports."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

from .style import Estimate


@dataclass(frozen=True)
class Record:
    fields: dict[str, str]
    location: str

    def s(self, key: str) -> str:
        if key not in self.fields or self.fields[key] is None:
            raise ValueError(f"missing field {key!r} at {self.location}")
        return self.fields[key].strip()

    def optional(self, key: str) -> float | None:
        text = self.s(key)
        if text == "":
            return None
        val = float(text)
        if not isfinite(val):
            raise ValueError(f"expected a finite value or empty CSV cell for {key!r} at {self.location}")
        return val

    def n(self, key: str) -> float:
        value = self.optional(key)
        if value is None:
            raise ValueError(f"missing value for {key!r} at {self.location}")
        return value

    def i(self, key: str) -> int:
        value = self.n(key)
        if not value.is_integer():
            raise ValueError(f"expected an integral value for {key!r} at {self.location}")
        return int(value)

    def est(self, key: str) -> Estimate:
        return Estimate(self.optional(key), self.optional(key + "_lo"), self.optional(key + "_hi"))

    def conditional_regret(self, *, agreement: bool = False) -> tuple[Estimate, int]:
        """Use distinct cases, not the number of wrong fits or agreeing pairs."""
        key, denominator, support = ('wrong_agreement_regret_mean', 'wrong_agreements', 'wrong_agreement_cases') \
            if agreement else ('wrong_regret_mean', 'wrong', 'wrong_cases')
        n = self.i(support)
        if not 0 <= n <= min(self.i('cases'), self.i(denominator)) or bool(n) != bool(self.i(denominator)):
            raise ValueError(f'inconsistent {support} at {self.location}')
        return with_case_support(self.est(key), n), n


def with_case_support(estimate: Estimate, support: int) -> Estimate:
    """Conditionals have no point at zero support, and no interval at one case."""
    if support < 0 or bool(support) != (estimate.value is not None):
        raise ValueError('conditional estimate does not match its distinct-case support')
    return Estimate(estimate.value) if support == 1 else estimate


def read_csv(path: Path, keys: tuple[str, ...], *, allow_empty: bool = False) -> list[Record]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(f"empty or duplicate CSV header: {path}")
        rows = [Record(row, f"{path.name}:{i}") for i, row in enumerate(reader, 2)]
    if not rows and not allow_empty:
        raise ValueError(f"no outcomes in {path}")
    ids = [tuple(row.s(k) for k in keys) for row in rows]
    if len(set(ids)) != len(ids) or any(not all(key) for key in ids):
        raise ValueError(f"duplicate or blank record keys in {path}: {keys}")
    return rows


def lookup(records: list[Record], **condition: str) -> Record:
    matches = [rec for rec in records if all(rec.s(k) == v for k, v in condition.items())]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one record for {condition!r}, got {len(matches)}")
    return matches[0]


CORE_CELLS = (("german", "rf"), ("german", "gb"), ("acs", "rf"), ("acs", "gb"), ("acs", "mlp"))
METHODS = {"kernel": "Kernel", "leverage": "Leverage", "permutation": "Permutation"}
DS = {"german": "German Credit", "acs": "ACSIncome"}
MODEL = {"rf": "RF", "gb": "Boosted trees", "mlp": "MLP"}
SCORE = {"raw": "raw log-odds", "probability": "probability"}
STRATA = {"le_01": "≤1%", "le_05": "1–5%", "gt_05": ">5%"}
POLICY = {"boundary": "Boundary", "global": "Global", "gap": "Gap only", "always": "Always valid",
          "random": "Random", "half": "Half-cap agree"}
ARM = {"kernel": "Kernel", "leverage": "Leverage", "permutation": "Permutation", "trace_gates": "Boundary + global",
       "gap": "Gap only", "random": "Random", "half": "Half-cap agreement", "exact_api": "Exact enumeration",
       "exact_tree": "Grouped exact tree"}


def cell_name(record: Record) -> str:
    return f"{DS[record.s('dataset')]} · {MODEL[record.s('model')]}"


def validate_audit_counts(row: Record) -> None:
    """Verify arithmetic/denominators; intervals stay the computing owner's."""
    n = {key: row.i(key) for key in ("cases", "attempts", "valid", "wrong", "correct", "unavailable",
                                     "pairs", "agreements", "wrong_agreements")}
    if (any(v < 0 for v in n.values()) or n['valid'] + n['unavailable'] != n['attempts'] or
            n['wrong'] + n['correct'] != n['valid'] or not n['wrong_agreements'] <= n['agreements'] <= n['pairs']):
        raise ValueError(f"inconsistent audit counts at {row.location}")
    a, v, p, w, u, m = (n[k] for k in ('attempts', 'valid', 'pairs', 'wrong', 'unavailable', 'agreements'))
    for key, numerator, denominator in (
        ("wrong_per_attempt", w, a), ("wrong_among_valid", w, v), ("unavailable_rate", u, a),
        ("not_correct_per_attempt", w + u, a), ("agreement_rate", m, p),
        ("wrong_agreement_rate", n['wrong_agreements'], p), ("wrong_given_agreement", n['wrong_agreements'], m),
    ):
        observed = row.optional(key)
        implied = numerator / denominator if denominator else None
        if ((observed is None) != (implied is None) or
                (implied is not None and abs(observed - implied) > 1e-8)):
            raise ValueError(f"{key} does not match its denominator at {row.location}")