"""Strict reader for experiment-owned full-run summaries in repro/OUTPUTS.md."""
from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

DATASETS = ("german", "acs", "pima")
MODELS = ("forest", "mlp")
METHODS = ("kernel", "leverage", "permutation")
METHOD_SHORT = dict(kernel="Kernel", leverage="Leverage", permutation="Perm.")
MODEL_SHORT = dict(forest="RF", mlp="MLP")
FILES = (
    "models", "summary", "diagnostics", "timing", "gap_strata", "gap_gate",
    "background", "averaging", "contrasts", "matched_release", "vector_pairs",
    "operating_calibration", "operating_calibration_overview",
)


def integer(row, field):
    # Some integer columns also have empty exact-timing entries and are
    # serialized by pandas as floats. Never truncate a non-integral value.
    value = float(row[field])
    if not value.is_integer():
        raise ValueError(f"not an integer: {field}={row[field]!r}")
    return int(value)


def number(row, field):
    text = row[field]
    if text == "":
        return None
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(f"not finite: {field}={text!r}")
    return value


def index(rows, *fields):
    output = {}
    for row in rows:
        key = tuple(integer(row, name) if name.startswith("cap_") else row[name] for name in fields)
        if key in output:
            raise ValueError(f"duplicate {fields} key {key}")
        output[key] = row
    return output


def config_key(row):
    return row["dataset"], row["model"], row["method"], integer(row, "cap_rows")


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Results:
    def __init__(self, root: Path):
        self.tables = {}
        self.inputs = {}
        for name in FILES:
            path = root / f"{name}.csv"
            with path.open(newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            if not rows or any(None in row or None in row.values() for row in rows):
                raise ValueError(f"empty or malformed table: {path}")
            self.tables[name] = rows
            self.inputs[path.name] = sha256(path)
        resource_path = root / "resource-summary.json"
        self.meta = json.loads(resource_path.read_text())
        self.inputs[resource_path.name] = sha256(resource_path)
        self.models = index(self.tables["models"], "dataset", "model")
        cells = set(itertools.product(DATASETS, MODELS))
        if set(self.models) != cells or self.meta["cells"] != len(cells):
            raise ValueError("expected six full dataset × model cells")
        if any(row['pilot'].lower() != 'false' for row in self.models.values()):
            raise ValueError("a pilot cell cannot be rendered")
        if sum(integer(r, "n_audit") for r in self.models.values()) != self.meta["audit_rows"]:
            raise ValueError("case counts disagree between models and resource summary")
        self.summary = index(self.tables["summary"], "dataset", "model", "method", "cap_rows", "metric")
        self.cfgs = {k[:4] for k in self.summary}
        self.diagnostics = index(self.tables["diagnostics"], "dataset", "model", "method", "cap_rows")
        self.timing = index((r for r in self.tables["timing"] if r["method"] != "exact_reference"),
                            "dataset", "model", "method", "cap_rows")
        self.exact_timing = index((r for r in self.tables["timing"] if r["method"] == "exact_reference"),
                                  "dataset", "model")
        self.caps = {d: sorted({k[3] for k in self.cfgs if k[0] == d}) for d in DATASETS}
        expected = {(d, model, method, cap) for d, model in cells for method in METHODS for cap in self.caps[d]}
        if (expected != self.cfgs or expected != set(self.diagnostics) or expected != set(self.timing)
                or cells != set(self.exact_timing) or not all(self.caps.values())):
            raise ValueError("missing capped configurations or exact timing cells")
        self.operating = index(self.tables["operating_calibration"], "dataset", "model", "method", "cap_rows")
        if set(self.operating) != self.cfgs:
            raise ValueError("operating calibration must cover the same configuration grid as summary.csv")
        self.operating_overview = index(self.tables["operating_calibration_overview"], "path_pairs_nominal")
        self.methods = {}
        for key in self.cfgs:
            ds, model, method, cap = key
            j = self.metric(key, "joint")
            c = self.operating[key]
            if (number(c, "estimate"), number(c, "bootstrap_lo"), number(c, "bootstrap_hi"), c["bootstrap_rule"],
                integer(c, "path_pairs_nominal"), integer(c, "cases"), integer(c, "repeats")) != (
                number(j, "estimate"), number(j, "lo"), number(j, "hi"), j["target_95_rule"],
                integer(j, "path_pairs_nominal"), integer(j, "cases"), integer(j, "repeats")
            ):
                raise ValueError(f"calibration does not match the primary estimate and bootstrap: {key}")
            title = j["method_label"]
            if method in self.methods and self.methods[method] != title:
                raise ValueError(f"inconsistent method label: {method}")
            self.methods[method] = title
            n, repeats = integer(j, "cases"), integer(j, "repeats")
            if n != integer(self.models[ds, model], "n_audit") or repeats != self.meta["solver_repeats"]:
                raise ValueError(f"configuration does not match full-run sample sizes: {key}")
            pairs = repeats * (repeats - 1) // 2
            den = integer(j, "pair_n")
            agrees = integer(j, "agree_n")
            wrong = integer(j, "wrong_agreement_n")
            if den != n * pairs or integer(j, "pairs_per_case") != pairs or not 0 <= wrong <= agrees <= den:
                raise ValueError(f"inconsistent signed-pair counts: {key}")
            for metric, numerator, denominator in (
                ("signed_repeat_agreement", agrees, den),
                ("wrong_given_agreement", wrong, agrees),
            ):
                r = self.metric(key, metric)
                measured = number(r, "estimate")
                if (integer(r, "wrong_agreement_n"), integer(r, "agree_n"), integer(r, "pair_n")) != (wrong, agrees, den):
                    raise ValueError(f"counts disagree with joint row: {key}/{metric}")
                if denominator == 0:
                    if measured is not None:
                        raise ValueError(f"nonempty conditional estimate with no agreements: {key}")
                elif measured is None or not math.isclose(measured, numerator / denominator, abs_tol=5e-10):
                    raise ValueError(f"estimate does not match counts: {key}/{metric}")
            charged = integer(j, "b_size") * (integer(j, "cap_interior") + 1) + 1
            unique_max = integer(self.diagnostics[key], "unique_rows_max")
            if charged != cap or not 0 < unique_max <= charged:
                raise ValueError(f"inconsistent charged/unique row count: {key}")

    def metric(self, key, metric):
        try:
            return self.summary[(*key, metric)]
        except KeyError as exc:
            raise ValueError(f"missing summary metric {(*key, metric)}") from exc

    def dataset_label(self, ds):
        return self.models[ds, MODELS[0]]["dataset_label"]

    def model_label(self, model):
        return self.models[DATASETS[0], model]["model_label"]

    def by_config(self, ds, model, caps=None):
        for cap, method in itertools.product(self.caps[ds] if caps is None else caps, METHODS):
            yield ds, model, method, cap
