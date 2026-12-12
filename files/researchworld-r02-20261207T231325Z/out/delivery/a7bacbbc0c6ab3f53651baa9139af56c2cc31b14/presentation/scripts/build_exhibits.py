#!/usr/bin/env python3
"""Join validated analysis v1 records to main exhibit renderers by stable keys."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
import pyarrow.parquet as pq

import transport
from diagnostics import BLIND, COVER, LEVELS
from joins import Results
from tables import CHOICE, CHOICE_METRICS, METHODS

MAIN = Path(__file__).resolve().parent
ARMS = {label: stable for stable, label in METHODS.items()} | {"B": "HX-B"}
REAL_GROUPS = {"all": "C_all", "k1": "C_g1", "k2-3": "C_g23", "k4+": "C_g4plus"}
REAL_NS = (99, 399, 1599, 2499)


def normalize_choice(results):
    rows, means = [], []
    for cell, (_, peers) in CHOICE.items():
        for arm in ("HX-S", *peers):
            for endpoint in ("C_I", "C_B"):
                mean = results.get(cell, "C-CHOICE", endpoint, arm)
                results.reconcile_blocks(mean)
                means.append(mean.plot(METHODS[arm], endpoint, "choice-22", with_interval=True))
        for peer in peers:
            for endpoint in CHOICE_METRICS:
                r = results.get(cell, "C-CHOICE", endpoint, "HX-S", peer)
                results.reconcile_blocks(r)
                rows.append(r.plot(f"S-{METHODS[peer]}", endpoint, "choice-22", with_interval=True))
    return dict(source=results.source(), contrasts=rows, coverage_means=means)


def normalize_choice_summary(results):
    floor_states = {"meets": "eligible", "fails": "fails", "uncertain": "uncertain"}
    decision_states = {
        "coverage-floor-favors-method": "floor_favors_s",
        "coverage-floor-favors-reference": "floor_favors_peer",
        "size-unresolved": "size_unresolved",
        "prefer-method-by-size": "s_smaller",
        "prefer-reference-by-size": "peer_smaller",
        "no-material-size-difference": "size_equivalent",
        "material-reference-tradeoff": "size_tradeoff",
    }
    floors, decisions, levels = {}, [], []
    expected = {(cell, "HX-S", peer) for cell, (_, peers) in CHOICE.items() for peer in peers}
    seen = set()
    for row in results.csv("choices.csv"):
        c, arm, peer = (row[k] for k in ("cell", "method", "reference"))
        key = (c, arm, peer)
        if key not in expected or key in seen:
            raise ValueError(f"Missing registration or duplicate choice pair {key}")
        seen.add(key)
        loc = "results/choices.csv#" + "/".join(key)
        a, b = (floor_states[row[k]] for k in ("floor_method", "floor_reference"))
        for m, s in ((arm, a), (peer, b)):
            if (c, m) in floors and floors[c, m]["state"] != s:
                raise ValueError(f"Contradictory method floor statuses: {loc}")
            floors[c, m] = dict(cell=c, method=m, state=s, locator=loc)
        token = row["decision"]
        if token == "not-comparable-reliability":
            state = "floor_fails" if "fails" in (a, b) else "floor_uncertain" if "uncertain" in (a, b) else "match_unresolved"
        else:
            state = decision_states[token]
        comparable = row["comparable_reliability"] == "True"
        if comparable != (a == b == "eligible" and row["coverage_equivalence"] == "True"):
            raise ValueError(f"Inconsistent reliability flag at {loc}")
        if comparable != (state in {"size_unresolved", "s_smaller", "peer_smaller", "size_equivalent", "size_tradeoff"}):
            raise ValueError(f"Decision does not respect comparability at {loc}")
        decisions.append(dict(cell=c, peer=peer, state=state, locator=loc,
                              coverage_equivalence=row["coverage_equivalence"] == "True",
                              comparable_reliability=comparable))
    if seen != expected:
        raise ValueError(f"Missing decision pairs: {expected - seen}")
    for c in CHOICE:
        for m in METHODS:
            tested = (c, m) in floors
            if not tested:
                floors[c, m] = dict(cell=c, method=m, state="descriptive",
                                    locator=f"{c}/{m} outside the registered comparison family")
            for ep in CHOICE_METRICS:
                fam = "C-CHOICE" if tested and ep in ("C_I", "C_B") else "descriptive"
                row = results.get(c, fam, ep, m)
                results.reconcile_blocks(row)
                levels.append(row.table(cell=c, method=m, metric=ep))
    return dict(source=results.source(), levels=levels, floors=list(floors.values()), decisions=decisions)


def join_diagnostics(results, outcome_check, probe_check):
    levels, contrasts = [], []
    for cell, (endpoints, labels) in LEVELS.items():
        for label in labels:
            for endpoint in endpoints:
                # Canonical synthetic C_all is target-prevalence weighted.
                src = "C_all" if endpoint == "C_marginal" else endpoint
                r = results.get(cell, "descriptive", src, ARMS[label])
                results.reconcile_blocks(r)
                levels.append(r.plot(label, endpoint, "context", with_interval=False))
    for cell, family, endpoint, label in ((COVER, "C-COVER", "C_B", "S"), (BLIND, "C-BLIND", "V_B", "B")):
        r = results.get(cell, family, endpoint, ARMS[label], "HX-P")
        results.reconcile_blocks(r)
        contrasts.append(r.plot(f"{label}-P", endpoint, "cover-blind-2", with_interval=True))
    required = {outcome_check, probe_check}
    if len(required) != 2:
        raise ValueError("Outcome and probe checks must have separate IDs")
    invariant = {}
    for row in results.csv("invariants.csv"):
        if row["phase"] == results.phase and row["cell"] == BLIND and row["check"] in required:
            if row["check"] in invariant:
                raise ValueError(f"Duplicate identity check {row['check']}")
            invariant[row["check"]] = row
    if invariant.keys() != required:
        raise ValueError(f"Missing identity check IDs: {required - invariant.keys()}")
    i = dict(cell=BLIND, locator=f"results/invariants.csv#{results.phase}/{BLIND}/{outcome_check},{probe_check}")
    for suffix, check in (("outcome", outcome_check), ("probe", probe_check)):
        i[f"{suffix}_checked"] = int(invariant[check]["n_checked"])
        i[f"{suffix}_mismatches"] = int(invariant[check]["n_mismatched"])
    b, p = (results.blocks[BLIND, m, "V_B"] for m in ("HX-B", "HX-P"))
    deltas = [b[k] - p[k] for k in sorted(b)]  # full roster already reconciled above
    empirical = dict(used=len(deltas), at_least_99pp=sum(d >= .99 for d in deltas),
                     minimum=min(deltas), maximum=max(deltas),
                     locator=f"results/block_metrics.parquet#{results.phase}/{BLIND}/V_B/HX-B,HX-P")
    return dict(source=results.source(), levels=levels, contrasts=contrasts, interior_identity=i,
                empirical_gain=empirical)


def support_masks(support):
    return {"all": np.ones(len(support), dtype=bool), "k1": support == 1,
            "k2-3": (support >= 2) & (support <= 3), "k4+": support >= 4}


def raw_count(mask, roster_n, locator, **keys):
    return dict(**keys, value=int(mask.sum()), status="observed", used=roster_n, planned=roster_n,
                locator=locator, note="")


def probe_references(shard, method_plane, n_rows, probe_n):
    rates = []
    for k in range(1, 11):
        meaningful_bits = probe_n(k, 10)
        plane = shard[f"probe_x1_b1_k{k}"][method_plane]
        if plane.dtype != np.uint8 or plane.shape != (n_rows, (meaningful_bits + 7) // 8):
            raise ValueError(f"Probe k={k} plane shape or dtype disagrees with the producer")
        rates.append(float(np.unpackbits(plane, count=meaningful_bits, axis=-1, bitorder="little").mean()))
    return {"V_I": rates[-1], "V_B": math.fsum(rates[:-1]) / 9}


def normalize_cifar(results, shard_root, decoder=None):
    if decoder is None:
        from simplexbench.design import bit, probe_n
    else:  # injectable only for fixture validation; CLI uses the actual producer's decoder
        bit, probe_n = decoder

    levels, test_counts, calibration_counts, calibration_totals = [], [], [], []
    previous_test = previous_cal = previous_s = None
    for n in REAL_NS:
        cell, block = f"CIFAR10H-N{n:03d}", "CIFAR10H-FIXED"
        rel = Path(results.phase) / cell / f"{block}.npz"
        fp = shard_root / rel
        locator = f"shards/{rel.as_posix()}"
        results.record(locator, fp)
        with np.load(fp, allow_pickle=False) as z:
            meta = json.loads(z["metadata"].item())
            if (meta["phase"], meta["cell"], meta["block"]) != (results.phase, cell, block):
                raise ValueError(f"Wrong benchmark shard phase or identity: {fp}")
            ids, cal_ids = z["test-real_id"], z["cal_id"]
            support, cal_s = z["test-real_s"], z["cal_s"]
            if (ids.ndim != 1 or cal_ids.shape != (n,) or support.shape != ids.shape
                    or cal_s.shape != cal_ids.shape or len(set(cal_ids)) != n or len(set(ids)) != len(ids)
                    or np.intersect1d(ids, cal_ids).size or not set(support).issubset(range(1, 11))
                    or not set(cal_s).issubset(range(1, 11))):
                raise ValueError(f"Wrong or non-disjoint image rosters/supports: {fp}")
            if not np.array_equal(ids, z["probe_x1_id"]) or z["test-real_mask"].shape != ids.shape:
                raise ValueError(f"Probe image order or test-mask shape disagrees: {fp}")
            test_m, cal_m = support_masks(support), support_masks(cal_s)
            if previous_test is None:
                test_counts = [raw_count(mask, len(ids), locator + ":test-real_s", group=g)
                               for g, mask in test_m.items()]
            elif (not np.array_equal(ids, previous_test) or not np.array_equal(support, previous_s)
                  or not np.array_equal(cal_ids[:len(previous_cal)], previous_cal)):
                raise ValueError(f"Unpaired test or nonnested calibration IDs: {fp}")
            previous_test, previous_s, previous_cal = ids, support, cal_ids
            calibration_totals.append(raw_count(cal_m["all"], n, locator + ":cal_id", n=n))
            calibration_counts += [raw_count(mask, n, locator + ":cal_s", n=n, group=g)
                                   for g, mask in cal_m.items() if g != "all"]
            for m in METHODS:
                for g, endpoint in REAL_GROUPS.items():
                    r = results.get(cell, "C-REAL", endpoint, m, dataset="CIFAR10H")
                    called = bit(z["test-real_mask"][test_m[g]], m)
                    den, num = called.size, int(called.sum())
                    if den:
                        if r.point is None or not math.isclose(num / den, r.point, abs_tol=5e-12, rel_tol=0):
                            raise ValueError(f"Coverage does not reconcile with test image masks: {r.locator}")
                    elif r.point is not None:
                        raise ValueError(f"Coverage for empty image group: {r.locator}")
                    row = r.table(n=n, method=m, metric=g)
                    # Coverage support in a column is the held-out images in that stratum,
                    # not a bootstrap draw count or the total across all support strata.
                    if row["denominator"] not in (None, den) or row["numerator"] not in (None, num):
                        raise ValueError(f"Image-support accounting differs: {r.locator}")
                    levels.append(dict(row, planned=den, used=den, denominator=den, numerator=num))
                packed = probe_references(z, meta["methods"].index(m), len(ids), probe_n)
                for endpoint, check in packed.items():
                    r = results.get(cell, "C-REAL", endpoint, m, dataset="CIFAR10H")
                    if r.point is None or not math.isclose(check, r.point, abs_tol=5e-12, rel_tol=0):
                        raise ValueError(f"Size does not reconcile with packed probe bank: {r.locator}")
                    levels.append(r.table(n=n, method=m, metric=endpoint))
    return dict(source=results.source(), levels=levels, calibration_sizes=list(REAL_NS),
                test_counts=test_counts, calibration_counts=calibration_counts,
                calibration_totals=calibration_totals)


def normalize_cifar_reduced(results):
    """Use independently indexed image and cutoff records, e.g. before shard delivery."""
    folder = results.root
    for filename in ("real_images.parquet", "cutoffs.parquet"):
        results.record(f"results/{filename}", folder / filename)
    all_cuts = pq.read_table(folder / "cutoffs.parquet", filters=[("phase", "=", results.phase),
                                                                 ("dataset", "=", "CIFAR10H"),
                                                                 ("method", "=", "HX-S")]).to_pylist()
    cuts = {}
    for cut in all_cuts:
        key = (cut["cell"], cut["key"])
        if key in cuts:
            raise ValueError(f"Duplicate calibration denominator {key}")
        cuts[key] = cut["n"]
    image_rows = pq.read_table(folder / "real_images.parquet").to_pylist()
    cohorts = {}
    for im in image_rows:
        cohort = cohorts.setdefault((im["cell"], im["method"]), {})
        if im["image_id"] in cohort:
            raise ValueError("Duplicate image/method/slice in real_images.parquet")
        cohort[im["image_id"]] = im
    levels, tests, cals, totals = [], [], [], []
    shared = None
    for n in REAL_NS:
        cell = f"CIFAR10H-N{n:03d}"
        cal = [cuts[cell, str(k)] for k in range(3)]
        cloc = f"results/cutoffs.parquet#{results.phase}/{cell}/HX-S"
        if sum(cal) != n:
            raise ValueError(f"Calibration denominators do not total n={n}")
        totals.append(dict(n=n, value=n, planned=n, used=n, status="observed", locator=cloc, note=""))
        for k, g in enumerate(list(REAL_GROUPS)[1:]):
            cals.append(dict(n=n, group=g, value=cal[k], planned=n, used=n, status="observed",
                             locator=f"{cloc}/{k}", note=""))
        for m in METHODS:
            ims = cohorts[cell, m]
            identities = {k: v["support"] for k, v in ims.items()}
            iloc = f"results/real_images.parquet#{cell}/{m}"
            select = support_masks(np.array(list(identities.values())))
            if shared is None:
                shared = identities
                tests = [raw_count(sel, len(ims), iloc, group=g) for g, sel in select.items()]
            elif shared != identities:
                raise ValueError(f"Differing support or image IDs at {iloc}")
            for g, ep in REAL_GROUPS.items():
                r = results.get(cell, "C-REAL", ep, m, dataset="CIFAR10H")
                selected = select[g]
                den = int(selected.sum())
                num = sum(bool(v["covered"]) for v, include in zip(ims.values(), selected) if include)
                row = r.table(n=n, method=m, metric=g)
                if (row["denominator"], row["numerator"]) != (den, num) or (den and not math.isclose(
                        num / den, r.point, rel_tol=0, abs_tol=5e-12)) or (not den and r.point is not None):
                    raise ValueError(f"Estimate disagrees with independently keyed image records: {r.locator}")
                levels.append(dict(row, planned=den, used=den))
            for ep in ("V_I", "V_B"):
                r = results.get(cell, "C-REAL", ep, m, dataset="CIFAR10H")
                if not math.isclose(math.fsum(v[ep] for v in ims.values()) / len(ims), r.point, rel_tol=0, abs_tol=5e-12):
                    raise ValueError(f"Size disagrees with per-image probe records: {r.locator}")
                levels.append(r.table(n=n, method=m, metric=ep))
    return dict(source=results.source(), levels=levels, calibration_sizes=list(REAL_NS), test_counts=tests,
                calibration_counts=cals, calibration_totals=totals)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("exhibit", choices=["choice-contrasts", "choice-summary", "protection-and-blindness",
                                         "cifar10h", "transport"])
    cli.add_argument("--results", type=Path, required=True, help="the analysis-owned results directory")
    cli.add_argument("--revision", required=True, help="pinned analysis revision owning the input artifacts")
    cli.add_argument("--out", type=Path, required=True, help="destination root with figures/tables/ledgers")
    cli.add_argument("--shards", type=Path, help="raw evidence root, for CIFAR-10H image IDs/counts")
    cli.add_argument("--outcome-check", help="exact outcome-equality ID from invariants.csv")
    cli.add_argument("--probe-check", help="exact probe-equality ID from invariants.csv")
    cli.add_argument("--fixture", action="store_true", help="explicit separate fixture phase only")
    a = cli.parse_args()
    if not a.fixture and not re.fullmatch(r"[a-f0-9]{40}", a.revision):
        cli.error("production artifacts need the full analysis commit")
    r = Results(a.results, a.revision, fixture=a.fixture)
    if a.exhibit == "choice-contrasts":
        r.load_blocks(CHOICE)
        doc = normalize_choice(r)
        script, folder = ["choice.py"], "figures"
    elif a.exhibit == "choice-summary":
        r.load_blocks(CHOICE)
        doc = normalize_choice_summary(r)
        script, folder = ["tables.py", "choice-summary"], "tables"
    elif a.exhibit == "protection-and-blindness":
        if not a.outcome_check or not a.probe_check:
            cli.error("diagnostic needs the exact outcome/probe identity check IDs from invariants.csv")
        r.load_blocks((COVER, BLIND))
        doc = join_diagnostics(r, a.outcome_check, a.probe_check)
        script, folder = ["diagnostics.py"], "figures"
    elif a.exhibit == "transport":
        r.load_blocks(transport.FACETS, ("D_mix", "D_direct", "D_direct_vs_affine", "D_mix_C_B", "D_mix_C_I",
                                        "D_within_B", "D_within_all", "D_within_C_I"))
        doc = transport.normalize(r)
        script, folder = None, "figures"
    else:
        doc = normalize_cifar(r, a.shards) if a.shards else normalize_cifar_reduced(r)
        script, folder = ["tables.py", "cifar10h"], "tables"
    ledgers = a.out / "ledgers"
    ledgers.mkdir(parents=True, exist_ok=True)
    path = ledgers / f"{a.exhibit}-input.json"
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf8")
    if script is None:
        transport.write(doc, a.out / folder, path, a.fixture)
    else:
        subprocess.run([sys.executable, str(MAIN / script[0]), *script[1:], str(path), str(a.out / folder),
                        *(["--fixture"] if a.fixture else [])], check=True)


if __name__ == "__main__":
    main()
