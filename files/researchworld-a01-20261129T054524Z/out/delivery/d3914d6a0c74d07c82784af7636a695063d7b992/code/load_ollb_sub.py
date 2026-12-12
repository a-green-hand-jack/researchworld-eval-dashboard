"""Load the Open LLM Leaderboard per-model results as two boards on the same models: the six benchmarks (m = 6)
and their 37 disjoint leaf sub-tasks (m = 37). Both are raw accuracies in points (0-100), read from the pinned
`results` dataset (sha aa81ecc38fdc5708254b833923368970efdf5ef5), not from `contents`, so that the two
granularities come from the same files. The contents table gives the official ranking and the entry filter.

Leaves: BBH (24 subtasks, acc_norm), MATH hard (7 subject subtasks, exact_match), MUSR (3, acc_norm), GPQA (the
group score, acc_norm; its three variant subsets overlap, so they are not used as separate leaves), IFEval (the
mean of prompt-level and instruction-level strict accuracy, the definition that reproduces contents' IFEval
Raw for the median entry), MMLU-PRO (acc). Benchmarks: the group score of each (IFEval, BBH, MATH, GPQA, MUSR,
MMLU-PRO); the group of each leaf is kept in `leaf_group` for bundled plans.

Entries are the main slice of `contents` (merged, flagged and not-on-hub dropped); duplicate rows are kept as
separate entries, as in load_ollb.py. An entry whose results file lacks a key is dropped and counted.
Run as a script to print the board sizes and the reproduction check against contents' Raw columns.
"""
import glob
import json
import os

import numpy as np
import pandas as pd

from load_ollb import load as load_contents

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("OLLB_RESULTS", "/hutian/work/data/ollb_results_git")
BBH = ["boolean_expressions", "causal_judgement", "date_understanding", "disambiguation_qa", "formal_fallacies",
       "geometric_shapes", "hyperbaton", "logical_deduction_five_objects", "logical_deduction_seven_objects",
       "logical_deduction_three_objects", "movie_recommendation", "navigate", "object_counting",
       "penguins_in_a_table", "reasoning_about_colored_objects", "ruin_names",
       "salient_translation_error_detection", "snarks", "sports_understanding", "temporal_sequences",
       "tracking_shuffled_objects_five_objects", "tracking_shuffled_objects_seven_objects",
       "tracking_shuffled_objects_three_objects", "web_of_lies"]
MATH = ["algebra", "counting_and_prob", "geometry", "intermediate_algebra", "num_theory", "prealgebra",
        "precalculus"]
MUSR = ["murder_mysteries", "object_placements", "team_allocation"]

BENCHMARKS = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
LEAVES = (["IFEval"] + [f"BBH/{k}" for k in BBH] + [f"MATH/{k}" for k in MATH] + ["GPQA"]
          + [f"MUSR/{k}" for k in MUSR] + ["MMLU-PRO"])


def _leaf_values(r):
    """Leaf scores of one results file, in LEAVES order, as fractions; None if a key is missing."""
    try:
        v = [0.5 * (r["leaderboard_ifeval"]["prompt_level_strict_acc,none"]
                    + r["leaderboard_ifeval"]["inst_level_strict_acc,none"])]
        v += [r[f"leaderboard_bbh_{k}"]["acc_norm,none"] for k in BBH]
        v += [r[f"leaderboard_math_{k}_hard"]["exact_match,none"] for k in MATH]
        v += [r["leaderboard_gpqa"]["acc_norm,none"]]
        v += [r[f"leaderboard_musr_{k}"]["acc_norm,none"] for k in MUSR]
        v += [r["leaderboard_mmlu_pro"]["acc,none"]]
    except KeyError:
        return None
    return v


def _bench_values(r):
    try:
        return [0.5 * (r["leaderboard_ifeval"]["prompt_level_strict_acc,none"]
                       + r["leaderboard_ifeval"]["inst_level_strict_acc,none"]),
                r["leaderboard_bbh"]["acc_norm,none"], r["leaderboard_math_hard"]["exact_match,none"],
                r["leaderboard_gpqa"]["acc_norm,none"], r["leaderboard_musr"]["acc_norm,none"],
                r["leaderboard_mmlu_pro"]["acc,none"]]
    except KeyError:
        return None


