#!/usr/bin/env python3
"""Format analysis-owned held-out contrasts, exposure and measured work."""
import argparse
import json
import math
from pathlib import Path

from heldout_displays import DATASET, MODEL, digest, key, load_source, write
from keyed_table import FIELDS, render, write_cells
from setup_table import ORACLE


ARM = ("dataset", "model", "cap", "method")
ALGORITHM = {"KERNEL": "Kernel", "LEV": "Leverage", "PERM": "Perm.", "K10": "Kernel K10"}
METRICS = ("joint", "signed", "vector")
RADIUS_SOURCE = "radius_sensitivity.json"
GAP_RULE = {"supports_practical_gap": "Yes", "rules_out_practical_gap": "No", "unresolved": "?"}
ANCHOR_RULE = {"supports_low_risk": "Low risk", "refutes_low_risk": "Above 10%", "unresolved": "Unresolved"}


def fit(cell):
    return f"{DATASET[cell[0]]} {MODEL[cell[1]]}"


def indexed(summary, array, fields):
    rows = summary[array]
    mappings = {key(row, fields): (row, (array, i)) for i, row in enumerate(rows)}
    if len(rows) != len(mappings):
        raise ValueError(f"duplicate key in {array}/{fields}")
    return mappings


class Table:
    def __init__(self, name, columns):
        self.spec = {"id": name, "columns": [{"label": label, "align": align} for label, align in columns],
                     "rows": [], "fields": {}}
        self.name = name
        self.cells = {}
        self.lineage = {}
        self.annotations = {}

    def row(self, rid, group, cells):
        self.spec["rows"].append({"id": rid, "group": group, "cells": cells})

    def add(self, rid, field, value, path, used, planned, unit, digits, scale=1, status="undefined", source=None):
        if any(type(x) is not int for x in (used, planned)) or not 0 <= used <= planned:
            raise ValueError(f"invalid support {self.name}/{rid}/{field}: {used}/{planned}")
        schema = {"unit": unit, "digits": digits}
        if self.spec["fields"].setdefault(field, schema) != schema:
            raise ValueError(f"inconsistent schema {self.name}/{field}")
        k = self.name, rid, field
        if k in self.cells:
            raise ValueError(f"duplicate table cell {k}")
        self.cells[k] = dict(zip(FIELDS, (*k, unit, "observed" if value is not None else status,
                                         "" if value is None else str(value * scale), str(used), str(planned))))
        self.lineage[f"{rid}:{field}"] = {"json_path": path, "scale": scale}
        if source is not None:
            self.lineage[f"{rid}:{field}"]["source"] = source
        return "{" + field + "}"

    def annotate(self, rid, field, path, source, value, label):
        self.annotations[f"{rid}:{field}"] = {"json_path": path, "source": source, "value": value, "label": label}
        return label

    def count(self, rid, name, row, field, path, planned, unit="case group"):
        return self.add(rid, name, row[field], (*path, field), planned, planned, unit, 0)

    def endpoint(self, rid, name, row, path, planned, unit="percentage points", used=None):
        used = row["n"] if used is None else used
        tokens = {}
        parts = ("estimate_lo", "estimate_hi", "lo", "hi") if row["bounded"] else ("estimate", "lo", "hi")
        for tag in parts:
            tokens[tag] = self.add(rid, name + "_" + tag, row[tag], (*path, tag), used, planned, unit, 1, 100)
        est = (f"[{tokens['estimate_lo']},{tokens['estimate_hi']}]" if row["bounded"] else tokens["estimate"])
        return {"format": f"{est} [{tokens['lo']}, {tokens['hi']}]", "collapse_missing": True}

    def cost(self, rid, row, path, planned, field, stat="median", prefix="", digits=None):
        value = row["cost"][field]
        seconds = field in ("wall_s", "cpu_s")
        scale, unit = (1000, "ms") if seconds else (1, field)
        return self.add(rid, f"{prefix}{field}_{stat}", value[stat], (*path, "cost", field, stat),
                        value["n"], planned, unit, (2 if seconds else 0) if digits is None else digits,
                        scale, status="ineligible" if field in ("charged", "unique") else "undefined")

    def export(self, out):
        tex, sidecars = render(self.spec, self.cells)
        (out / f"{self.name}.tex").write_text(tex, encoding="utf-8")
        dest = out / "provenance" / self.name
        dest.mkdir(parents=True, exist_ok=True)
        write(dest / "layout.json", self.spec)
        write(dest / "lineage.json", self.lineage)
        if self.annotations:
            write(dest / "annotations.json", self.annotations)
        for digits, (unrounded, formatted) in sidecars.items():
            write_cells(dest / f"unrounded-{digits}.csv", unrounded, FIELDS)
            write_cells(dest / f"formatted-{digits}.csv", formatted, (*FIELDS, "tex_token"))


