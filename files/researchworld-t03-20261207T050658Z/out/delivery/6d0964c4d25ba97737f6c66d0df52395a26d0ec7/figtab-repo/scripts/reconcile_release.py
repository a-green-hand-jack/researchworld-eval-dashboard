#!/usr/bin/env python3
"""Independently reconcile shipped v1 complete-case points and exhibit cell lineage.

This is a release check, not a statistical analysis or generator. For unknown
oracle outcomes fail closed rather than pretending point identification.
"""
import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq


def close(actual, expected, context):
    if actual is None or not math.isclose(float(actual), float(expected), rel_tol=1e-11, abs_tol=1e-13):
        raise ValueError(f"{context}: {actual!r} != {expected!r}")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def lookup(source, lineage):
    value = source[lineage.get("source", "summary.json")]
    for key in lineage["json_path"]:
        value = value[key]
    return value


def validate_cells(summary, sensitivity, staging, gap_keys):
    sources = {"summary.json": summary, "radius_sensitivity.json": sensitivity}
    checked = 0
    radius_cells = set()
    for p in (staging / "provenance").glob("*/unrounded-*.csv"):
        with p.open(encoding="utf-8", newline="") as source:
            lineage = read(p.parent / "lineage.json") if p.parent.name != "panel-reference" else None
            setup = {r["dataset"] + "/" + r["model"]: r for r in summary["setup"]}
            for cell in csv.DictReader(source):
                if lineage is None:
                    alias = {"p": "p", "encoded": "encoded_p", "auc": "auc", "known": "oracle_known", "n": "n"}
                    value = setup[cell["row"]][alias[cell["column"]]]
                else:
                    loc = lineage[cell["row"] + ":" + cell["column"]]
                    value = lookup(sources, loc)
                    if p.parent.name == "radius_contrast":
                        col = cell["column"]
                        numeric = {"difference_estimate", "group_draw_lo", "group_draw_hi", "fixed_roster_lo", "fixed_roster_hi"}
                        if col in numeric:
                            path = loc["json_path"]
                            if col == "difference_estimate":
                                tail = ["estimate"]
                            else:
                                tail = col.rsplit("_", 1)
                            if (loc.get("source") != "radius_sensitivity.json" or path[0] != "rows"
                                    or path[2:] != tail or loc["scale"] != 100):
                                raise ValueError(f"incorrect R1 source lineage: {cell}")
                            r = sensitivity["rows"][path[1]]
                            if cell["row"] != f"{r['dataset']}/{r['model']}":
                                raise ValueError(f"incorrect R1 row join: {cell}")
                            radius_cells.add((cell["row"], col))
                    if value is not None:
                        value *= loc["scale"]
                if value is None:
                    if cell["status"] == "observed" or cell["value"]:
                        raise ValueError(f"undefined source became a reported value: {cell}")
                else:
                    if cell["status"] != "observed":
                        raise ValueError(f"observed source became undefined: {cell}")
                    close(cell["value"], value, cell)
                checked += 1
    radius_ids = {f"{k[0]}/{k[1]}" for k in gap_keys}
    expected = {(rid, col) for rid in radius_ids for col in
                ("difference_estimate", "group_draw_lo", "group_draw_hi", "fixed_roster_lo", "fixed_roster_hi")}
    if radius_cells != expected:
        raise ValueError(f"R1 numeric field coverage mismatch: {radius_cells ^ expected}")
    dest = staging / "provenance" / "radius_contrast"
    annotations = read(dest / "annotations.json")
    layout = {r["id"]: r["cells"] for r in read(dest / "layout.json")["rows"]}
    if set(annotations) != {f"{rid}:{target}" for rid in radius_ids for target in ("group_draw", "fixed_roster")}:
        raise ValueError("incorrect R1 decision coverage")
    labels = {"supports_practical_gap": "Yes", "rules_out_practical_gap": "No", "unresolved": "?"}
    for key, loc in annotations.items():
        rid, target = key.split(":")
        path = loc["json_path"]
        if loc["source"] != "radius_sensitivity.json" or path[0] != "rows" or path[2:] != [target, "decision"]:
            raise ValueError(f"invalid R1 decision lineage: {key}")
        source = sensitivity["rows"][path[1]]
        decision = lookup(sources, loc)
        if (rid != f"{source['dataset']}/{source['model']}" or decision != loc["value"]
                or labels[decision] != loc["label"] or not layout[rid][3 + (target == "fixed_roster")].endswith(f" {labels[decision]}")):
            raise ValueError(f"incorrect R1 decision label/row/target: {key}")
    if not checked:
        raise ValueError("no generated cell ledgers checked")
    return checked