def _se(x):
    """A reported stderr as a float; 'N/A' or a missing value is nan."""
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def _ifeval_se(r):
    """Stderr of the IFEval score (the mean of prompt- and instruction-level strict accuracy). The two are
    correlated, so the triangle bound (se_prompt + se_inst) / 2 is used; if the instruction-level stderr is N/A,
    the prompt-level one."""
    p = _se(r["leaderboard_ifeval"]["prompt_level_strict_acc_stderr,none"])
    i = _se(r["leaderboard_ifeval"]["inst_level_strict_acc_stderr,none"])
    return p if np.isnan(i) else 0.5 * (p + i)


def _leaf_se(r):
    """Leaf standard errors of one results file, in LEAVES order, as fractions; nan where not reported."""
    try:
        v = [_ifeval_se(r)]
        v += [_se(r[f"leaderboard_bbh_{k}"]["acc_norm_stderr,none"]) for k in BBH]
        v += [_se(r[f"leaderboard_math_{k}_hard"]["exact_match_stderr,none"]) for k in MATH]
        v += [_se(r["leaderboard_gpqa"]["acc_norm_stderr,none"])]
        v += [_se(r[f"leaderboard_musr_{k}"]["acc_norm_stderr,none"]) for k in MUSR]
        v += [_se(r["leaderboard_mmlu_pro"]["acc_stderr,none"])]
    except KeyError:
        return [np.nan] * len(LEAVES)
    return v


def _bench_se(r):
    """Stderr of each benchmark group score, in BENCHMARKS order, as fractions; nan where not reported."""
    try:
        return [_ifeval_se(r), _se(r["leaderboard_bbh"]["acc_norm_stderr,none"]),
                _se(r["leaderboard_math_hard"]["exact_match_stderr,none"]),
                _se(r["leaderboard_gpqa"]["acc_norm_stderr,none"]), _se(r["leaderboard_musr"]["acc_norm_stderr,none"]),
                _se(r["leaderboard_mmlu_pro"]["acc_stderr,none"])]
    except KeyError:
        return [np.nan] * len(BENCHMARKS)


def load(slice="main", root=ROOT):
    contents = load_contents(slice=slice)
    meta = contents["meta"]
    pos, names, leaves, benches, dropped = [], [], [], [], 0
    leaf_se, bench_se = [], []
    for i, name in enumerate(contents["models"]):
        files = sorted(glob.glob(os.path.join(root, name, "results_*.json")))
        if not files:
            dropped += 1
            continue
        with open(files[-1]) as f:
            r = json.load(f)["results"]
        lv, bv = _leaf_values(r), _bench_values(r)
        if lv is None or bv is None:
            dropped += 1
            continue
        pos.append(i)
        names.append(name)
        leaves.append(lv)
        benches.append(bv)
        leaf_se.append(_leaf_se(r))
        bench_se.append(_bench_se(r))
    leaf_group = np.array([0] + [1] * len(BBH) + [2] * len(MATH) + [3] + [4] * len(MUSR) + [5])
    return {"leaves": 100.0 * np.array(leaves), "leaf_names": LEAVES, "leaf_group": leaf_group,
            "leaf_se": 100.0 * np.array(leaf_se, dtype=float),
            "benchmarks": 100.0 * np.array(benches), "bench_names": BENCHMARKS,
            "bench_se": 100.0 * np.array(bench_se, dtype=float),
            "models": names, "meta": meta.iloc[pos].reset_index(drop=True), "dropped": dropped, "top": 100.0}


if __name__ == "__main__":
    d = load()
    print("entries", len(d["models"]), "dropped", d["dropped"])
    print("benchmarks", d["benchmarks"].shape, "leaves", d["leaves"].shape, "leaf_group sizes",
          np.bincount(d["leaf_group"]).tolist())
    for j, nm in enumerate(d["bench_names"]):
        print(f"{nm:12s} mean {d['benchmarks'][:, j].mean():7.2f}  sd {d['benchmarks'][:, j].std():6.2f}")