def arm_indices(src):
    rates = indexed(src.summary, "rates", ARM)
    delta = indexed(src.summary, "method_delta", ARM)
    if set(delta) != {k for k in rates if k[-1] != src.primary_method} or set(rates) != {k for k in src.scheduled if k[2]}:
        raise ValueError("paired method/rate summaries disagree with the frozen arms")
    for arm, (r, _) in rates.items():
        n, s = src.n[arm[:2]], r["support"]
        if (s["eligible"] != n or s["scheduled"] != src.scheduled[arm] or
                not 0 <= s["valid_known"] <= s["valid"] <= s["attempted"] <= s["scheduled"] or
                not 0 <= s["known_groups"] <= n):
            raise ValueError(f"wrong scored exposure for {arm}")
        if arm in delta:
            contrast, _ = delta[arm]
            kernel = rates[(*arm[:3], src.primary_method)][0]
            if (contrast["support_method"] != s or contrast["support_kernel"] != kernel["support"] or
                    contrast["reference"] != src.primary_method):
                raise ValueError(f"wrong paired exposure for {arm}")
    return rates, delta


def methods(src, rates, delta):
    t = Table("method_cost", [("Panel", "l"), ("Estimator", "l"), ("Joint diff. (pp)", "r"),
                              ("Masks", "r"), ("Rows", "r"), ("CPU (ms)", "r"), ("Wall (ms)", "r")])
    cap = src.primary_cap
    for cell in src.nl:
        for j, m in enumerate((src.primary_method, "LEV", "PERM")):
            arm = (*cell, cap, m)
            row, path = rates[arm]
            n, scheduled = src.n[cell], row["support"]["scheduled"]
            rid = "/".join(map(str, arm))
            point = "Reference"
            if m != src.primary_method:
                paired, loc = delta[arm]
                point = t.endpoint(rid, "joint", paired["joint"], (*loc, "joint"), n)
            work = [t.cost(rid, row, path, scheduled, field)
                    for field in ("charged", "model_rows", "cpu_s", "wall_s")]
            t.row(rid, "/".join(cell), [fit(cell) if j == 0 else "", ALGORITHM[m], point, *work])
    return t


def native(src):
    t = Table("native_cost", [("Panel", "l"), ("Exact route", "l"), ("Valid/tries", "r"), ("Rows", "r"),
                             ("Wall (ms)", "r"), ("p95 (ms)", "r")])
    mapping = indexed(src.summary, "native", ARM)
    if {(*c, 0, "EXACT") for c in src.cells} != {a for a in mapping if a[-1] == "EXACT"}:
        raise ValueError("need one main exact reference for every fitted model")
    for arm, (r, loc) in mapping.items():
        n = src.n[arm[:2]]
        if arm[2] or not 0 <= r["valid"] <= r["attempted"] <= r["scheduled"] == r["eligible"] == n:
            raise ValueError(f"native exposure mismatch: {arm}")
        rid = "/".join(map(str, arm))
        ok = t.count(rid, "valid", r, "valid", loc, n)
        ran = t.count(rid, "attempted", r, "attempted", loc, n)
        rows = t.cost(rid, r, loc, n, "model_rows")
        wall = t.cost(rid, r, loc, n, "wall_s")
        tail = t.cost(rid, r, loc, n, "wall_s", "p95")
        oracle = ORACLE[r["oracle"]] + (" (alt.)" if arm[-1] != "EXACT" else "")
        t.row(rid, arm[-1], [fit(arm[:2]), oracle, ok + "/" + ran, rows, wall, tail])
    # Keep all main reference routes above the two native-cost alternatives.
    t.spec["rows"].sort(key=lambda r: (r["group"] != "EXACT", src.cells.index(tuple(r["id"].split("/")[:2]))))
    return t


