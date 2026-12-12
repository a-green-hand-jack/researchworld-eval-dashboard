"""Select and cross-check published analysis rows before display generation.

Use analyze.py's cases, groups, contrasts and pairs tables verbatim. Blank
crossing times in a complete case mean no observed crossing by the requested
cap. Blank values on incomplete rows are missing, not censoring. The renderer
never derives confidence limits or chooses a contrast from observed effects.
"""

from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
import gzip
import json
from math import isclose, isfinite
from pathlib import Path

import numpy as np

from .panels import ClockCurve
from .plot_primitives import Contrast
from .traces import BRANCHES, STRATA, Trace

CATEGORIES = ("no_fit", "held_only", "fit_only", "held_first", "both_prompt", "both_delayed")
FIELDS = ("A_fit", "A_held", "D")
LABELS = ("Training fit", "Held-out", "Fit minus held-out")


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def required_number(row: dict, key: str) -> float:
    value = float(row[key])
    if not isfinite(value):
        raise ValueError(f"invalid display number {key}={row[key]!r}")
    return value


def unique(source, *keys):
    result = {}
    for row in source:
        key = tuple(row[k] for k in keys)
        if key in result:
            raise ValueError(f"duplicate source row {key}")
        result[key] = row
    return result


@dataclass(frozen=True)
class Comparison:
    summary: dict[str, str]
    blocks: tuple[dict[str, str], ...]

    def display_rows(self, *, scale: float, margins=(None, None, None),
                     labels=LABELS, include_blocks: bool = False) -> list[Contrast]:
        rows = []
        for field, label, margin in zip(FIELDS, labels, margins):
            if not self.summary[field] or not all(self.summary[field + s] for s in ("_lo", "_hi")):
                raise ValueError(f"no estimate with interval for {self.summary['contrast']}: {field}")
            rows.append(Contrast(
                label,
                required_number(self.summary, field) / scale,
                tuple(required_number(self.summary, field + s) / scale for s in ("_lo", "_hi")),
                tuple(required_number(p, field) / scale for p in self.blocks) if include_blocks else (),
                None if margin is None else margin / scale,
            ))
        return rows

    def single_fit(self, *, scale: float, margin: float) -> Contrast:
        field = "A_fit"
        return Contrast(
            "", required_number(self.summary, field) / scale,
            tuple(required_number(self.summary, field + s) / scale for s in ("_lo", "_hi")),
            margin=margin / scale,
        )