def validate_radius(root, summary, sensitivity, ids, arm):
    frozen = {tuple(r[v] for v in arm): r for r in summary["gap"]}
    updated = {tuple(r[v] for v in arm): r for r in sensitivity["rows"]}
    if (sensitivity["fingerprint"] != summary["fingerprint"] or set(frozen) != set(updated)
            or len(updated) != len(sensitivity["rows"])):
        raise ValueError("R1 companion does not match frozen radius arms")
    if sensitivity["schema"] != "radius-sensitivity-v1" or sensitivity["practical_margin"] != .10 or sensitivity["confidence_level_pointwise_per_cell"] != .95:
        raise ValueError("incorrect R1 schema or decision rule")
    repeats = sensitivity["repeats_per_group"]
    trials = pq.read_table(root / "trials_scored.parquet", columns=[*arm, "case", "repeat", "stratum", "signed", "valid", "inside", "mismatch"],
                          filters=[[(field, "=", value) for field, value in zip(arm, k)] for k in frozen]).to_pandas()
    for k, g in trials.groupby(arm):
        original, new = frozen[k], updated[k]
        roster = g.groupby("case")
        if (set(roster.groups) != ids[k[:2]] or not roster.size().eq(repeats).all() or g.duplicated(["case", "repeat"]).any()
                or set(g.repeat) != set(range(repeats)) or not roster.stratum.nunique(dropna=False).eq(1).all() or g.signed.isna().any()):
            raise ValueError(f"{k}: unsupported R1 scored rows")
        close(original["bound_violations"], (g.inside & g.mismatch.eq(True)).sum(), (k, "radius bound"))
        means = {}
        for s in original["strata"]:
            name = s["stratum"]
            f = g[g.stratum.eq(name)]
            close(s["support"]["eligible"], f.case.nunique(), (k, name, "groups"))
            close(new["strata"][name]["n_groups"], f.case.nunique(), (k, name, "R1 groups"))
            close(s["nonreturn_count"], (~f.valid).sum(), (k, name, "nonreturns"))
            close(s["mismatch_count"], (f.valid & f.signed.eq(0)).sum(), (k, name, "signed mismatches"))
            means[name] = (1 - f.groupby("case").signed.mean()).mean()
            close(s["signed_failure"]["estimate"], means[name], (k, name, "failure point"))
        close(new["estimate"], means["fragile"] - means["separated"], (k, "R1 point"))
        floor_met = min(new["strata"][s]["n_groups"] for s in ("fragile", "separated")) >= original["stratum_floor"]
        if floor_met != new["stratum_floor_met"] or original["stratum_floor"] != new["stratum_floor"]:
            raise ValueError(f"{k}: changed R1 stratum support floor")
        for name in ("group_draw", "fixed_roster"):
            band = new[name]
            decision = ("supports_practical_gap" if floor_met and band["lo"] >= .10 else
                        "rules_out_practical_gap" if floor_met and band["hi"] < .10 else "unresolved")
            if not -1 <= band["lo"] <= new["estimate"] <= band["hi"] <= 1 or band["decision"] != decision:
                raise ValueError(f"{k}/{name}: invalid interval or +10 pp decision")
    if set(trials.groupby(arm).groups) != set(frozen):
        raise ValueError("R1 scored records missing a radius arm")
    return frozen