def policies(src):
    columns = [("Panel", "l"), ("n", "r"), ("Two at 64", "r"), ("One at 128", "r"),
               ("Passing diff. (pp)", "r"), ("CPU (ms)", "r")]
    compact = Table("release_policy", columns)
    costs = Table("release_cost", [("Panel", "l"), ("Policy", "l"), ("Masks", "r"), ("Rows", "r"),
                                   ("CPU (ms)", "r"), ("Wall (ms)", "r")])
    paired = Table("release_contrasts", [("Panel", "l"), ("Coverage", "r"), ("Passing", "r"), ("Failing", "r")])
    mapping = indexed(src.summary, "release", ARM[:2])
    if set(mapping) != set(src.nl):
        raise ValueError("release policy keys disagree with the nonlinear fit roster")
    arms = ("gate64", "solo128")
    for cell in src.nl:
        r, loc = mapping[cell]
        n, rid = src.n[cell], "/".join(cell)
        panels, times = [], []
        for j, a in enumerate(arms):
            v, where = r[a], (*loc, a)
            if (v["eligible"] != n or v["pass_release"] + v["fail_release"] + v["unknown"] != v["release"] or
                    v["release"] + v["withheld"] != n):
                raise ValueError(f"release partition mismatch: {rid}/{a}")
            fields = ["pass_release", "fail_release", "withheld"]
            if v["unknown"]:
                fields.append("unknown")
            parts = [compact.count(rid, a + f, v, f, where, n) for f in fields]
            panels.append("/".join(parts) + ("*" if v["unknown"] else ""))
            times.append(compact.cost(rid, v, where, n, "cpu_s", prefix=a))
            aid = f"{rid}/{a}"
            work = [costs.cost(aid, v, where, n, field) for field in ("charged", "model_rows", "cpu_s", "wall_s")]
            costs.row(aid, rid, [fit(cell) if j == 0 else "", ("Two at 64", "One at 128")[j], *work])
        anchor = compact.count(rid, "n", r["gate64"], "eligible", (*loc, "gate64"), n)
        point = compact.endpoint(rid, "passing", r["delta"]["passing"], (*loc, "delta", "passing"), n)
        compact.row(rid, cell[0], [fit(cell), anchor, *panels, point, "/".join(times)])
        all_delta = [paired.endpoint(rid, m, r["delta"][m], (*loc, "delta", m), n)
                     for m in ("coverage", "passing", "failing")]
        paired.row(rid, cell[0], [fit(cell), *all_delta])
    return compact, paired, costs


def margin(src, sensitivity):
    compare = Table("radius_contrast", [("Panel", "l"), ("Groups F/I/S", "r"), ("F minus S (pp)", "r"),
                                        ("Group draw", "r"), ("Fixed roster", "r")])
    compare.spec["column_sep_pt"] = 4.5
    detail = Table("radius_strata", [("Panel", "l"), ("Stratum", "l"), ("Groups", "r"),
                                     ("Signed failure (%)", "r"), ("Mismatch", "r"), ("No return", "r")])
    mapping = indexed(src.summary, "gap", ARM)
    amended = indexed(sensitivity, "rows", ARM)
    if set(mapping) != set(amended) or set(mapping) != {(*c, src.primary_cap, src.primary_method) for c in src.nl}:
        raise ValueError("radius contrast has the wrong fit/cap/method keys")
    for cell in src.nl:
        arm = (*cell, src.primary_cap, src.primary_method)
        r, loc = mapping[arm]
        update, loc2 = amended[arm]
        rid, n = "/".join(cell), src.n[cell]
        if [s["stratum"] for s in r["strata"]] != ["fragile", "intermediate", "separated"]:
            raise ValueError(f"unexpected stratum order in {rid}")
        if sum(s["support"]["eligible"] for s in r["strata"]) + r["unclassified"] != n:
            raise ValueError(f"strata do not partition {rid}")
        counts = []
        for j, s in enumerate(r["strata"]):
            name = s["stratum"]
            where, sub = (*loc, "strata", j), f"{rid}/{name}"
            pop, scheduled = s["support"]["eligible"], s["support"]["scheduled"]
            counts.append(compare.count(rid, name, s["support"], "eligible", (*where, "support"), n))
            size = detail.count(sub, "groups", s["support"], "eligible", (*where, "support"), n)
            rate = detail.endpoint(sub, "failure", s["signed_failure"], (*where, "signed_failure"), pop, "percent")
            misses = detail.count(sub, "mismatch", s, "mismatch_count", where, scheduled, "trial")
            nonreturn = detail.count(sub, "nonreturn", s, "nonreturn_count", where, scheduled, "trial")
            detail.row(sub, rid, [fit(cell) if j == 0 else "", name.capitalize(), size, rate, misses, nonreturn])
        used = sum(s["support"]["eligible"] for s in r["strata"] if s["stratum"] != "intermediate")
        estimate = update["estimate"]
        locked = r["difference"]
        if locked["bounded"] or locked["n"] != used or not math.isclose(estimate, locked["estimate"], abs_tol=1e-13):
            raise ValueError(f"R1 must preserve the identified locked point and its support: {arm}")

        def pp(field, value, path):
            return compare.add(rid, field, value, path, used, used, "percentage points", 2, 100, source=RADIUS_SOURCE)

        point = pp("difference_estimate", estimate, (*loc2, "estimate"))
        intervals = []
        for name in ("group_draw", "fixed_roster"):
            band, where = update[name], (*loc2, name)
            if not -1 <= band["lo"] <= estimate <= band["hi"] <= 1:
                raise ValueError(f"invalid contrast interval: {arm}/{name}")
            lo, hi = (pp(f"{name}_{side}", band[side], (*where, side)) for side in ("lo", "hi"))
            decision = band["decision"]
            label = compare.annotate(rid, name, (*where, "decision"), RADIUS_SOURCE, decision, GAP_RULE[decision])
            intervals.append(f"[{lo}, {hi}] {label}")
        compare.row(rid, cell[0], [fit(cell), "/".join(counts), point, *intervals])
    return compare, detail