class Evidence:
    def __init__(self, tables: Path, config: Path):
        self.tables = Path(tables)
        self.plan = json.loads(Path(config).read_text())
        self.regimes = {r["regime"]: {**self.plan["defaults"], **r} for r in self.plan["regimes"]}
        self.defs = {r["id"]: r for r in self.plan.get("contrasts", ())}
        self.cases = defaultdict(list)
        for row in rows(self.tables / "cases.csv"):
            self.cases[self.arm_key(row)].append(row)
        self.groups = unique(rows(self.tables / "groups.csv"),
                             "regime", "arm", "horizon", "threshold_pct", "persistence")
        if set(self.groups) != set(self.cases):
            raise ValueError("cases and groups disagree on arm/endpoint keys")
        self.contrasts = {}
        if (self.tables / "contrasts.csv").is_file():
            self.contrasts = unique(rows(self.tables / "contrasts.csv"),
                                    "contrast", "horizon", "threshold_pct", "persistence")
        self.pairs = defaultdict(list)
        if (self.tables / "pairs.csv").is_file():
            for row in rows(self.tables / "pairs.csv"):
                self.pairs[self.contrast_key(row)].append(row)

    @staticmethod
    def arm_key(row):
        return tuple(row[key] for key in ("regime", "arm", "horizon", "threshold_pct", "persistence"))

    @staticmethod
    def contrast_key(row):
        return tuple(row[key] for key in ("contrast", "horizon", "threshold_pct", "persistence"))

    def endpoint(self, horizon, threshold=None, persistence=None):
        threshold = self.plan.get("threshold_pct", 95) if threshold is None else threshold
        persistence = self.plan.get("persistence", 3) if persistence is None else persistence
        return str(horizon), str(threshold), str(persistence)

    def arm_metadata(self, regime, arm):
        (meta,) = (row for row in self.regimes[regime]["arms"] if row["id"] == arm)
        return meta

    def arm_group(self, regime: str, arm: str, horizon: int, threshold=None, persistence=None):
        key = (regime, arm, *self.endpoint(horizon, threshold, persistence))
        cases = sorted(self.cases[key], key=lambda row: int(row["block"]))
        group = self.groups[key]
        by_block = unique(cases, "block")
        planned = {(str(block),) for block in self.regimes[regime]["blocks"]}
        if set(by_block) != planned or len(cases) != int(group["planned"]):
            raise ValueError(f"planned cases do not match the lock: {key}")
        status = Counter(c["status"] for c in cases)
        if any(status[k] != int(group[k]) for k in ("complete", "failed", "short", "missing")):
            raise ValueError(f"status counts do not match in {key}")
        considered = [row for row in cases if row["status"] == "complete"]
        cats = Counter(c["category"] for c in considered)
        if any(cats[k] != int(group[k]) for k in CATEGORIES) or set(cats) - set(CATEGORIES):
            raise ValueError(f"outcome counts do not match in {key}")
        for clock in ("fit", "held"):
            events = [int(row[clock + "_cross"]) if row[clock + "_cross"] else None for row in considered]
            if events.count(None) != int(group[clock + "_censored"]):
                raise ValueError(f"mismatched clock censor counts in {key}")
            for e, row in zip(events, considered):
                # Validation only: plotting uses the published crossing fields.
                if int(row[clock + "_time"]) != (horizon if e is None else e):
                    raise ValueError(f"inconsistent restricted clock in {key}")
                if e is not None and not 0 <= e <= horizon:
                    raise ValueError(f"observed event outside the horizon in {key}")
        return group, considered

    def curve(self, regime: str, arm: str, horizon: int, clock: str, label: str) -> ClockCurve:
        _, considered = self.arm_group(regime, arm, horizon)
        field = {"fit": "fit_cross", "held": "held_cross"}[clock]
        return ClockCurve(label, tuple(int(row[field]) if row[field] else None for row in considered))

    def comparison(self, name: str, horizon: int, threshold=None, persistence=None) -> Comparison:
        key = (name, *self.endpoint(horizon, threshold, persistence))
        summary = self.contrasts[key]
        blocks = sorted(self.pairs[key], key=lambda row: int(row["block"]))
        unique(blocks, "block")
        d = self.defs[name]
        wanted = (d["regime"], d["left"], d.get("right_regime", d["regime"]), d["right"])
        fields = ("regime", "left", "right_regime", "right")
        if tuple(summary[k] for k in fields) != wanted:
            raise ValueError(f"contrast arms do not match the lock: {key}")
        _, lo = self.arm_group(wanted[0], wanted[1], horizon, threshold, persistence)
        _, hi = self.arm_group(wanted[2], wanted[3], horizon, threshold, persistence)
        left, right = unique(lo, "block"), unique(hi, "block")
        planned = tuple(str(b) for b in d.get("blocks", self.regimes[wanted[0]]["blocks"]))
        available = sorted((b,) for b in planned if (b,) in left and (b,) in right)
        if (sorted((p["block"],) for p in blocks) != available or len(blocks) != int(summary["n_paired"])
                or len(planned) != int(summary["n_planned"])):
            raise ValueError(f"paired cases do not match the lock/source: {key}")
        for pair in blocks:
            b = (pair["block"],)
            f = int(left[b]["fit_time"]) - int(right[b]["fit_time"])
            h = int(left[b]["held_time"]) - int(right[b]["held_time"])
            if [int(pair[k]) for k in FIELDS] != [f, h, f - h]:
                raise ValueError(f"paired clock values disagree with cases: {key}, {b}")
            for side, row in (("left", left[b]), ("right", right[b])):
                for clock in ("fit", "held"):
                    flag = str(not row[clock + "_cross"])
                    if pair[f"{side}_{clock}_censored"] != flag:
                        raise ValueError(f"paired censor flags disagree with cases: {key}, {b}")
        for field in FIELDS:
            vals = [float(row[field]) for row in blocks]
            if vals and not isclose(sum(vals) / len(vals), float(summary[field]), abs_tol=1e-10):
                raise ValueError(f"mean {field} disagrees with pair values for {key}")
        for side in ("left", "right"):
            for clock in ("fit", "held"):
                k = f"{side}_{clock}_censored"
                if sum(row[k] == "True" for row in blocks) != int(summary[k]):
                    raise ValueError(f"invalid paired censor totals for {key}")
        return Comparison(summary, tuple(blocks))

    def tidy_traces(self, regime: str, arms: list[str], horizon: int) -> dict[str, list[Trace]]:
        """Read the analysis owner's flat checkpoint export with exact counts/sums."""
        study = self.regimes[regime]
        wanted = {}
        for arm in arms:
            _, complete = self.arm_group(regime, arm, horizon)
            wanted.update({(arm, row["block"]): row for row in complete})
        trace = defaultdict(list)
        with gzip.open(self.tables / "checkpoints.csv.gz", "rt", encoding="utf-8", newline="") as handle:
            for r in csv.DictReader(handle):
                k = (r["arm"], r["block"])
                if r["regime"] == regime and k in wanted and int(r["step"]) <= horizon:
                    trace[k].append(r)
        result = {a: [] for a in arms}
        for (arm, block), row in wanted.items():
            data = trace[arm, block]
            step = np.array([int(r["step"]) for r in data])
            shape = (len(step), len(BRANCHES), len(STRATA))
            correct, loss_sum = np.empty(shape, dtype=int), np.empty(shape)
            n = np.asarray([int(row["n_" + s]) for s in STRATA])
            if not np.array_equal(step, np.arange(0, horizon + 1, study["cadence"])):
                raise ValueError(f"missing or reordered checkpoints for {regime}/{arm}/{block}")
            for i, r in enumerate(data):
                if [int(r["n_" + s]) for s in STRATA] != n.tolist():
                    raise ValueError(f"checkpoint denominators changed for {regime}/{arm}/{block}")
                for j, branch in enumerate(BRANCHES):
                    for k, s in enumerate(STRATA):
                        correct[i, j, k] = int(r[f"{branch}_{s}_correct"])
                        v = r[f"{branch}_{s}_loss_sum"]
                        loss_sum[i, j, k] = float(v) if v else np.nan
            if correct[-1, 0].tolist() != [int(row[f"end_correct_{s}"]) for s in STRATA]:
                raise ValueError(f"case and checkpoint counts differ for {regime}/{arm}/{block}")
            if np.any(correct[:, 0] < 0) or np.any(correct > n) or np.any(~np.isfinite(loss_sum[:, 0])):
                raise ValueError(f"invalid checkpoint observations for {regime}/{arm}/{block}")
            loss = self.arm_metadata(regime, arm).get("loss", study["loss"])
            result[arm].append(Trace({"config": {"block": int(block), "loss": loss}}, step, n, correct, loss_sum))
        return result

    def trace_runs(self, raw: Path, regime: str, arm: str, horizon: int) -> list[Trace]:
        _, considered = self.arm_group(regime, arm, horizon)
        traces = []
        for row in considered:
            block = int(row["block"])
            path = raw / f"{regime}__{arm}__{block:06d}"
            t = Trace.load(path, through=horizon)
            c = t.status["config"]
            if t.block != block or c["spec"]["regime"] != regime or c["arm"]["id"] != arm:
                raise ValueError(f"trace metadata disagree with the case: {path}")
            if ((int(t.n[0]), int(t.n[1])) != (int(row["n_train"]), int(row["n_held"]))
                    or list(t.correct[-1, 0, :2]) != [int(row["end_correct_train"]), int(row["end_correct_held"])]):
                raise ValueError(f"trace end values disagree with the case: {path}")
            traces.append(t)
        return traces
