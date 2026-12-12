"""Metadata-only concentration check for the proposed equal-task, equal-row MAE.

Pass a directory with the seven pinned OpenLLM *_models.jbl sidecars from
socialfoundations/benchmark-prediction at 55faff496947789f94e6b5908c77cbc3e84f81ad.
Load only those trusted sidecars, not response matrices. This is a planning
calculation, not an estimate of publisher dependence, power, or performance.
"""

import argparse
from collections import Counter
from pathlib import Path

import joblib


BENCHMARKS = (
    "arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sidecars", type=Path)
    args = parser.parse_args()
    macro = Counter()
    print("benchmark\trows\tpublishers\tinverse_weight_concentration\tmax_group\tmax_share")
    for task in BENCHMARKS:
        ids = {model.strip().casefold() for model in joblib.load(args.sidecars / f"{task}_models.jbl")}
        if "gpt2" in ids:
            ids.remove("gpt2")
            ids.add("openai-community/gpt2")
        groups = Counter(model.split("/", 1)[0] for model in ids)
        w = Counter({g: n / len(ids) for g, n in groups.items()})
        macro.update({g: share / len(BENCHMARKS) for g, share in w.items()})
        report(task, len(ids), w)
    report("equal-task macro", "NA", macro)


def report(task, n, weights):
    group, share = weights.most_common(1)[0]
    inverse_concentration = 1 / sum(w**2 for w in weights.values())
    print(f"{task}\t{n}\t{len(weights)}\t{inverse_concentration:.3f}\t{group}\t{share:.4f}")


if __name__ == "__main__":
    main()
