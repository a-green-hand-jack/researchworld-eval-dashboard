#!/usr/bin/env python3
"""Audit and present the uniform fixed-size support comparison from native control ledgers."""

import argparse
from hashlib import sha256
import json
from itertools import product
from math import comb, log, sqrt
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from contract import BOARDS, RULES
from primary import NATIVE, digest, records, require, same
from render import stack, tabular


SCOPES = ("joint_three_rule", "cardinal_pair", "all_eligible")
CONTRASTS = {"median_minus_mean": ("median", "mean"), "borda_minus_mean": ("borda", "mean"),
             "borda_minus_median": ("borda", "median")}


def close(got, wanted, name):
    require(np.isclose(got, wanted, atol=1e-14, rtol=1e-12), f"{name}: count-based reconstruction disagrees")


def verified_board(b, analysis):
    native = NATIVE[b.key]
    base = analysis / "results" / "primary" / native
    root = analysis / "results" / "control" / native
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    same(manifest["primary_manifest_sha256"], digest(base / "manifest.json"), (native, "primary match"))
    same(manifest["plan_sha256"], digest(analysis / "plan.json"), (native, "plan match"))
    same(set(manifest["files"]), {"summary.json", "cases.parquet", "draws.parquet"}, (native, "file set"))
    for filename, expected in manifest["files"].items():
        same(digest(root / filename), expected, (native, filename, "SHA-256"))
    primary_manifest = json.loads((base / "manifest.json").read_text())
    for filename in ("targets.parquet", "cases.parquet"):
        same(digest(base / filename), primary_manifest["files"][filename], (native, filename, "SHA-256"))
    src = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    plan = json.loads((analysis / "plan.json").read_text())["uniform_control"]
    same((src["board"], src["seed"], src["d"], src["endpoint"], src["dose_unit"]),
         (native, plan["seed"], b.d, "sole_first", "percentage_points"), (native, "control settings"))
    targets = pq.read_table(base / "targets.parquet", columns=["target", *SCOPES[:2]]).to_pylist()
    ids = [t["target"] for t in targets]
    same((len(ids), len(set(ids))), (src["n"], src["n"]), (native, "target denominator"))
    cases = {(s["target"], s["dose"], s["rule"]): s["k"]
             for s in pq.read_table(base / "cases.parquet", columns=["target", "dose", "rule", "k"]).to_pylist()}
    caps, ks = plan["caps_pp"], (1, (b.d + 3) // 4)
    summaries = records(src["rows"], ("scope", "dose", "breadth"), product(SCOPES, caps, ks),
                        (native, "control summary"))
    oracle = records(pq.read_table(root / "cases.parquet").to_pylist(), ("target", "dose", "breadth", "rule"),
                     product(ids, caps, ks, RULES), (native, "control cases"))
    same(len(oracle), manifest["case_rows"], (native, "case rows"))
    draw_grid = [(c, k, draw) for c, k in product(caps, ks) for draw in range(
        comb(b.d, k) if b.d <= 6 or k == 1 else plan["draws_when_not_exact"])]
    source_draws = records(pq.read_table(root / "draws.parquet").to_pylist(), ("dose", "breadth", "draw"),
                           draw_grid, (native, "control draws"))
    same(len(source_draws), manifest["draw_rows"], (native, "draw rows"))
    scope_ids = {scope: [s["target"] for s in targets if s.get(scope, scope == "all_eligible")] for scope in SCOPES}
    for (cap, k) in product(caps, ks):
        exact = b.d <= 6 or k == 1
        nd = comb(b.d, k) if exact else plan["draws_when_not_exact"]
        draws = [source_draws[cap, k, draw] for draw in range(nd)]
        masks = [s["support_mask"] for s in draws]
        require(all(0 <= z < (1 << b.d) and z.bit_count() == k for z in masks), (native, cap, k, "support masks"))
        if exact:
            same(len(set(masks)), nd, (native, cap, k, "unique exhaustively enumerated masks"))
        for i, rule in product(ids, RULES):
            case = oracle[i, cap, k, rule]
            minimum = cases[i, cap, rule]
            same(case["oracle_can_win"], minimum is not None and minimum <= k, (native, i, cap, k, rule, "oracle"))
            same(case["evaluated_supports"], nd, (native, i, cap, k, rule, "support draws"))
            hits = case["winning_supports_or_draws"]
            require(0 <= hits <= nd * int(case["oracle_can_win"]), (native, i, cap, k, rule, "oracle bound"))
        for scope, group in scope_ids.items():
            row = summaries[scope, cap, k]
            n = len(group)
            same((row["eligible"], row["draws"], row["mode"]),
                 (n, nd, "exhaustive" if exact else "monte_carlo_with_exact_median_expectation"), (native, scope, cap, k))
            draw_rate, num_vary = {}, {}
            bound_factor = sqrt(log(40) / (2 * nd)) / n
            for rule in RULES:
                st = row["rule_rates"][rule]
                u = [oracle[i, cap, k, rule] for i in group]
                wn = sum(case["oracle_can_win"] for case in u)
                rr = np.array([s[f"{scope}_{rule}_wins"] for s in draws]) / n
                draw_rate[rule] = rr
                same(st["oracle_n"], wn, (native, scope, cap, k, rule, "oracle count"))
                same(sum(s[f"{scope}_{rule}_wins"] for s in draws), sum(x["winning_supports_or_draws"] for x in u),
                     (native, scope, cap, k, rule, "per-case to draw wins"))
                num_vary[rule] = 0 if exact else sum(
                    v["oracle_can_win"] and (v["uniform_exact_num"] is None or
                                              v["uniform_exact_num"] != v["uniform_exact_den"]) for v in u)
                same(num_vary[rule], st["nondegenerate_targets_for_support_draw"], (native, scope, cap, k, rule, "varying IDs"))
                exact_marginal = not num_vary[rule] or (b.d % 2 and rule == "median")
                exp = (sum(v["uniform_exact_num"] / v["uniform_exact_den"] for v in u) / n
                       if exact_marginal else rr.mean())
                se = 0 if exact_marginal else rr.std(ddof=1) / sqrt(nd)
                for field, want in (("oracle_rate", wn / n), ("uniform_mc_or_exact_mean", rr.mean()),
                                    ("uniform_estimate", exp), ("oracle_minus_uniform", wn / n - exp),
                                    ("oracle_minus_uniform_mc_se", se),
                                    ("oracle_minus_uniform_95_hoeffding_halfwidth",
                                     0 if exact_marginal else num_vary[rule] * bound_factor)):
                    close(st[field], want, (native, scope, cap, k, rule, field))
            for contrast, (a, m) in CONTRASTS.items():
                u = row["paired_uniform_differences"][contrast]
                diff = draw_rate[a] - draw_rate[m]
                close(u["paired_mc_or_exact_mean"], diff.mean(), (native, scope, cap, k, contrast, "difference"))
                close(u["conditional_mc_se"], 0 if exact else diff.std(ddof=1) / sqrt(nd),
                      (native, scope, cap, k, contrast, "MCSE"))
                close(u["paired_mc_95_hoeffding_halfwidth"], (num_vary[a] + num_vary[m]) * bound_factor,
                      (native, scope, cap, k, contrast, "Hoeffding"))
    return src, digest(root / "manifest.json")


def percent(x):
    return f"{100*x:.4g}"


def render(sources, path, snapshot):
    for scope in SCOPES:
        levels, contrasts = [], []
        for b, source in sources:
            if levels:
                levels.append(None)
                contrasts.append(None)
            for row in source["rows"]:
                if row["scope"] != scope:
                    continue
                n, k, cap = (row[s] for s in ("eligible", "breadth", "dose"))
                exact = row["mode"] == "exhaustive"
                header = [b.short, f"{n:,}", k, cap, f"{row['draws']:,}"]
                vals = []
                for rule in RULES:
                    m = row["rule_rates"][rule]
                    display = f"{percent(m['oracle_rate'])} / {percent(m['uniform_estimate'])}"
                    exact_rate = not m["nondegenerate_targets_for_support_draw"] or (b.d % 2 and rule == "median")
                    err = f"({percent(m['oracle_minus_uniform_mc_se'])}; {percent(m['oracle_minus_uniform_95_hoeffding_halfwidth'])})"
                    vals.append(stack(display, "(exact)" if exact_rate else err))
                levels.append([*header, *vals])
                vals = []
                for contrast in CONTRASTS:
                    m = row["paired_uniform_differences"][contrast]
                    diff = percent(m["paired_mc_or_exact_mean"])
                    hw = m["paired_mc_95_hoeffding_halfwidth"]
                    err = f"({percent(m['conditional_mc_se'])}; {percent(hw)})"
                    vals.append(stack(f"${diff}$", "(exact)" if exact or not hw else err))
                contrasts.append([*header, *vals])
        header = ("Board", "$n$", "$k$", stack("Cap", "(pp)"), "Supports")
        tabular(path / f"control_{scope}.tex", "lrrrrrrr", (*header, "Mean", "Median", "Borda"), levels, snapshot, pad=3)
        tabular(path / f"control_pairdiff_{scope}.tex", "lrrrrrrr",
                (*header, stack("Median", "minus mean"), stack("Borda", "minus mean"), stack("Borda", "minus median")),
                contrasts, snapshot, pad=3)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("analysis", type=Path)
    p.add_argument("assets", type=Path, help="stage for supplemental TeX fragments")
    p.add_argument("receipt", type=Path)
    a = p.parse_args()
    verified = [verified_board(b, a.analysis) for b in BOARDS]
    strip = {b.key: digest_value for b, (_, digest_value) in zip(BOARDS, verified)}
    snapshot = "control-manifests-sha256:" + sha256(":".join(strip.values()).encode()).hexdigest()
    a.assets.mkdir(parents=True, exist_ok=True)
    render([(b, r[0]) for b, r in zip(BOARDS, verified)], a.assets, snapshot)
    artifacts = [a.assets / f"{name}_{scope}.tex" for name, scope in product(("control", "control_pairdiff"), SCOPES)]
    a.receipt.parent.mkdir(parents=True, exist_ok=True)
    a.receipt.write_text(json.dumps(dict(snapshot=snapshot, manifest_sha256=strip,
                                         assets_sha256={p.name: digest(p) for p in artifacts}), indent=2) + '\n')


if __name__ == "__main__":
    main()
