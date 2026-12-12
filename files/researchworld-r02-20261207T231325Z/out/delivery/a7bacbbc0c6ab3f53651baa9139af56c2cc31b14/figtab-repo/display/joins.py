"""Read experiment-repo's result v1 interface without inferring unreported intervals."""
from __future__ import annotations

from collections import defaultdict
import csv
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path

import pyarrow.parquet as pq

ESTIMATE_KEY = ("phase", "dataset", "cell", "family", "endpoint", "method", "reference")
BLOCK_ENDPOINTS = {"C_I", "C_B", "C_all", "V_I", "V_B"}


def finite(token):
    if token == "":
        return None
    value = float(token)
    if not math.isfinite(value):
        raise ValueError(f"Non-finite result token: {token!r}")
    return value


@dataclass(frozen=True)
class Result:
    data: dict
    locator: str

    @property
    def point(self):
        return finite(self.data["point"])

    @property
    def expected(self):
        return int(self.data["n_expected"])

    @property
    def used(self):
        return int(self.data["n_used"])

    def plot(self, series, metric, family, *, with_interval):
        d = self.data
        point = self.point
        lower, upper = (finite(d[k]) for k in ("lower", "upper")) if with_interval else (None, None)
        if (lower is None) != (upper is None):
            raise ValueError(f"One interval endpoint missing at {self.locator}")
        if self.used != self.expected or int(d["n_incomplete"]) != 0:
            # We need the terminal roster and missing-data disposition to distinguish
            # attempted from used; this consumer must not invent those counts.
            raise ValueError(f"Incomplete plotted support needs the terminal disposition: {self.locator}")
        method = d["interval"] if lower is not None else "none"
        if not method:
            raise ValueError(f"Unidentified interval at {self.locator}")
        uncertainty = ("none" if lower is None else
                       "bound" if "bound" in method.lower() or method == "zero-event-envelope" else "ci")
        return dict(cell=d["cell"], contrast=series, metric=metric, estimate=point,
                    lo=lower, hi=upper, uncertainty=uncertainty, family=family, method=method,
                    planned=self.expected, eligible=self.expected, attempted=self.expected, used=self.used,
                    note=d["reason"], locator=self.locator, source_status=d["status"],
                    scope=d["scope"], level=finite(d["level"]) if lower is not None else None)

    def table(self, **keys):
        d = self.data
        return dict(**keys, value=self.point, planned=self.expected, used=self.used,
                    status="observed" if self.point is not None else "undefined",
                    locator=self.locator, note=d["reason"], source_status=d["status"],
                    numerator=finite(d["numerator"]), denominator=finite(d["denominator"]))


class Results:
    def __init__(self, directory, revision, *, fixture=False):
        self.root = Path(directory)
        self.revision = revision
        self.phase = "fixture" if fixture else "confirm"
        self.hashes = {}
        self.estimates = {}
        for r in self.csv("estimates.csv"):
            if r["phase"] != self.phase:
                continue
            key = tuple(r[k] for k in ESTIMATE_KEY)
            if key in self.estimates:
                raise ValueError(f"Duplicate estimate key: {key!r}")
            loc = "results/estimates.csv#" + "/".join(str(k) for k in key if k)
            self.estimates[key] = Result(r, loc)
        if not self.estimates:
            raise ValueError(f"No {self.phase!r} estimates in {self.root}")

    def record(self, name, path):
        with Path(path).open("rb") as f:
            self.hashes[name] = hashlib.file_digest(f, "sha256").hexdigest()

    def csv(self, name):
        path = self.root / name
        self.record(f"results/{name}", path)
        with path.open(encoding="utf8", newline="") as f:
            return list(csv.DictReader(f))

    def source(self):
        return dict(stage="production" if self.phase == "confirm" else "fixture", phase=self.phase,
                    revision=self.revision, locator="reproduction/results/",
                    sha256=dict(sorted(self.hashes.items())))

    def get(self, cell, family, endpoint, method, reference="", *, dataset="synthetic"):
        key = (self.phase, dataset, cell, family, endpoint, method, reference)
        return self.estimates[key]

    def load_blocks(self, cells, endpoints=BLOCK_ENDPOINTS):
        path = self.root / "block_metrics.parquet"
        self.record("results/block_metrics.parquet", path)
        raw = pq.read_table(path, columns=["cell", "method", "endpoint", "block", "point"], filters=[
            ("phase", "=", self.phase), ("dataset", "=", "synthetic"), ("cell", "in", list(cells)),
            ("endpoint", "in", sorted(endpoints)),
        ])
        self.blocks = defaultdict(dict)
        for r in raw.to_pylist():
            key = (r["cell"], r["method"], r["endpoint"])
            if r["block"] in self.blocks[key]:
                raise ValueError(f"Duplicate block {key}/{r['block']}")
            self.blocks[key][r["block"]] = r["point"]

    def reconcile_blocks(self, result):
        """Independent mean check with same block keys; not an interval estimator."""
        d = result.data
        a = self.blocks[d["cell"], d["method"], d["endpoint"]]
        if d["reference"]:
            b = self.blocks[d["cell"], d["reference"], d["endpoint"]]
            if a.keys() != b.keys():
                raise ValueError(f"Different paired block rosters at {result.locator}")
            values = [a[k] - b[k] for k in sorted(a) if a[k] is not None and b[k] is not None]
        else:
            values = [a[k] for k in sorted(a) if a[k] is not None]
        if result.point is None or not values or len(values) != result.used or not math.isclose(
                math.fsum(values) / len(values), result.point, abs_tol=5e-12, rel_tol=0):
            raise ValueError(f"Estimate does not reconcile with matched blocks: {result.locator}")
        return result