def verify(run, staging):
    root = run / "results"
    summary, lock = read(root / "summary.json"), read(root / "lock.json")
    if lock["fingerprint"] != summary["fingerprint"]:
        raise ValueError("frozen release identity mismatch")
    ids = {}
    for t in lock["identity"]["tasks"]:
        ids.setdefault((t["dataset"], t["model"]), set()).update(c["group_id"] for c in t["cases"])

    def read_groups(export, rows, fields):
        f = pq.read_table(root / f"cases_{export}.parquet").to_pandas()
        if not f.lock_fingerprint.eq(summary["fingerprint"]).all() or f.duplicated([*fields, "case"]).any():
            raise ValueError(f"{export}: duplicate case keys or release mismatch")
        scope = {tuple(r[k] for k in fields) for r in rows}
        groups = f.groupby(fields)
        if set(groups.groups) != scope:
            raise ValueError(f"{export}: unexpected arm roster")
        for r in rows:
            k = tuple(r[v] for v in fields)
            g = groups.get_group(k).set_index("case")
            if set(g.index) != ids[k[:2]]:
                raise ValueError(f"{export}: wrong case roster for {k}")
            yield r, k, g

    arm = ["dataset", "model", "cap", "method"]
    scores = {}
    for r, k, g in read_groups("rates", summary["rates"], arm):
        for m in ("joint", "signed", "vector"):
            if g[m + "_unknown"].sum():
                raise ValueError(f"{k}: complete-case plot check does not identify {m}")
            shares = g[m + "_pass"] / g.scheduled
            close(r[m]["estimate"], shares.mean(), (k, m))
            scores[k, m] = shares
        for f in ("valid", "scheduled", "attempted", "saturated"):
            close(r["support"][f], g[f].sum(), (k, f))
    for r in summary["method_delta"] + summary["budget_delta"]:
        d, m = r["dataset"], r["model"]
        hi = (d, m, r.get("cap_high", r["cap"]), r["method"])
        lo = (d, m, r.get("cap_low", r["cap"]), r.get("reference", r["method"]))
        for term in ("joint", "signed", "vector"):
            paired = scores[hi, term] - scores[lo, term]
            close(r[term]["estimate"], paired.mean(), (hi, lo, term))
    designated = pq.read_table(root / "trials_scored.parquet", columns=[*arm, "case", "joint"],
                               filters=[("method", "=", "KERNEL"), ("cap", "=", 128), ("repeat", "=", 0)]).to_pandas()
    for r in summary["one"]:
        k = tuple(r[v] for v in arm)
        g = designated.groupby(arm).get_group(k)
        if set(g.case) != ids[k[:2]] or g.case.duplicated().any() or g.joint.isna().any():
            raise ValueError(f"{k}: incomplete designated-seed roster or unknown outcomes")
        close(r["pass"], g.joint.sum(), (k, "designated pass"))
        close(r["joint"]["estimate"], g.joint.mean(), (k, "designated point"))
    for r, k, g in read_groups("agreement", summary["agreement"], arm):
        if g[["pair_unknown", "anchor_unknown", "oriented_joint_unknown", "ungated_unknown"]].to_numpy().sum():
            raise ValueError(f"{k}: complete-reference agreement reconciliation unavailable")
        total, agree, wrong = (g[f].sum() for f in ("pair_total", "pair_agree", "pair_wrong"))
        if not g.pair_total.eq(g.pair_total.iloc[0]).all():
            raise ValueError(f"{k}: aggregate-count ratio does not match equal case weights")
        for m, val in {"q": agree / total, "w": wrong / total, "w_given_q": wrong / agree,
                       "joint_given_q": g.oriented_joint_fail.sum() / (2 * agree)}.items():
            close(r[m]["estimate"], val, (k, m))
        for m in ("pair_total", "pair_valid", "pair_agree", "pair_unknown"):
            close(r[m], g[m].sum(), (k, m))
        close(r["anchor"]["risk"]["estimate"], g.anchor_wrong.sum() / g.anchor_agree.sum(), (k, "anchor"))
    policies = ("gate64", "solo128")
    rel = [{**{k: r[k] for k in arm[:2]}, "policy": policy, **r[policy]}
           for r in summary["release"] for policy in policies]
    for r, k, g in read_groups("release", rel, [*arm[:2], "policy"]):
        if g[["passing", "failing"]].isna().any(axis=None):
            raise ValueError(f"{k}: cannot reconcile identified policy interval")
        for f, label in (("released", "release"), ("passing", "pass_release"), ("failing", "fail_release")):
            close(r[label], g[f].sum(), (k, label))
        for f in ("charged", "model_rows", "wall_s", "cpu_s"):
            close(r["cost"][f]["median"], np.median(g[f]), (k, f))
    native = Counter()
    with (root / "terminal.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["config"] == "native":
                native[r["panel"], r["method"], r["status"] == "ok"] += 1
    for r in summary["native"]:
        k = f"test_{r['dataset']}_{r['model']}", r["method"]
        close(r["valid"], native[*k, True], k)
        close(r["attempted"], native[*k, True] + native[*k, False], k)
    sensitivity = read(root / "radius_sensitivity.json")
    gap = validate_radius(root, summary, sensitivity, ids, arm)
    n = validate_cells(summary, sensitivity, staging, gap)
    print(f"Reconciled {len(summary['rates'])} rate arms, {len(summary['method_delta'])} method and "
          f"{len(summary['budget_delta'])} budget contrasts, {len(summary['agreement'])} agreement cells, "
          f"{len(rel)} policy arms, {len(summary['native'])} native exposures, {len(gap)} radius cells "
          f"and {n} numeric source cells.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("staging", type=Path)
    args = parser.parse_args()
    verify(args.run, args.staging)