def decisions(src):
    one = Table("one_decisions", [("Panel", "l"), ("Pass/n", "r"), ("Working-model (%)", "r"),
                                  ("Fixed roster (%)", "r"), ("Decision", "l")])
    agree = Table("agreement_rates", [("Panel", "l"), ("Agreement", "r"), ("Common wrong", "r"),
                                      ("Signed risk", "r"), ("Joint risk", "r")])
    anchor = Table("agreement_anchor", [("Panel", "l"), ("Agree/n", "r"), ("Wrong", "r"),
                                        ("Working-model (%)", "r"), ("Fixed roster (%)", "r"), ("Decision", "l")])
    anchor.spec["column_sep_pt"] = 4.5
    for cell in src.cells:
        rid, n = "/".join(cell), src.n[cell]
        r, loc = src.get("one", cell)
        passed = one.count(rid, "pass", r, "pass", loc, n)
        count = one.count(rid, "n", r["support"], "eligible", (*loc, "support"), n)
        intervals = [one.endpoint(rid, m, r[m], (*loc, m), n, "percent") for m in ("joint", "fixed_roster")]
        one.row(rid, cell[0], [fit(cell), passed + "/" + count, *intervals, r["decision"].capitalize()])
        if cell not in src.nl:
            continue
        r, loc = src.get("agreement", cell)
        intervals = [agree.endpoint(rid, m, r[m], (*loc, m), n, "percent",
                                    used=r["agree_groups"] if m.endswith("given_q") else n)
                     for m in ("q", "w", "w_given_q", "joint_given_q")]
        agree.row(rid, cell[0], [fit(cell), *intervals])
        a, p = r["anchor"], (*loc, "anchor")
        agreement = anchor.count(rid, "agree", a, "agree", p, n)
        eligible = anchor.count(rid, "n", a, "n", p, n)
        wrong = anchor.count(rid, "wrong", a, "wrong", p, a["agree"])
        intervals = [anchor.endpoint(rid, m, a[m], (*p, m), n, "percent") for m in ("risk", "fixed_roster")]
        anchor.row(rid, cell[0], [fit(cell), agreement + "/" + eligible, wrong, *intervals,
                                 ANCHOR_RULE[a["decision"]]])
    return one, agree, anchor


