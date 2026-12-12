#!/usr/bin/env python3
"""Select C-ONE and C-AGREE exhibits from the analysis-owned v1 summary.

Run on a scored held-out run directory, not on pilot artifacts. This does not
calculate any estimates, intervals, decisions, or favorable assignments.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import platform

import matplotlib

from rate_profile import META, render


DATASET = {"GC": "German", "ACS": "ACS", "PD": "Pima"}
MODEL = {"LR": "Logit", "GBT": "GBT", "MLP": "MLP"}
DECISION = {"sufficient": "S", "insufficient": "I", "unresolved": "?"}
# Display the v1 protocol's declared audit guides. These do not classify rows;
# the decision label is always read from the reducer.
ONE_GUIDE, SIGNED_RISK_GUIDE = .90, .10


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    path.write_text(json.dumps(obj, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def key(row, fields):
    return tuple(row[k] for k in fields)


class Source:
    def __init__(self, lock, roster, summary, scored=None):
        self.summary = summary
        if not lock["fingerprint"] or lock["fingerprint"] != summary["fingerprint"]:
            raise ValueError("summary and held-out lock disagree")
        def fingerprint(obj):
            return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

        if lock["fingerprint"] != fingerprint(lock["identity"]):
            raise ValueError("held-out lock digest mismatch")
        if roster is not None and (roster["fingerprint"] != lock["fingerprint"] or
                                   lock["identity"]["roster_sha256"] != fingerprint(roster["cells"])):
            raise ValueError("expected terminal ledger digest does not match lock")
        grouped = defaultdict(dict)
        for task in lock["identity"]["tasks"]:
            cell = key(task, ("dataset", "model"))
            for row in task["cases"]:
                case = row["group_id"]
                if case in grouped[cell]:
                    raise ValueError(f"duplicate locked case {cell}/{case}")
                grouped[cell][case] = row["record_id"]
        self.cells = sorted(grouped, key=lambda k: (list(DATASET).index(k[0]), list(MODEL).index(k[1])))
        self.n = {k: len(v) for k, v in grouped.items()}
        self.nl = [k for k in self.cells if k[1] != "LR"]
        self.caps = lock["identity"]["caps"]
        self.repeat = lock["identity"]["repeat"]
        if len(self.caps) != 3:
            raise ValueError("C-ONE layout expects three locked coalition caps")
        # Independent scheduled counts for displayed arms from the frozen ledger.
        label_map = {f"test_{d}_{m}": (d, m) for d, m in grouped}
        self.scheduled = Counter()
        if roster is not None:
            for row in roster["cells"]:
                cell = label_map[row["panel"]]
                if row["case"] not in grouped[cell]:
                    raise ValueError(f"orphan scheduled key {cell}/{row['case']}")
                if row["disposition"] == "run":
                    cap = int(row["config"][1:]) if row["config"].startswith("Q") else 0
                    self.scheduled[(*cell, cap, row["method"])] += 1
        if scored is not None:
            counts = self.check_scored(scored, grouped)
            if roster is not None and counts != Counter({k: n for k, n in self.scheduled.items() if k[2] > 0}):
                raise ValueError("terminal schedule does not match scored trial keys")
            self.scheduled = counts
        if roster is None and scored is None:
            raise ValueError("need the expected terminal ledger or scored trial keys")
        self.paths = []
        self.indices = {}
        for array in ("one", "rates", "agreement"):
            fields = ("dataset", "model", "cap", "method")
            indexed = {key(row, fields): (i, row) for i, row in enumerate(summary[array])}
            if len(indexed) != len(summary[array]):
                raise ValueError(f"duplicate {array} keys")
            self.indices[array] = indexed
        primary = {(row["cap"], row["method"]) for row in summary["one"]}
        if len(primary) != 1:
            raise ValueError("ambiguous formal C-ONE cap/method")
        self.primary_cap, self.primary_method = primary.pop()
        if self.primary_cap not in self.caps:
            raise ValueError("formal C-ONE cap does not match the evaluated grid")
        expected = {(*cell, self.primary_cap, self.primary_method) for cell in self.cells}
        if set(self.indices["one"]) != expected:
            raise ValueError(f"wrong formal C-ONE cell set: {expected ^ self.indices['one'].keys()!r}")
        expected = {(*cell, self.primary_cap, self.primary_method) for cell in self.nl}
        if set(self.indices["agreement"]) != expected:
            raise ValueError(f"wrong C-AGREE cell set: {expected ^ self.indices['agreement'].keys()!r}")

    def check_scored(self, path, grouped):
        """Verify the full locked case/record roster on every v1 method/cap arm."""
        import pyarrow.parquet as pq

        expected = set()
        for cell in grouped:
            expected |= {(*cell, cap, method) for cap in self.caps for method in ("KERNEL", "LEV", "PERM")}
            if cell == ("GC", "GBT"):
                expected.add((*cell, 128, "K10"))
        ids = defaultdict(set)
        cols = ["dataset", "model", "cap", "method", "case", "record_id", "repeat", "lock_fingerprint"]
        for row in pq.read_table(path, columns=cols).to_pylist():
            arm, case, repeat = key(row, cols[:4]), row["case"], row["repeat"]
            if (arm not in expected or row["lock_fingerprint"] != self.summary["fingerprint"] or
                    grouped[arm[:2]].get(case) != row["record_id"] or
                    repeat not in (range(self.repeat) if arm[2] else (-1,))):
                raise ValueError(f"unexpected scored key: {arm}/{case}/{repeat}")
            unit = case, repeat
            if unit in ids[arm]:
                raise ValueError(f"duplicate scored key: {arm}/{case}/{repeat}")
            ids[arm].add(unit)
        counts = Counter({k: len(v) for k, v in ids.items()})
        for arm in expected:
            if counts[arm] != len(grouped[arm[:2]]) * (self.repeat if arm[2] else 1):
                raise ValueError(f"incomplete scored arm: {arm}")
        return counts

    def get(self, array, cell, cap=None):
        cap = self.primary_cap if cap is None else cap
        i, row = self.indices[array][(*cell, cap, self.primary_method)]
        return row, [array, i]

    def validate_repeat_support(self, cell, cap, support):
        n = self.n[cell]
        expected = self.scheduled[(*cell, cap, self.primary_method)]
        eligible, scheduled, attempted, valid = (support[k] for k in ("eligible", "scheduled", "attempted", "valid"))
        if eligible != n or scheduled != expected or not 0 <= valid <= attempted <= expected:
            raise ValueError(f"C-ONE support and lock disagree for {cell}, cap={cap}")
        # Completed reduction covers all scheduled terminal slots (including
        # failed/non-return cases). A lower count needs case-level group lineage;
        # do not use per-attempt support as if it were independent groups.
        if attempted != expected:
            raise ValueError(f"{cell}, cap={cap}: need attempted group count for incomplete terminal roster")
        return n


def load_source(run):
    """Accept either the integrated experiments directory or a replay staging directory."""
    dest = run / "results"
    lockpath = dest / "lock.json" if (dest / "lock.json").exists() else run / "lock.json"
    summary_path = dest / "summary.json"
    roster = run / "expected.json"
    scored = dest / "trials_scored.parquet"
    has_roster = roster.is_file()
    source = Source(read(lockpath), read(roster) if has_roster else None, read(summary_path),
                    None if has_roster else scored)
    source.paths = [lockpath, summary_path, roster if has_roster else scored]
    return source


def path_get(obj, path):
    for part in path:
        obj = obj[part]
    return obj


def figure_row(cell, support):
    d, m = cell
    return {"id": "/".join(cell), "group": d, "label": f"{DATASET[d]} {MODEL[m]}", "support": support}


def mark(cell, series, path, src, n, used, estimate_ci, note="", events=None):
    rate = path_get(src.summary, path)
    est, a, b, lo, hi = (rate[k] for k in ("estimate", "estimate_lo", "estimate_hi", "lo", "hi"))
    if (a is None) != (b is None) or (lo is None) != (hi is None):
        raise ValueError(f"one-sided endpoint not supported at {path!r}")
    if est is not None and a is not None and not a == b == est:
        raise ValueError(f"point given for a partially identified estimand at {path!r}")
    if rate["undefined"] and any(x is not None for x in (est, a, b, lo, hi)):
        raise ValueError(f"undefined rate has numerical estimate or bounds at {path!r}")
    out = {"row": "/".join(cell), "series": series, "source": path,
           "id": f"{'/'.join(cell)}/{series}", "slice": "held-out/" + "/".join(cell),
           "unit": "case group", "planned": n, "eligible": n, "attempted": n,
           "used": used, "events": events, "layer": "observed", "display": "main", "note": note,
           "method": "none", "uncertainty": "none", "value": est, "lo": None, "hi": None}
    if estimate_ci and lo is not None:
        out.update(uncertainty="ci", method=rate["interval"], lo=lo, hi=hi)
        if est is None and a is not None and a < b:
            out["identification"] = [a, b]
    elif est is None and a is not None:
        out.update(uncertainty="bound", method="identification bounds from unknown reference outcomes", lo=a, hi=b)
    if est is None:
        if out["lo"] is not None:
            out.update(value=out["lo"], interval_only=True)
        else:
            out.update(display="missing", note=note or "Estimate undefined or unavailable")
    return out


def one_shot(src):
    series = {"joint": {"style": "joint", "label": "Joint", "lane": 0},
              "signed": {"style": "signed", "label": "Signed set", "lane": -0.30},
              "vector": {"style": "vector", "label": "Vector", "lane": 0.30},
              "primary": {"style": "decision", "label": "Designated seed"}}
    rows = []
    for cell in src.cells:
        one, _ = src.get("one", cell)
        display_row = figure_row(cell, f"{src.n[cell]} {DECISION[one['decision']]}")
        high, _ = src.get("rates", cell, max(src.caps))
        high_support = high["support"]
        if high_support["saturated"] == high_support["scheduled"]:
            display_row["label"] += "†"
        rows.append(display_row)
    panels, support = [], []
    for cap in src.caps:
        panel = {"id": f"cap-{cap}", "title": f"{cap} masks\nAll repeats", "marks": [],
                 "series": ["joint", "signed", "vector"]}
        for cell in src.cells:
            row, path = src.get("rates", cell, cap)
            s = row["support"]
            n = src.validate_repeat_support(cell, cap, s)
            support.append({"dataset": cell[0], "model": cell[1], "cap": cap, "method": row["method"], **s})
            for series_key in panel["series"]:
                panel["marks"].append(mark(cell, series_key, [*path, series_key], src, n, n, False))
        panels.append(panel)
    primary = {"id": "primary", "title": f"{src.primary_cap} masks\nDecision", "marks": [],
               "series": ["primary"], "guide": ONE_GUIDE}
    for cell in src.cells:
        row, path = src.get("one", cell)
        n = src.n[cell]
        primary["marks"].append(mark(cell, "primary", [*path, "joint"], src, n, n, True,
                                     note=row["decision"], events=row["pass"]))
    return {"rows": rows, "panels": [*panels, primary], "series": series, "support_title": "n Rule",
            "legend": list(series), "left_pt": 114, "row_pitch_pt": 16, "xlabel": "One-shot pass rate (%)"}, support


def agreement(src):
    series = {"pairs": {"style": "joint", "label": "All pairs", "lane": -0.30},
              "ungated": {"style": "ungated", "label": "No gate", "lane": 0.30},
              "anchor": {"style": "decision", "label": "Designated pair"}}
    rows, panels, support = [], [], []
    for cell in src.nl:
        row, _ = src.get("agreement", cell)
        rows.append(figure_row(cell, f"{row['anchor']['agree']}/{src.n[cell]}"))
        support.append({"dataset": cell[0], "model": cell[1], "cap": row["cap"],
                        "method": row["method"], "anchor": row["anchor"], "support": row["support"],
                        **{k: row[k] for k in ("pair_total", "pair_valid", "pair_agree", "pair_unknown", "agree_groups")}})
    for field, title, ungated in (("q", "Agreement\ncoverage", None), ("w", "Agree\nand wrong", None),
                                  ("w_given_q", "Signed risk\nif agreeing", "ungated_signed"),
                                  ("joint_given_q", "Joint failure\nif agreeing", "ungated_joint")):
        panel = {"id": field, "title": title, "marks": [], "series": ["pairs"]}
        if ungated:
            panel["series"].append("ungated")
        if field == "w_given_q":
            panel.update(guide=SIGNED_RISK_GUIDE)
            panel["series"].append("anchor")
        for cell in src.nl:
            row, path = src.get("agreement", cell)
            n = src.n[cell]
            used = row["agree_groups"] if field.endswith("given_q") else n
            panel["marks"].append(mark(cell, "pairs", [*path, field], src, n, used, True))
            if ungated:
                panel["marks"].append(mark(cell, "ungated", [*path, ungated], src, n, n, False))
            if field == "w_given_q":
                a = row["anchor"]
                panel["marks"].append(mark(cell, "anchor", [*path, "anchor", "risk"], src, n, a["agree"], True,
                                           note=a["decision"], events=a["wrong"]))
        panels.append(panel)
    # Use a common, explicitly ticked risk scale only if it contains every
    # point, identification bound and interval; otherwise keep 0–100%.
    risks = panels[1:]
    largest = max([SIGNED_RISK_GUIDE, *(m[k] for p in risks for m in p["marks"]
                                      for k in ("value", "lo", "hi") if m[k] is not None)])
    if largest <= .25:
        for p in risks:
            p.update(limits=[-.015, .265], ticks=[0, .10, .20])
    return {"rows": rows, "panels": panels, "series": series, "support_title": "Anchor n/N",
            "legend": list(series), "left_pt": 114, "row_pitch_pt": 19, "xlabel": "Probability (%)"}, support


def expected(spec, src):
    """Rejoin summary rate objects independently of the post-layout artists."""
    n = len(spec["rows"])
    positions = {row["id"]: i for i, row in enumerate(spec["rows"])}
    panels = []
    for panel in spec["panels"]:
        lo_ax, hi_ax = panel.get("limits", [-.06, 1.06])
        axis = {"x": {"scale": "linear", "min": -.5, "max": n - .5, "unit": "row slot"},
                "y": {"scale": "linear", "min": lo_ax, "max": hi_ax, "unit": "proportion"}}
        marks = []
        for m in panel["marks"]:
            original = path_get(src.summary, m["source"])
            kind = m["uncertainty"]
            if kind == "ci":
                lo, hi = original["lo"], original["hi"]
            elif kind == "bound":
                lo, hi = original["estimate_lo"], original["estimate_hi"]
            else:
                lo = hi = None
            estimate = original["estimate"] if not m.get("interval_only") else lo
            marks.append({"id": m["id"], "x": positions[m["row"]] + spec["series"][m["series"]].get("lane", 0),
                          "y": estimate, "lo": lo, "hi": hi, **{k: m[k] for k in META}})
        panels.append({"id": panel["id"], "axis": axis, "marks": marks})
    return {"panels": panels}


def generate(run, out):
    src = load_source(run)
    audit = out / "provenance"
    audit.mkdir(parents=True, exist_ok=True)
    for stem, selector in (("one_shot", one_shot), ("agreement", agreement)):
        spec, support = selector(src)
        write(audit / f"{stem}-expected.json", expected(spec, src))
        write(audit / f"{stem}-input.json", spec)
        write(audit / f"{stem}-support.json", support)
        observed = render(spec, out / f"{stem}.pdf")
        write(audit / f"{stem}-observed.json", observed)
    write(audit / "rate-inputs.json", {"fingerprint": src.summary["fingerprint"],
          "inputs": {str(p.relative_to(run)): digest(p) for p in src.paths},
          "generators": {name: digest(Path(__file__).with_name(name)) for name in ("heldout_displays.py", "rate_profile.py")},
          "python": platform.python_version(), "matplotlib": matplotlib.__version__})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path, help="experiments directory with results/lock.json and scored results, or replay staging directory")
    p.add_argument("out", type=Path, help="exhibits plus provenance output directory")
    a = p.parse_args()
    generate(a.run, a.out)


if __name__ == "__main__":
    main()
