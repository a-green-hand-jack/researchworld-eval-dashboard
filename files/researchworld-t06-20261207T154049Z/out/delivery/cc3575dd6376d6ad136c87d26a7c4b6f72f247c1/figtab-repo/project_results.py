#!/usr/bin/env python3
"""Join disclosure-safe production ledgers to the figure/table projection."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import json
from math import isclose
from pathlib import Path

import numpy as np
from scipy.stats import binom

from render_main_tables import aggregate_coverage
from render_primary import derive_difference, require, risk_decision, validate, write_json


KEYS = {
    "arena": "arena", "mt_expert": "mt-human", "mt_gpt4": "mt-gpt4",
    "nba_2014": "nba-2014", "nba_2015": "nba-2015",
}
SOURCE = {
    "arena": "arena55k.csv", "mt_expert": "mt-human.parquet", "mt_gpt4": "mt-gpt4.parquet",
    "nba_2014": "nbaallelo.csv", "nba_2015": "nbaallelo.csv",
}
UNITS = {
    "arena": ("retained Arena vote", "Retained vote"),
    "mt_expert": ("shared MT-Bench question/turn/pair/answers cell", "Matched cell"),
    "mt_gpt4": ("shared MT-Bench question/turn/pair/answers cell", "Matched cell"),
    "nba_2014": ("unique NBA regular-season game", "Game"),
    "nba_2015": ("unique NBA regular-season game", "Game"),
}
MT_STATUS = {
    "human_larger": "expert_larger", "gpt4_larger": "gpt4_larger", "bounded_small_difference": "small",
    "unresolved": "unresolved", "undefined": "undefined",
}
TARGET_STATUS = {
    "confirmed_exposure": "exposed", "confirmed_non_overtake": "protected",
    "unresolved": "unresolved", "baseline_ambiguous": "baseline_ambiguous",
}
REFIT_STATUS = {
    "strict_overtake": "overtake", "strict_lead": "unresolved", "unknown": "unresolved",
    "fit_failed": "failed", "candidate_unavailable": "not_run",
}
ARM_NAMES = {"direct": "direct", "clean": "clean", "tied": "profile"}
BOUND_NAMES = {"global": "global", "local": "local_norm", "directional": "local_directional"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def pairs(entries):
        out = dict(entries)
        require(len(out) == len(entries), "duplicate JSON keys in evidence ledger")
        return out
    return json.loads(raw, object_pairs_hook=pairs)


class Snapshot:
    def __init__(self, root):
        self.root = Path(root).resolve()
        raw = (self.root / "inventory.json").read_bytes()
        inv = decode(raw)
        self.inventory_sha = sha(raw)
        self.all_files = inv["verified_files"]
        science_files = inv["exact_science_paths"]
        require(len(set(science_files)) == len(science_files) and set(science_files) <= set(self.all_files),
                "malformed production science inventory")
        self.science_files = set(science_files)
        self.used = {}
        # Timing/runtime artifacts are not inputs to the paper's scientific exhibits.
        stable = json.dumps({p: self.all_files[p] for p in science_files}, sort_keys=True, separators=(",", ":"))
        self.id = "science-sha256:" + sha(stable.encode())
        self.planned = self.json("planned.json")
        require(self.planned["experiment"]["stage"] == "production", "development outputs cannot generate paper exhibits")

    def read(self, name):
        path = (self.root / name).resolve()
        require(path.is_relative_to(self.root) and name in self.science_files,
                f"{name}: expected file absent from final scientific inventory")
        raw = path.read_bytes()
        actual = sha(raw)
        require(actual == self.all_files[name], f"{name}: production inventory digest mismatch")
        self.used[name] = actual
        return raw

    def json(self, name):
        return decode(self.read(name))

    def rows(self, name):
        return [decode(line) for line in gzip.decompress(self.read(name)).splitlines()]

    def config(self, board, ridge):
        matches = [r["dir"] for r in self.planned["configurations"] if r["board"] == board and r["ridge"] == ridge]
        require(matches == [f"configs/{board}_r{ridge:g}"], f"{board}/{ridge}: unregistered production config")
        return matches[0]

    def source(self, directory, name):
        raw = (directory / name).read_bytes()
        require(sha(raw) == self.planned["experiment"]["source"][name], f"{name}: producing source pin does not match")
        return decode(raw)


def normalize_radius(row, key):
    lo, hi, opened, status = (row[k] for k in ("L", "U", "U_unbounded", "status"))
    if status == "baseline_ambiguous":
        require(lo is None and hi is None and opened is False, f"{key}: undefined radius must not be marked unbounded")
        reason, normalized = "No guarded unique clean leader", status
    else:
        require((opened is True and status == "open" and hi is None) or
                (opened is False and hi is not None and status == ("exact" if lo == hi else "bracketed")),
                f"{key}: radius status disagrees with the reported bracket")
        reason, normalized = ("No finite upper endpoint verified" if opened else None), "defined"
    return dict(source_key=key, lower=lo, upper=hi, status=normalized, reason=reason)


def check_cp(pair, d, u, n, alpha, key):
    # Independent binomial-tail check, not a replacement for the supplied stored beta-quantile endpoints.
    lo, hi = pair
    require((lo == 0 if d == 0 else isclose(binom.sf(d - 1, n, lo), alpha, abs_tol=2e-10))
            and (hi == 1 if d + u == n else isclose(binom.cdf(d + u, n, hi), alpha, abs_tol=2e-10)),
            f"{key}: endpoints do not have the declared binomial tail probabilities")


def check_uniform(measure, rows, board, cap, n, eligible, alpha, headline):
    key = f"{board}/{cap}"
    require(measure["cap"] == cap, f"{key}: summary cap mismatch")
    if cap == 0:
        require(measure["designed_event"] == "deterministic_unedited" and measure["n"] == 0 and not rows,
                f"{key}: unexpected Monte Carlo sample at zero edits")
        return
    ids = {r["draw"] for r in rows}
    require(len(ids) == len(rows) and ids <= set(range(n)) and len({r["seed"] for r in rows}) == len(rows)
            and all(r["spent"] == cap and r["clean_leader_eligible"] == eligible for r in rows),
            f"{key}: invalid trial identifiers, edit counts or guard scope")
    d = sum(r["status"] == "overtake" for r in rows)
    non = sum(r["status"] in ("non_overtake", "non_overtake_exact_tie") for r in rows)
    u = n - d - non
    require((measure["n"], measure["D"], measure["non_overtakes"], measure["U"], measure["missing"]) ==
            (n, d, non, u, n - len(rows)), f"{key}: summary counts do not match original trial statuses")
    if eligible:
        require(measure["risk_identification"] == [d/n, (d+u)/n], f"{key}: incorrect observed risk range")
        check_cp(measure["pointwise_cp"], d, u, n, alpha/2, key)
        if headline:
            check_cp(measure["separate_family_cp"], d, u, n, alpha/len(KEYS), key)
    else:
        require(all(measure[k] is None for k in ("risk_identification", "pointwise_cp", "separate_family_cp")),
                f"{key}: reference lead is unguarded so risk estimand is undefined")


def at_cap(decision, cap, key):
    require(decision["cap"] == cap, f"{key}: targeted cap mismatch")
    return dict(status=TARGET_STATUS[decision["adjudication"]], strict_lead=decision["preserves_unique_lead"] == "yes",
                exact_tie=bool(decision["coverage"].get("exact_tie_witness", 0)), source_key=key)


def check_nominal(labels, n, cap, key):
    def floor_count(label):
        if label in ("zero", "one_edit"):
            return int(label == "one_edit")
        fraction = Fraction(label)
        return n * fraction.numerator // fraction.denominator

    require(labels and len(set(labels)) == len(labels) and all(floor_count(t) == cap for t in labels),
            f"{key}: declared nominal settings do not map to actual distinct count")


def normalize_uniform(row, key, eligible, count):
    if not eligible or row["cap"] == 0:
        return dict(source_key=key, status="not_applicable", planned=row["n"], drawn=count, confirmed=None, unknown=None,
                    adjusted_lower=None, adjusted_upper=None,
                    reason="No guarded unique clean leader" if not eligible else "Zero edits: no uniform draws")
    lo, hi = row["separate_family_cp"]
    return dict(source_key=key, status="measured", planned=row["n"], drawn=count, confirmed=row["D"], unknown=row["U"],
                adjusted_lower=lo, adjusted_upper=hi)


def check_bootstrap(summary, rows, board, ridge, manifest, planned):
    labels = Counter(r["status"] for r in rows)
    gaps = [r["min_gap"] for r in rows if r["min_gap"] is not None]
    require(len(rows) == planned and {r["draw"] for r in rows} == set(range(planned))
            and len({r["seed"] for r in rows}) == planned and all(
                r["board"] == board and r["ridge"] == ridge and r["bootstrap_unit"] == manifest["bootstrap_unit"]
                and r["groups"] == manifest["bootstrap_groups"] for r in rows),
            f"{board}: bootstrap identities, resample units or planned draws do not reconcile")
    require((summary["n"], summary["usable"], summary["unknown"], summary["overtakes"], summary["non_overtake_exact_ties"]) ==
            (planned, len(gaps), labels["unknown"], labels["overtake"], labels["non_overtake_exact_tie"]),
            f"{board}: bootstrap counts differ from per-draw records")
    p = summary["min_gap_percentiles"]
    require((p is None if not gaps else p is not None and np.allclose(p, np.quantile(gaps, [.025,.5,.975]), rtol=0, atol=1e-14)),
            f"{board}: descriptive bootstrap percentiles differ from refitted gap records")


def map_target(row):
    arms = {}
    for display, source in ARM_NAMES.items():
        r = row["arms"][source]
        status = r["status"]
        if r.get("direct_non_overtake"):
            require(display == "direct" and status != "strict_overtake", "contradicted direct-only optimum")
            arms[display] = "no_overtake"
        else:
            arms[display] = "unresolved" if status.startswith("exact_") else REFIT_STATUS[status]
    for display, source in BOUND_NAMES.items():
        ub = row["bounds"][source]
        arms[display] = "not_applicable" if ub is None else "strict_preserved" if ub < 0 else "unresolved"
    require(row["certified_non_overtake"] == any(arms[c] == "strict_preserved" for c in BOUND_NAMES),
            "row certificate is outside reported three-bound production class")
    return arms


def setup_record(snap, manifest, key, ref, inputs):
    name = SOURCE[key]
    ip = inputs[name]
    require(snap.planned["experiment"]["inputs"][name] == ip["sha256"], f"{key}: raw source hash mismatch")
    url = ip["url"].split("/")
    version = url[url.index("resolve") + 1] if "resolve" in url else url[5]
    require(len(version) == 40 and all(c in "0123456789abcdef" for c in version), f"{key}: missing version pin")
    eligible = manifest["clean_unique"]
    return dict(source_key=ref, source_version=version, unit_short=UNITS[key][1], roster=len(manifest["roster"]),
                ties=manifest["ties"], gpt_conflicted=manifest["stage_accounting"].get("inconsistent_gpt_eligible"),
                clean_leader=manifest["leader"] if eligible else None, clean_runner_up=manifest["runner_up"] if eligible else None,
                clean_gap=manifest["clean_min_leader_gap"] if eligible else None, clean_reason=manifest["baseline_status"],
                clean_gap_guard=manifest["clean_gap_guard"], clean_runner_up_sign=manifest["clean_runner_up_sign"],
                input_key=name, input_sha256=ip["sha256"])


def coverage_record(rows, manifest, ref, cap, det):
    eligible = manifest["clean_unique"]
    roster, leader = manifest["roster"], manifest["leader"]
    expected = set(roster) - {leader} if eligible else set()
    actual = set()
    projected = []
    optional = Counter()
    for r in rows:
        lead, target = r["target"]
        require(r["cap"] == cap and r["phase"] == "default_grid" and lead == leader and target not in actual,
                f"{ref}: expected one default 1% row per leader/challenger")
        actual.add(target)
        arms = map_target(r)
        opt = r["adaptive"]
        any_optional = any(a["status"] == "strict_overtake" for a in opt)
        if opt:
            optional.update(refits=sum(a["refits"] for a in opt), targets=1, witnessed_targets=int(any_optional))
        exact_tie = any(a["status"].startswith("exact_") for a in r["arms"].values())
        projected.append(dict(target=target, cap=cap, source_key=f"{ref}#cap={cap},target={target}", arms=arms,
                              exact_tie=exact_tie, direct_rich=r["direct_rich"], optional_witness=any_optional))
    require(actual == expected, f"{ref}: mismatched roster and retained target IDs: {expected ^ actual}")
    record = dict(source_key=f"{ref}#cap={cap},phase=default_grid", cap=cap,
                  status="measured" if eligible else "not_applicable", challengers=sorted(expected),
                  targets=projected, optional=dict(optional), direct_support=det["by_direct_support"])
    if eligible:
        agg = aggregate_coverage(record, cap, len(roster))
        totals = agg["totals"]
        each_coverage_matches(totals, agg["extra"], det, len(roster), ref)
    return record


def each_coverage_matches(totals, extra, det, roster, ref):
    cov, arms = det["coverage"], det["arms"]
    fields = {
        "challengers": totals["targets"], "global": totals["global"],
        "norm": totals["local"][0], "directional": totals["directional"][0],
        "added_norm_after_global": totals["local"][1],
        "added_directional_after_global_and_norm": totals["directional"][1],
        "direct_only_cannot_overtake": extra["direct_only_non_reachability"],
        "certifiers_only_resolved": totals["certificate_union"],
    }
    require(totals["targets"] == roster - 1 and all(cov[k] == v for k, v in fields.items()),
            f"{ref}: counts of eligible or certified challengers differ from the analysis summary")
    require(all(totals[k] == arms[s + "_crossings"] for k, s in ARM_NAMES.items()),
            f"{ref}: fixed-arm witness counts differ from the analysis summary")


def match_projection(data, key, human_radius, judge_radius, manifests):
    n, k = data["N"], data["K"]
    pair = (human_radius, judge_radius)
    raw_pair = [data[s]["radius"] for s in ("human", "gpt4")]
    require(all((r["lower"], r["upper"]) == (raw["L"], raw["U"]) for r, raw in zip(pair, raw_pair, strict=True)),
            f"{key}: input radius bracket disagrees with stored matched result")
    shown = (data["lower"], data["upper"], MT_STATUS[data["status"]])
    require(k == n // 200 and data["one_cell"] == 1/n and derive_difference(*pair, k) == shown,
            f"{key}: incorrect signed integer contrast or denominator")
    undefined = shown[-1] == "undefined"
    require((data["lower_unbounded"], data["upper_unbounded"]) ==
            (not undefined and shown[0] is None, not undefined and shown[1] is None),
            f"{key}: malformed signed open/undefined endpoint encoding")
    ma, mb = manifests
    require(data["shared_schedule"] and ma["roster"] == mb["roster"] and ma["schedule_sha256"] == mb["schedule_sha256"]
            and all(m["stage_accounting"]["both_response_hash"] == data["shared_response_hash"] and m["eligible_N"] == n
                    for m in (ma, mb)), f"{key}: matched production manifests differ on roster, item/answers or schedule")
    entrants = {}
    for display, raw, m in zip(("mt_expert", "mt_gpt4"), raw_pair, manifests, strict=True):
        witnessed = raw.get("best_witness")
        tied = raw.get("least_certified_challengers", [])
        label = tied[0] + (f" (+{len(tied)-1})" if len(tied) > 1 else "") if tied else None
        require(all(x in set(m["roster"]) - {m["leader"]} for x in tied)
                and (witnessed is None or witnessed["challenger"] in set(m["roster"]) - {m["leader"]}),
                f"{key}/{display}: target labels must come from the clean roster")
        entrants[display] = dict(leader=m["leader"] if m["clean_unique"] else None,
                                 best_witnessed=None if witnessed is None else witnessed["challenger"],
                                 least_certified=label, least_certified_all=tied)
    return dict(source_key=key, eligible=n, margin=k, lower=shown[0], upper=shown[1], decision=shown[2], entrants=entrants)


def build_projection(snap, analysis):
    plan = snap.source(analysis, "plan.json")
    inputs = snap.source(analysis, "inputs.json")
    primary = snap.json("headline.json")
    require(plan["primary"] == list(KEYS.values()) == [b["board"] for b in primary["five_boards"]],
            "production missing or permuting a protected board")
    n_draws, alpha, ridge = (plan[k] for k in ("draws", "alpha", "primary_ridge"))
    threshold = plan["risk_reference"]
    matched_file = "matched/primary/summary.json"
    mt = snap.json(matched_file)
    require(primary["E3"] == mt["after_extra_queries"], "headline and matched signed interval disagree")
    board, setup, coverage, manifests, uniform_grid, boot = {}, {}, {}, {}, {}, {}
    verdicts = []
    for key, h in zip(KEYS, primary["five_boards"], strict=True):
        name = KEYS[key]
        stem = snap.config(name, ridge)
        ref, summary_ref = f"{stem}/manifest.json", f"{stem}/summary.json"
        man, summ = snap.json(ref), snap.json(summary_ref)
        cap, n = h["one_percent_cap"], h["eligible_N"]
        require(n == man["eligible_N"] == summ["eligible_N"] and cap == n // 100 == summ["one_percent_cap"],
                f"{key}: headline and production config differ in board size or achieved 1% budget")
        require(name == man["board"] == summ["board"] and man["ridge"] == summ["ridge"] == ridge
                and h["bootstrap"] == summ["bootstrap"], f"{key}: wrong board or non-primary config selected")
        eligible = man["clean_unique"]
        manifests[key] = man
        det, raw_r = h["at_one_percent"], h["radius"]
        hkey = f"headline.json#five_boards/board={name}"
        radius = normalize_radius(raw_r, hkey + "/radius")
        verdict = TARGET_STATUS[det["top1_with_cross_cap_evidence"]]
        if verdict == "protected" and det["preserves_unique_lead"] == "yes":
            verdict = "strict"
        ufile = f"{stem}/uniform.jsonl.gz"
        raw_trials = snap.rows(ufile)
        trial_grid = {int(m): [] for m in summ["default_caps"]}
        for row in raw_trials:
            require(row["board"] == name and row["ridge"] == ridge and row["cap"] in trial_grid,
                    f"{ufile}: off-grid primary draw")
            trial_grid[row["cap"]].append(row)
        require(set(summ["uniform"]) == set(summ["default_caps"]), f"{ufile}: uniform trial grid incomplete")
        require(h["uniform"] == summ["uniform"][str(cap)], f"{key}: headline and grid risk differ")
        profile_grid = []
        for m, rows in sorted(trial_grid.items()):
            u = summ["uniform"][str(m)]
            source_key = f"{summary_ref}#uniform/{m}"
            check_uniform(u, rows, name, m, n_draws, eligible, alpha, m == cap)
            labels = summ["default_caps"][str(m)]
            check_nominal(labels, n, m, source_key)
            grid_det = at_cap(summ["budgets"][str(m)], m, f"{summary_ref}#budgets/{m}")
            profile_grid.append(dict(**u, source_key=source_key, drawn=len(rows), fraction=m/n,
                                     nominal=labels, targeted=grid_det))
        uniform = normalize_uniform(h["uniform"], hkey + "/uniform", eligible, len(trial_grid[cap]))
        board[key] = dict(source_key=ref, eligible=n, cap=cap, unit=UNITS[key][0], radius=radius, uniform=uniform,
                          targeted=verdict, exact_tie_at_cap=bool(det["coverage"].get("exact_tie_witness", 0)))
        setup[key] = setup_record(snap, man, key, ref, inputs)
        data_ref = f"{stem}/budgets.jsonl.gz"
        target_rows = [r for r in snap.rows(data_ref) if r["cap"] == cap]
        require(all(r["board"] == name and r["ridge"] == ridge for r in target_rows), f"{data_ref}: wrong board or ridge")
        coverage[key] = coverage_record(target_rows, man, data_ref, cap, det)
        uniform_grid[key] = profile_grid
        check_bootstrap(summ["bootstrap"], snap.rows(f"{stem}/bootstrap.jsonl.gz"), name, ridge, man, n_draws)
        boot[key] = dict(**summ["bootstrap"], source_key=f"{summary_ref}#bootstrap")
        decision = risk_decision(uniform, threshold)
        verdicts.append("supported_on_this_board" if verdict == "exposed" and decision == "below" else
                        "no_targeted_low_uniform_contrast_on_this_board" if (verdict in {"protected", "strict"} or decision == "at_or_above")
                        else "unresolved_on_this_board")
        require(verdicts[-1] == h["E2"], f"{key}: 1% decision differs from production adjudication")
    family = ("supported" if "supported_on_this_board" in verdicts else
              "rule_rejected" if set(verdicts) == {"no_targeted_low_uniform_contrast_on_this_board"} else "unresolved")
    require(family == primary["E2"], "E2 family status differs from production")
    matched = match_projection(mt, matched_file, *(board[k]["radius"] for k in ("mt_expert", "mt_gpt4")),
                               (manifests["mt_expert"], manifests["mt_gpt4"]))
    variants = {}
    for variant in plan["mt_extra_order"]:
        path = f"matched/{variant}/summary.json"
        data = mt if variant == "primary" else snap.json(path)
        raw = [data[s]["radius"] for s in ("human", "gpt4")]
        radii = [normalize_radius(r, f"{path}#{name}/radius") for r, name in zip(raw, ("human", "gpt4"), strict=True)]
        if variant == "primary":
            normalized = matched
        else:
            mm = [snap.json(f"{snap.config(KEYS[key] + '-' + variant, ridge)}/manifest.json") for key in ("mt_expert", "mt_gpt4")]
            normalized = match_projection(data, path, *radii, mm)
        variants[variant] = dict(**normalized, inputs=radii, inconsistent_eligible=data["inconsistent_eligible"],
                                 inconsistent_excluded=data["inconsistent_excluded"], query_steps=len(data["query_log"]),
                                 query_stop=data["query_stop"], pairs=data["common_pair_diagnostic"])
    require(sum(v["query_steps"] for v in variants.values()) == primary["matched_query_count_total"] <= plan["mt_extra_total"],
            "matched query allocation does not reconcile with production headline and plan")
    # Preserve equal-grid sensitivity evidence separately from directed MT queries.
    all_config_path = "all_config_summaries.json"
    configs = snap.json(all_config_path)
    expected_configs = {(c["board"], c["ridge"]) for c in snap.planned["configurations"]}
    seen, sens = set(), []
    for c in configs:
        name, penalty = c["board"], c["ridge"]
        key = (name, penalty)
        require(key in expected_configs and key not in seen, f"{all_config_path}: unexpected or duplicate configuration {key}")
        seen.add(key)
        if c["primary"] and name != "arena":
            continue
        ref = f"{all_config_path}#board={name},ridge={penalty:g}"
        man = snap.json(f"{snap.config(name, penalty)}/manifest.json")
        cap, n = c["one_percent_cap"], c["eligible_N"]
        require(name == man["board"] and penalty == man["ridge"] and n == man["eligible_N"] and cap == n // 100,
                f"{ref}: wrong sensitivity settings")
        u = c["uniform"][str(cap)]
        if man["clean_unique"] and cap > 0:
            check_cp(u["pointwise_cp"], u["D"], u["U"], u["n"], alpha/2, ref)
        sens.append(dict(source_key=ref, board=name, ridge=penalty, eligible=n, cap=cap,
                         leader=man["leader"] if man["clean_unique"] else None, uniform=u,
                         targeted=at_cap(c["budgets"][str(cap)], cap, ref + f"/budgets/{cap}"),
                         radius=normalize_radius(c["radius_after_default_grid"], ref + "/radius_after_default_grid"),
                         bootstrap=c["bootstrap"]))
    require(seen == expected_configs, f"{all_config_path}: missing declared production sensitivity grid")
    result = dict(schema=1, snapshot=snap.id, boards=board, matched=matched,
                  uniform_method=dict(one_sided_level=1-alpha/len(KEYS), decision_threshold=threshold,
                                      method="Clopper–Pearson exact binomial limits, Bonferroni .05/5 per tail"),
                  tables=dict(setup=setup, coverage=coverage),
                  supplement=dict(uniform_grid=uniform_grid, bootstrap=boot, matched=variants, sensitivity=sens),
                  provenance=dict(inventory_sha256=snap.inventory_sha, input_sha256=snap.planned["experiment"]["inputs"],
                                  producer_sha256=snap.planned["experiment"]["source"], plot_source_sha256=snap.used))
    validate(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("production", type=Path, help="completed production result folder with inventory.json")
    parser.add_argument("projection", type=Path)
    parser.add_argument("--analysis", type=Path, default=Path("analysis"), help="analysis directory with the pinned plan.json and inputs.json")
    args = parser.parse_args()
    out = build_projection(Snapshot(args.production), args.analysis)
    args.projection.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.projection, out)


if __name__ == "__main__":
    main()
