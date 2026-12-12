"""Read and cross-check the actual grok analysis output contract (not raw training)."""

from collections import Counter
import csv
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

from .clock_marks import FAILURE_TYPES, Event


PRODUCER_DISPOSITION = "irrecoverable_producer_failure"
EVENT_STATES = ("delayed", "quick_or_tie", "F_only", "G_before_F", "G_without_F", "neither",
                *(f"event_unknown_{kind}" for kind in FAILURE_TYPES))
ARMS = ("N", "M", "W", "B0", "BF")
NATIVE = ARMS[:3]


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def bool_field(text):
    if text not in {"True", "False"}:
        raise ValueError(f"expected True or False, got {text!r}")
    return text == "True"


def int_or_none(text):
    return None if text == "" else int(text)


def float_or_none(text):
    if text == "":
        return None
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(f"nonfinite analysis field {text!r}")
    return value


def same(actual, expected, where):
    if actual != expected:
        raise ValueError(f"{where}: got {actual!r}, expected {expected!r}")


@dataclass(frozen=True)
class Panel:
    name: str
    cfg: dict
    summary: dict
    by_id: dict
    src: str

    @property
    def n(self):
        return len(self.by_id)

    @property
    def horizon(self):
        return self.cfg["horizon"]

    @property
    def grid(self):
        return range(0, self.horizon + 1, self.cfg["cadence"])

    @property
    def population(self):
        r = next(iter(self.by_id.values()))
        return (f"modular addition p={self.cfg['prime']}, {r['n_train']} training and "
                f"{r['n_holdout']} held-out pairs per split, H={self.horizon} updates")

    def endpoint(self, block, arm, clock):
        row = self.by_id[block]
        raw = int_or_none(row[f"{arm}_{clock}"])
        cap = int_or_none(row[f"{arm}_{clock}cap"])
        failed = bool_field(row[f"{arm}_fail"])
        last = int_or_none(row[f"{arm}_last_scored"])
        cause = row.get(f"{arm}_failure_type", "")
        where = f"{self.name}/{block}/{arm}/{clock}"
        if failed and (cause not in FAILURE_TYPES or (last is not None and last >= self.horizon)):
            raise ValueError(f"{where}: failure requires a typed cause and incomplete follow-up")
        if not failed and cause:
            raise ValueError(f"{where}: completed arm carries a failure cause")
        if cause == "producer_failure":
            same(row["execution_disposition"], PRODUCER_DISPOSITION, where)
            same((raw, cap, last), (None, None, None), f"{where}: no scores from a terminal producer failure")
        if cause == "invalid_fork":
            if arm != "BF" or self.usable_fork(block):
                raise ValueError(f"{where}: invalid-fork cause without invalid BF attachment")
            fit = int_or_none(row["N_F"])
            g = int_or_none(row["N_G"])
            if fit not in self.grid or fit == self.horizon:
                raise ValueError(f"{where}: invalid attachment requires a pre-horizon fit checkpoint")
            same(last, fit, f"{where}: only the valid pre-attachment prefix is scored")
            expected = fit if clock == "F" else (g if g is not None and fit is not None and g <= fit else None)
            same(raw, expected, f"{where}: only prefix detections enter the endpoint")
        if raw is not None:
            if last is None or raw > last or raw not in self.grid:
                raise ValueError(f"{self.name}/{block}/{arm}/{clock}: impossible detection")
            event = Event("detected", raw)
        elif failed:
            same(row[f"{arm}_state"], f"event_unknown_{cause}", f"{where}: typed unknown event state")
            event = Event(cause)
        else:
            same(last, self.horizon, f"{self.name}/{block}/{arm}: complete last checkpoint")
            event = Event("censored")
        same(cap, event.capped(self.horizon), f"{self.name}/{block}/{arm}/{clock}: cap")
        return event

    def usable_fork(self, block):
        row = self.by_id[block]
        return not bool_field(row["fork_attach"]) or bool_field(row["fork_valid"])