def budget(src, rates):
    results = []
    summaries = indexed(src.summary, "budget_delta", ARM[:2])
    delta = Table("budget_contrasts", [("Panel", "l"), ("Joint", "r"), ("Signed set", "r"), ("Vector", "r")])
    for cell in src.cells:
        r, path = summaries[cell]
        if (r["method"], r["cap_high"], r["cap_low"]) != (src.primary_method, max(src.caps), min(src.caps)):
            raise ValueError(f"unrecognized budget contrast: {cell}")
        rid, n = "/".join(cell), src.n[cell]
        delta.row(rid, cell[0], [fit(cell), *[delta.endpoint(rid, m, r[m], (*path, m), n) for m in METRICS]])
    results.append(delta)
    for cap in src.caps:
        t = Table(f"kernel_rates_{cap}", [("Panel", "l"), ("n", "r"), ("Joint", "r"), ("Signed set", "r"), ("Vector", "r")])
        for cell in src.cells:
            r, path = rates[(*cell, cap, src.primary_method)]
            rid, n = "/".join(cell), src.n[cell]
            count = t.count(rid, "n", r["support"], "eligible", (*path, "support"), n)
            t.row(rid, cell[0], [fit(cell), count,
                                 *[t.endpoint(rid, m, r[m], (*path, m), n, "percent") for m in METRICS]])
        results.append(t)
    return results


def full_method_grids(src, rates, delta):
    for cap in src.caps:
        outcome = Table(f"method_contrasts_{cap}", [("Panel", "l"), ("Alt.", "l"), ("Joint", "r"),
                                                   ("Signed set", "r"), ("Vector", "r")])
        # Worst case: three negative intervals on the K10 row. Use a local
        # gutter (no type scaling) so the full contrast grid fits 5.5 inches.
        outcome.spec["column_sep_pt"] = 3.5
        work = Table(f"method_work_{cap}", [("Panel", "l"), ("Est.", "l"), ("Valid/plan", "r"), ("Masks", "r"),
                                           ("Rows", "r"), ("CPU (ms)", "r"), ("Wall (ms)", "r")])
        for cell in src.cells:
            name, n = "/".join(cell), src.n[cell]
            all_methods = (src.primary_method, "LEV", "PERM", "K10")
            for i, method in enumerate(all_methods):
                arm = (*cell, cap, method)
                if arm not in rates:
                    continue  # K10 only on its prespecified single cell/cap.
                row, loc = rates[arm]
                s = row["support"]
                planned = s["scheduled"]
                rid = f"{name}/{method}"
                if arm in delta:
                    r, loc_delta = delta[arm]
                    points = [outcome.endpoint(rid, m, r[m], (*loc_delta, m), n) for m in METRICS]
                    outcome.row(rid, name, [fit(cell) if i == 1 else "", "K10" if method == "K10" else ALGORITHM[method], *points])
                valid = work.count(rid, "valid", s, "valid", (*loc, "support"), planned, "trial")
                sched = work.count(rid, "scheduled", s, "scheduled", (*loc, "support"), planned, "trial")
                costs = [work.cost(rid, row, loc, planned, field, digits=1 if field.endswith("_s") else 0)
                         for field in ("charged", "model_rows", "cpu_s", "wall_s")]
                work.row(rid, name, [fit(cell) if i == 0 else "", ALGORITHM[method], valid + "/" + sched, *costs])
        yield outcome
        yield work


def generate(run, out):
    src = load_source(run)
    rates, delta = arm_indices(src)
    radius_path = run / "results" / RADIUS_SOURCE
    sensitivity = json.loads(radius_path.read_text(encoding="utf-8"))
    if (sensitivity["schema"] != "radius-sensitivity-v1" or sensitivity["fingerprint"] != src.summary["fingerprint"]
            or sensitivity["practical_margin"] != .10 or sensitivity["confidence_level_pointwise_per_cell"] != .95):
        raise ValueError("R1 companion does not match the held-out lock, confidence level or +10 pp margin")
    tables = [methods(src, rates, delta), native(src), *policies(src), *margin(src, sensitivity), *decisions(src),
              *budget(src, rates), *full_method_grids(src, rates, delta)]
    out.mkdir(parents=True, exist_ok=True)
    for table in tables:
        table.export(out)
    write(out / "provenance" / "table-inputs.json", {
        "fingerprint": src.summary["fingerprint"], "tables": [t.name for t in tables],
        "inputs": {str(p.relative_to(run)): digest(p) for p in (*src.paths, radius_path)},
        "generators": {name: digest(Path(__file__).with_name(name))
                       for name in ("heldout_displays.py", "keyed_table.py", "evidence_tables.py")}})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    generate(args.run, args.out)
