#!/usr/bin/env python3
"""Render scenario, fixed-ID overlap, and precision exhibits from the checked ledgers."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from contract import BOARDS, CAPS, LIMITED_CAPS, RULES
from primary import NATIVE, PAIRS, digest, records, require, same
from render import stack, tabular


LABELS = {"primary": "Primary", "cofirst": "Co-first", "precision9": "Coarser lattice",
          "observed_best": "Observed-best cap", "headroom": "Fractional headroom",
          "include_flagged": "Add flagged row", "dedup_fullname": "Deduplicate names",
          "drop_stem": "Drop STEM", "drop_humanities": "Drop humanities",
          "drop_social_sciences": "Drop social sciences", "drop_other": "Drop other domain",
          "drop_ifeval": "Drop IFEval", "drop_bbh": "Drop BBH", "drop_math_lvl_5": "Drop MATH Lvl 5",
          "drop_gpqa": "Drop GPQA", "drop_musr": "Drop MUSR", "drop_mmlu_pro": "Drop MMLU-PRO"}


def verified_dir(path, plan_hash):
    manifest = json.loads((path / "manifest.json").read_text())
    same(manifest["plan_sha256"], plan_hash, (path, "plan"))
    for name, expected in manifest["files"].items():
        same(digest(path / name), expected, (path, name, "SHA-256"))
    return manifest


def number(v):
    return f"{v:,}"


def trio(u):
    return " / ".join(number(u[k]) for k in ("d_plus", "d_minus", "d_both"))


def flags(v):
    return " / ".join(number(v[k]) for k in RULES)


def breadths(ks):
    labels = [str(k) for k in ks]
    if len(labels) <= 4:
        return ", ".join(labels)
    split = (len(labels) + 1) // 2
    return stack(", ".join(labels[:split]) + ",", ", ".join(labels[split:]))


def matrix_counts(x):
    return dict(plus_only=int(x[1]), minus_only=int(x[2]), both=int(x[3]), neither=int(x[0]), unresolved=0)


def render(base, path, receipt):
    plan = json.loads((base / "plan.json").read_text())["sensitivity"]
    plan_hash = digest(base / "plan.json")
    root = base / "results"
    summary_root = root / "scenario_audit"
    manifest = verified_dir(summary_root, plan_hash)
    local = json.loads((summary_root / "scenario_summary.json").read_text())
    overlap = json.loads((summary_root / "overlap_summary.json").read_text())
    ledger = pq.read_table(summary_root / "overlap_targets.parquet").to_pylist()
    same(len(ledger), manifest["overlap_memberships"], "overlap ledger length")
    groups = defaultdict(Counter)
    seen = set()
    for row in ledger:
        key = (row["board"], row["scenario"], row["pair"], row["target"])
        require(key not in seen, f"{key}: repeated overlap ledger key")
        seen.add(key)
        present0, present1 = row["primary_present"], row["scenario_present"]
        e0, e1 = row["primary_challenger"], row["scenario_challenger"]
        require((present0 or present1) and (present0 or not e0) and (present1 or not e1), key)
        state = ("matched_challenger" if e0 and e1 else "new_row" if not present0 else
                 "removed_row" if not present1 else "newly_eligible" if e1 else
                 "no_longer_eligible" if e0 else "ineligible_in_both")
        same(state, row["status"], key)
        counts = groups[key[:3]]
        counts[state] += 1
        counts["added_eligible"] += state == "new_row" and e1
        counts["removed_eligible"] += state == "removed_row" and e0
    local_rows, breadth_rows, eligibility, cofirst = [], [], [], []
    matching = {k: [] for k in PAIRS}
    prec_rules, prec_relations = [], []
    precision_manifests = {}
    expected_scenarios = set()
    for b in BOARDS:
        native = NATIVE[b.key]
        if local_rows:
            local_rows.append(None)
            eligibility.append(None)
            for rows in matching.values():
                rows.append(None)
        scenarios = ["primary", *plan["both"], *plan[native]]
        same(set(local[native]), set(scenarios), (native, "local settings"))
        same(set(overlap[native]), set(plan[native]), (native, "overlap settings"))
        for setting in scenarios:
            sub = root / setting / native
            verified_dir(sub, plan_hash)
            mkey = f"{setting}/{native}"
            expected_scenarios.add(mkey)
            same(digest(sub / "manifest.json"), manifest["parent_manifests"][mkey], (mkey, "scenario join"))
            s = json.loads((sub / "summary.json").read_text())
            r = local[native][setting]
            pair = s["paired"]["median_mean"]["pair"]
            same((r["n"], r["d"], r["caps"], r["cap_unit"], r["endpoint"], r["paired_n"], r["registered_breadths"]),
                 (s["n"], s["d"], s["dose_values"], s["dose_unit"], s["endpoint"], pair["n"], pair["breadths"]), mkey)
            u = pair["target_union"]
            same(trio(r), trio(u), (mkey, "target unions"))
            local_rows.append([b.short, LABELS[setting], r["d"], number(pair["n"]), ", ".join(map(str, pair["breadths"])),
                               *(number(u[k]) for k in ("d_plus", "d_minus", "d_both"))])
            if setting == "cofirst":
                cofirst.append([b.short, number(s["n"]), flags(r["changed_k_by_rule"]), flags(r["changed_reachability_by_rule"])])
            if b.key == "oll" and setting in ("primary", "observed_best", *[x for x in plan[native] if x.startswith("drop_")]):
                narrow = next(c for c in pair["cells"] if c["dose"] == 20 and c["breadth"] == 3)
                wide = next(c for c in pair["magnitudes"] if c["dose"] == 20)
                require(all(sum(c[x] for x in ("plus_only", "minus_only", "both", "neither", "unresolved"))
                            == pair["n"] for c in (narrow, wide)), (mkey, "breadth partition"))
                breadth_rows.append([LABELS[setting], number(pair["n"]), r["d"],
                                     *(f"{number(c['plus_only'])} / {number(c['minus_only'])}" for c in (narrow, wide))])
        for setting in plan[native]:
            o = overlap[native][setting]
            same(set(o), set(PAIRS), (native, setting, "pairs"))
            for pair, r in o.items():
                state = groups.pop((native, setting, pair))
                n = r["overlap_n"]
                same((state.pop("added_eligible"), state.pop("removed_eligible"), dict(state), state["matched_challenger"]),
                     (r["added_eligible"], r["removed_eligible"], r["status_counts"], n), (native, setting, pair, "membership"))
                ds = (r["primary_tasks"], r["scenario_tasks"])
                same(ds, (local[native]["primary"]["d"], local[native][setting]["d"]), (native, setting, pair, "task counts"))
                same(r["states"], ["neither", "plus_only", "minus_only", "both"], (native, setting, pair, "matrix order"))
                keys = list(product(LIMITED_CAPS, r["absolute_breadths"]))
                cells = records(r["cells"], ("dose", "breadth"), keys, (native, setting, pair, "cells"))
                arms = [r[x] for x in ("primary_overlap", "scenario_overlap")]
                both = [records(a["cells"], ("dose", "breadth"), keys, (native, setting, pair, "margins")) for a in arms]
                for key, cell in cells.items():
                    mat = np.array(cell["states_primary_by_scenario"])
                    same(mat.shape, (4, 4), (native, setting, pair, key, "shape"))
                    same(int(mat.sum()), n, (native, setting, pair, key, "total"))
                    for j, axis in enumerate((1, 0)):
                        marginal = matrix_counts(mat.sum(axis=axis))
                        same(both[j][key], dict(dose=key[0], breadth=key[1], **marginal),
                             (native, setting, pair, key, "state margins"))
                u = np.array(r["target_union_primary_by_scenario"])
                same((u.shape, int(u.sum())), ((4, 4), n), (native, setting, pair, "union shape/support"))
                for j, axis in enumerate((1, 0)):
                    x = u.sum(axis=axis)
                    same(trio(arms[j]["target_union"]), f"{number(x[1]+x[3])} / {number(x[2]+x[3])} / {number(x[3])}",
                         (native, setting, pair, "union margins"))
                matching[pair].append([b.short, LABELS[setting], f"{ds[0]}/{ds[1]}", number(n),
                                       breadths(r["absolute_breadths"]), *(trio(a["target_union"]) for a in arms)])
                if pair == "median_mean":
                    eligibility.append([b.short, LABELS[setting], number(n),
                                        *(number(state[k]) for k in ("new_row", "removed_row", "newly_eligible", "no_longer_eligible"))])

        pd = root / "precision_audit" / native
        pm = verified_dir(pd, plan_hash)
        precision_manifests[b.key] = digest(pd / "manifest.json")
        p = json.loads((pd / "summary.json").read_text())
        same((p["board"], p["scales"]), (native, [10**12, 10**9]), (native, "precision settings"))
        raw = pq.read_table(pd / "boundary_cases.parquet").to_pylist()
        baselines = pq.read_table(pd / "baseline_boundary_targets.parquet").to_pylist()
        same(len(raw), p["raw_replayed_target_cap_count"], (native, "raw replay cases"))
        baseline_changes = p["baseline_crossings"]["baseline_directed_task_rival_relations_changed"]
        same(sum(x["task_rival_relations_changed"] for x in baselines), baseline_changes, (native, "task-vs-rival changes"))
        cap_records = records(p["by_cap"], ("dose",), ((c,) for c in CAPS), (native, "precision caps"))
        pcols = ("saturated_relation_changes", "borda_update_changes")
        for (cap,), rec in cap_records.items():
            for f in pcols:
                same(sum(x[f] for x in raw if x["dose"] == cap), rec[f], (native, cap, f))
        count_raw_changes = 0
        for rule in RULES:
            v = p["rules"][rule]
            top = len(set(v["top_primary"]) ^ set(v["top_coarse"]))
            for key, field in (("breadth_differs_from_primary", "k"),
                               ("full_support_margin_sign_differs_from_primary", "full_support_margin_sign")):
                check = sum(x[f"{rule}_{field}_primary"] != x[f"{rule}_{field}_raw"] for x in raw)
                replay = v["on_raw_replayed_boundary"]
                same(check, replay[key] if raw else replay.get(key, 0), (native, rule, key))
            count_raw_changes += sum(any(x[f"{rule}_{f}_primary"] != x[f"{rule}_{f}_raw"] for f in ("k", "full_support_margin_sign")) for x in raw)
            prec_rules.append([b.short, rule.capitalize(), v["rank_changed_targets"], v["tie_size_changed_targets"], top,
                               v["k_changed_target_caps"], v["full_support_margin_signs"]["changed_signs"],
                               v["dose_bracket_changed_target_breadths"]])
        prec_relations.append([b.short, number(baseline_changes), *(number(sum(x[f] for x in cap_records.values())) for f in pcols),
                               number(len(raw)), number(count_raw_changes) if raw else "--"])
    same(set(manifest["parent_manifests"]), expected_scenarios, "scenario parent manifest expected grid")
    same(set(groups), set(), "orphan overlap memberships")
    snapshot = "scope-manifests-sha256:" + sha256(":".join([digest(summary_root/"manifest.json"), *precision_manifests.values()]).encode()).hexdigest()
    path.mkdir(parents=True, exist_ok=True)
    assets = {}

    def emit(name, cols, headers, rows):
        f = path / (name + ".tex")
        tabular(f, cols, headers, rows, snapshot)
        assets[f.name] = digest(f)

    emit("scope_local", "llrrrrrr", ("Board", "Scenario", "$d$", "$n$", "Tested $k$", "$D_+$", "$D_-$", r"$D_{\rm both}$"), local_rows)
    emit("scope_widening", "lrrrr", ("OLL scenario", "$n$", "$d$", stack("Median / mean only", "$k=3$"),
                                       stack("Median / mean only", "$k=d$")), breadth_rows)
    emit("scope_cofirst", "lrrr", ("Board", "Scored $n$", stack(r"Changed $K$", "(target--cap)"),
                                    stack("Changed reachability", "(target--cap)")), cofirst)
    for pair, rows in matching.items():
        emit("scope_overlap_" + pair, "llrrrrr", ("Board", "Scenario", stack("Tasks", "base/scen."),
             stack("Matched", "$n$"), "Tested $k$", stack("Primary", "unions"), stack("Scenario", "unions")), rows)
    emit("scope_eligibility", "llrrrrr", ("Board", "Scenario", stack("Matched", "challengers"), stack("Added", "rows"),
                                           stack("Removed", "rows"), stack("Newly", "eligible"), stack("No longer", "eligible")), eligibility)
    emit("precision_rules", "llrrrrrr", ("Board", "Rule", stack("Rank", "changes"), stack("Tie size", "changes"),
             stack("Top set", "changes"), stack(r"$K$", "changes"), stack("Margin sign", "changes"),
             stack("Dose bracket", "changes")), prec_rules)
    emit("precision_relations", "lrrrrr", ("Board", stack("Baseline", "relations"), stack("Saturated", "relations"),
             stack("Borda", "updates"), stack("Replayed", "target--caps"), stack(r"Changed raw $K$", "or sign (case--rule)")), prec_relations)
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(dict(snapshot=snapshot, scenario_manifest_sha256=digest(summary_root / "manifest.json"),
                                       precision_manifest_sha256=precision_manifests, assets_sha256=assets), indent=2) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("analysis", type=Path)
    p.add_argument("assets", type=Path)
    p.add_argument("receipt", type=Path)
    a = p.parse_args()
    render(a.analysis, a.assets, a.receipt)


if __name__ == "__main__":
    main()