def make_panel(name, root, plan, summary):
    s = summary["panels"][name]
    p = plan["panels"][name]
    cfg = dict(plan["defaults"]) | {k: v for k, v in p.items() if k != "block_ids"}
    same(cfg, s["config"], f"{name} config")
    roster = p.get("block_ids", plan["block_ids"])
    if not roster or len(set(roster)) != len(roster):
        raise ValueError(f"{name}: missing or duplicate block IDs")
    same(s["n_assigned"], len(roster), f"{name}: assigned count")
    same(s["n_analyzed"], len(roster), f"{name}: analyzed count")
    same(s["missing_block_ids"], [], f"{name}: outstanding block records")
    src = f"analysis/results/{name}_blocks.csv"
    by_id = {}
    with (root / src).open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            block = int(r["block"])
            same(r["panel"], name, "panel key")
            if block in by_id:
                raise ValueError(f"{name}: duplicate block {block}")
            by_id[block] = r
    same(set(roster), set(by_id), f"{name}: full assignment roster")
    out = Panel(name, cfg, s, {k: by_id[k] for k in sorted(roster)}, src)
    if cfg["cadence"] <= 0 or out.horizon <= 0 or out.horizon % cfg["cadence"]:
        raise ValueError(f"{name}: malformed evaluation grid")
    sizes = set()
    for block, r in out.by_id.items():
        for k in ("prime", "horizon", "cadence"):
            same(int(r[k]), cfg[k], f"{name}/{block}/{k}")
        sizes.add((int(r["n_train"]), int(r["n_holdout"])))
    train, holdout = next(iter(sizes))
    if len(sizes) != 1 or min(train, holdout) <= 0 or train + holdout != cfg["prime"]**2:
        raise ValueError(f"{name}: inconsistent ordered-pair denominators")
    producer_ids = sorted(b for b, r in by_id.items() if r["execution_disposition"] == PRODUCER_DISPOSITION)
    same(producer_ids, sorted(s["irrecoverable_producer_failures"]), f"{name}: terminal producer failures")
    if "BF" in cfg["arms"]:
        invalid_ids = sorted(b for b in by_id if not out.usable_fork(b))
        same(invalid_ids, sorted(s["invalid_fork_blocks"]), f"{name}: invalid fork attachments")
    for arm in cfg["arms"]:
        states = Counter(r[f"{arm}_state"] for r in by_id.values())
        if states.keys() - set(EVENT_STATES):
            raise ValueError(f"{name}/{arm}: unrecognized joint event states")
        same(dict(states), s["event_states"][arm], f"{name}/{arm}: joint event states")
        for clock in ("F", "G"):
            n = sum(out.endpoint(b, arm, clock).state == "detected" for b in by_id)
            same(n, s["event_detections"][arm][clock], f"{name}/{arm}/{clock}: observed count")
    return out


class Snapshot:
    def __init__(self, root):
        self.root = root
        self.inputs = {}
        plan_path = self.input("analysis/plans/confirmation.json")
        self.plan = load_json(plan_path)
        self.summary = load_json(self.input("analysis/results/summary.json"))
        same(self.plan["phase"], "confirmation", "plan phase")
        same(self.plan["locked"], True, "plan lock")
        same(self.summary["phase"], "confirmation", "analysis phase")
        self.plan_sha = self.inputs["analysis/plans/confirmation.json"]
        self.summary_sha = self.inputs["analysis/results/summary.json"]
        same(self.summary["plan_sha256"], self.plan_sha, "analysis plan hash")
        self.ledger_path = self.input("analysis/results/contrast_display.json")
        self.ledger = load_json(self.ledger_path)
        same(self.ledger["snapshot"], self.summary_sha, "table summary hash")
        same(self.ledger["plan_sha256"], self.plan_sha, "table plan hash")
        for r in self.ledger["rows"]:
            result = self.summary
            for k in r["source_key"].split("."):
                result = result[k]
            same((r["estimate"], r["lower"], r["upper"], r["n_assigned"], r["n_observed"]),
                 (result["mean"], *result["e_ci"], result["n"], result["n_known"]), r["key"])
        self.primary = self.panel("primary")
        self.coverage = self.panel("coverage")
        same({*ARMS} - set(self.primary.cfg["arms"]), set(), "primary-arm completeness")
        meta = self.summary["coverage_common_support"]
        same(meta["panel_keys"], [self.primary.name, self.coverage.name], "coverage order")
        same(meta["block_ids"], sorted(self.primary.by_id.keys() & self.coverage.by_id.keys()),
             "coverage common block IDs")

    def input(self, rel):
        path = self.root / Path(rel)
        self.inputs[rel] = sha(path)
        return path

    def panel(self, name):
        out = make_panel(name, self.root, self.plan, self.summary)
        self.input(out.src)
        return out
