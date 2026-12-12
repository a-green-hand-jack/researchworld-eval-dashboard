#!/usr/bin/env python3
"""Join frozen primary outputs to exhibit keys and independently reconcile displayed counts."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from contract import BOARDS, CAPS, DIRECTIONS, LIMITED_CAPS, MECHANISM, RULES, Snapshot

NATIVE = {"helm": "helm113", "oll": "ollv2"}
SCOPES = {"joint_three_rule": "common-three", "all_eligible": "all-eligible"}
PATTERNS = dict(zip(MECHANISM, ("gain_preserves", "gap_suffices", "both_crossed_win", "both_crossed_lose")))
PAIRS = {"median_mean": ("median", "mean"), "borda_mean": ("borda", "mean"),
         "borda_median": ("borda", "median")}
STATUSES = ("plus_only", "minus_only", "both", "neither", "unresolved")
EXPECTED_FILES = {"summary.json", "targets.parquet", "cases.parquet", "dose_brackets.parquet", "crossed_gap.parquet"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def same(got, expected, key):
    require(got == expected, f"{key}: source and independently reconciled display values disagree")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def records(records, keys, expected, name):
    result = {}
    for row in records:
        key = tuple(row[k] for k in keys)
        require(key not in result, f"{name}: repeated key {key}")
        result[key] = row
    same(set(result), set(expected), f"{name}: complete key set")
    return result


def sole(row, rule):
    return row[f"{rule}_rank"] == row[f"{rule}_tie_size"] == 1


def status(a, b, k):
    return ("both" if b <= k else "plus_only") if a <= k else ("minus_only" if b <= k else "neither")


def counts(states):
    tally = Counter(states)
    return {s: tally[s] for s in STATUSES}


def load_board(analysis, board, out):
    native = NATIVE[board.key]
    directory = analysis / "results" / "primary" / native
    manifest_file = directory / "manifest.json"
    io = lambda name: directory / name  # all reads are from one hashed source slice
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    same(manifest["plan_sha256"], digest(analysis / "plan.json"), (native, "plan hash"))
    same(set(manifest["files"]), EXPECTED_FILES, (native, "manifest file set"))
    for name, expected in manifest["files"].items():
        same(digest(io(name)), expected, (native, name, "SHA-256"))
    s = json.loads(io("summary.json").read_text(encoding="utf-8"))
    same((s["board"], s["scenario"], s["endpoint"], s["dose_unit"], s["d"], len(s["matrix_tasks"]),
          tuple(s["dose_values"])),
         (native, "primary", "sole_first", "percentage_points", board.d, board.d, CAPS), native)
    out["extras"]["sources"][board.key] = {"manifest_sha256": digest(manifest_file), "files": manifest["files"],
                                           "source": s["source"], "matrix": s["matrix"], "plan_id": s["plan_id"]}
    d, n = board.d, s["n"]
    raw_targets = pq.read_table(io("targets.parquet")).to_pylist()
    targets = {x["target"]: x for x in raw_targets}
    same((len(targets), len(raw_targets), manifest["target_rows"]), (n, n, n), (native, "target count"))
    store = records(pq.read_table(io("cases.parquet")).to_pylist(), ("target", "dose", "rule"),
                    product(targets, CAPS, RULES), (native, "case"))
    same(len(store), manifest["case_rows"], (native, "case row count"))
    cert = {}
    for key, row in store.items():
        k = row["k"]
        if k is None:
            same(row["proof"], "full_support_failure", (key, "certified impossibility"))
        else:
            require(type(k) is int and 0 <= k <= d, f"{key}: invalid exact breadth")
            same(k == 0, sole(targets[key[0]], key[2]), (key, "K=0 must mean already first"))
        same(row["margin"] > 0, k is not None, (key, "strict endpoint"))
        cert[key] = d + 1 if k is None else k

    common = {i for i, t in targets.items() if not any(sole(t, r) for r in RULES)}
    card = {i for i, t in targets.items() if not (sole(t, "mean") or sole(t, "median"))}
    cut = sorted(targets[i]["mean_rank"] for i in card)[(len(card) + 9) // 10 - 1]
    top = {i for i in card if targets[i]["mean_rank"] <= cut}
    same((common, card, top), tuple({i for i, t in targets.items() if t[f]} for f in
                                   ("joint_three_rule", "cardinal_pair", "native_mean_top_decile")),
         (native, "cohort membership"))
    same(cut, s["top_decile_native_mean_rank_cutoff"], (native, "top-decile cutoff rank"))
    for rule in RULES:
        same({i for i, t in targets.items() if t[f"{rule}_rank"] == 1}, set(s["baseline_winners"][rule]),
             (native, rule, "rank-one IDs"))
    out["extras"]["provenance"][board.key] = {
        "d": d, "n": n, "card": len(card), "common": len(common),
        "source_rows": s["source"]["source_rows"], "complete": s["source"]["complete_finite_in_range"],
        "source_date": s["source"]["date"], "source_release": s["source"]["release"],
        "native_mean_error": s["source"]["native_mean_max_error_as_fraction_of_scale"],
        "roster_exclusions": s["roster_exclusions"],
        "winners": {r: [{"target": i, "fullname": targets[i]["fullname"]} for i in ids]
                    for r, ids in s["baseline_winners"].items()},
    }
    summary_full = records(s["full_grid"], ("scope", "rule", "dose"), product(SCOPES, RULES, CAPS),
                           (native, "full grid"))
    for (scope, rule, cap), f in summary_full.items():
        ids = common if scope == "joint_three_rule" else targets
        h = Counter(cert[i, cap, rule] for i in ids)
        reach = 0
        counts_by_k = []
        for k in range(d + 1):
            reach += h[k] if k else 0
            counts_by_k.append(reach + h[0])
            out["full_grid"].append(dict(board=board.key, cohort=SCOPES[scope], rule=rule, cap=cap, k=k,
                                         n=len(ids), reach=reach, already_first=h[0],
                                         fail=len(ids) - h[0] - reach, unresolved=0))
        same((f["n"], f["already"], f["positive"], f["impossible"], f["unresolved"], f["wins_by_breadth"]),
             (len(ids), h[0], reach, h[d + 1], 0, counts_by_k), (native, scope, rule, cap))

    discordant = {}
    for pair, (plus, minus) in PAIRS.items():
        pair_ids = {i for i, t in targets.items() if not (sole(t, plus) or sole(t, minus))}
        scopes = {"pair": pair_ids, "joint_three_rule": common}
        if pair == "median_mean":
            scopes["native_mean_top_decile"] = top
        same(set(s["paired"][pair]), set(scopes), (native, pair, "paired scopes"))
        for scope, ids in scopes.items():
            p = s["paired"][pair][scope]
            first = pair == "median_mean" and scope == "pair"
            same((p["n"], tuple(p["breadths"])), (len(ids), board.limited_k), (native, pair, scope))
            native_cells = records(p["cells"], ("dose", "breadth"), product(LIMITED_CAPS, board.limited_k),
                                   (native, pair, scope, "cells"))
            magnitudes = records(p["magnitudes"], ("dose",), ((c,) for c in LIMITED_CAPS),
                                 (native, pair, scope, "magnitude"))
            unions = {s: set() for s in STATUSES[:2]}
            for (cap, k), native_cell in native_cells.items():
                labels = {i: status(cert[i, cap, plus], cert[i, cap, minus], k) for i in ids}
                values = counts(labels.values())
                same(values, {s: native_cell[s] for s in STATUSES}, (native, pair, scope, cap, k))
                for index, sname in enumerate(STATUSES[:2]):
                    occurrences = {i for i, slabel in labels.items() if slabel == sname}
                    unions[sname].update(occurrences)
                    if first:
                        discordant.update({(i, cap, k): DIRECTIONS[index] for i in occurrences})
                if first:
                    out["paired_grid"].append(dict(board=board.key, cap=cap, k=k, n=len(ids),
                                                   median_only=values["plus_only"], mean_only=values["minus_only"],
                                                   **{sname: values[sname] for sname in STATUSES[2:]}))
            for (cap,), m in magnitudes.items():
                full = counts(status(cert[i, cap, plus], cert[i, cap, minus], d) for i in ids)
                ds = np.array([cert[i, cap, plus] - cert[i, cap, minus] for i in ids
                               if cert[i, cap, plus] <= d and cert[i, cap, minus] <= d], dtype=int)
                derived = dict(**full, negative=int((ds < 0).sum()), zero=int((ds == 0).sum()),
                               positive=int((ds > 0).sum()),
                               q25_median_q75_linear=np.quantile(ds, (.25, .5, .75)).tolist() if len(ds) else None)
                same(dict(dose=cap, **derived), m, (native, pair, scope, cap, "signed breadth"))
            a, b = unions.values()
            u = p["target_union"]
            same(u, dict(d_plus=len(a), d_minus=len(b), d_both=len(a & b), at_least_five_percent=(len(ids) + 19) // 20,
                         one_row_share=(1 / len(ids) if ids else None)), (native, pair, scope, "target union"))
            if first:
                out["unions"].append(dict(board=board.key, n=len(ids), median_only=[len(a)] * 2,
                                          mean_only=[len(b)] * 2, both_directions=[len(a & b)] * 2))
            out["extras"]["pairs"].append(dict(board=board.key, pair=pair, scope=scope, **p))

    # Keep strict diagonal-vs-case parity at the cell level, not just sum agreement.
    source_gaps = records(pq.read_table(io("crossed_gap.parquet")).to_pylist(), ("target", "dose", "breadth"),
                          discordant, (native, "crossed-gap"))
    same(len(source_gaps), manifest["crossed_gap_rows"], (native, "crossed-gap row count"))
    same((s["crossed_gap"]["diagonal_disagreements"], s["crossed_gap"]["diagonal_decisions_checked"]),
         (0, len(card) * len(LIMITED_CAPS) * len(board.limited_k) * 2), (native, "diagonal replay receipt"))
    groups = defaultdict(list)
    for key, row in source_gaps.items():
        mean_win = row["mean_gain"] > row["mean_gap"]
        median_win = row["median_gain"] > row["median_gap"]
        same((mean_win, median_win, row["actual"]),
             (discordant[key] == "mean_only", discordant[key] == "median_only", discordant[key]), key)
        a = row["mean_gain"] > row["median_gap"]
        b = row["median_gain"] > row["mean_gap"]
        same((a, b), (row["mean_wins_median_gap"], row["median_wins_mean_gap"]), (native, key, "cross test"))
        category = "both_pass" if a and b else "both_fail" if not (a or b) else "gain" if a == mean_win else "gap"
        same(PATTERNS[category], row["pattern"], (native, key, "cross pattern"))
        groups[row["actual"], category].append(key[0])
    for dr, category in product(DIRECTIONS, MECHANISM):
        ids = groups[dr, category]
        if category in PATTERNS:
            reference = s["crossed_gap"][dr]["patterns"][PATTERNS[category]]
            same((len(ids), len(set(ids))), (reference["cells"], reference["unique_ids"]), (native, dr, category))
        out["mechanism"].append(dict(board=board.key, direction=dr, state=category, cells=len(ids), ids=len(set(ids))))

    target = min(common, key=lambda i: (targets[i]["mean_rank"], i))
    same(target, s["native_focus_common_three_rule"], (native, "worked row selection"))
    anchor = (d + 3) // 4
    inverse = records(pq.read_table(io("dose_brackets.parquet"), filters=[("target", "=", target)]).to_pylist(),
                      ("rule",), ((r,) for r in RULES), (native, target, "dose brackets"))
    for rule in RULES:
        brackets = [next((j for j, c in enumerate(CAPS) if cert[target, c, rule] <= k), None) for k in range(d + 1)]
        same(brackets, inverse[rule,]["first_passing_dose_index_by_breadth"], (native, target, rule, "all dose brackets"))
        first = brackets[anchor]
        breadth = cert[target, 10, rule]
        out["extras"]["worked"].append(dict(board=board.key, target=target, rule=rule, cap=10, anchor=anchor,
                                            need=breadth if breadth <= d else None,
                                            last_fail=CAPS[first - 1] if first else CAPS[-1] if first is None else None,
                                            first_pass=CAPS[first] if first is not None else None))
    return digest(manifest_file)


def build(analysis):
    out = dict(schema_version=1, full_grid=[], paired_grid=[], unions=[], mechanism=[],
               extras=dict(sources={}, provenance={}, pairs=[], worked=[]))
    manifests = ":".join(load_board(analysis, board, out) for board in BOARDS)
    out["snapshot"] = "manifests-sha256:" + sha256(manifests.encode()).hexdigest()
    Snapshot.load(out)  # fail before emitting the renderer's input
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path, help="analysis root containing plan.json and results/primary/")
    parser.add_argument("output", type=Path, help="normalized display input")
    args = parser.parse_args()
    doc = build(args.analysis)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
