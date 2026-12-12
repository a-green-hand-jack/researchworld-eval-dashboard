"""Independent design check, not the study's result pipeline.

Usage: python review/check_score_semantics.py HELM.json CONTENTS.parquet MMLU-README.md
Inputs and hashes are documented in review/brief-v1.md.
"""

from argparse import ArgumentParser
from fractions import Fraction
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata
import yaml


def helm_lattice_check(helm_path, mmlu_readme):
    rows = json.loads(helm_path.read_text())["rows"]
    cell_rows = [row[2:] for row in rows]
    x = np.array([[cell["value"] for cell in row] for row in cell_rows])
    subjects = [cell["run_spec_names"][0].split("subject=")[1].split(",")[0]
                for cell in cell_rows[0]]
    card = yaml.safe_load(mmlu_readme.read_text().split("---", 2)[1])
    sizes = {config["config_name"]: split["num_examples"]
             for config in card["dataset_info"] for split in config["splits"]
             if split["name"] == "test"}
    ns = np.array([sizes[s] for s in subjects])
    scaled = x * ns
    counts = np.rint(scaled).astype(int)
    err = np.max(abs(scaled - counts))
    assert err < 1e-10
    print(f"HELM: {x.shape}; test sizes {min(ns)}–{max(ns)}; max count error {err:.3g}")

    def rational_scores(count_row):
        return [Fraction(int(c), int(n)) for c, n in zip(count_row, ns)]

    m = len(ns)
    scores = [rational_scores(row) for row in counts]
    sums = list(map(sum, scores))
    medians = [sorted(row)[m // 2] for row in scores]
    borda = rankdata(counts, axis=0, method="average").sum(axis=1)
    best_rank = np.min([rankdata([-v for v in a], method="min")
                        for a in (sums, medians, borda)], axis=0)
    cohort = np.flatnonzero((best_rank > 1) & (best_rank <= 20))
    print(f"HELM review check cohort: {len(cohort)} nonleaders in top-20 union")
    print("cap(pp) | changed mean K | changed median K | changed pair ordering")
    for cap in (0, 1, 2, 5, 10, 20, 30, 50, 100):
        delta = Fraction(cap, 100)
        changed = np.zeros(3, dtype=int)
        for i in cohort:
            row = scores[i]
            gap = max(sums) - sums[i]
            t = max(medians)
            s = (m + 1) // 2 - sum(v > t for v in row)
            continuous = [min(1, v + delta) for v in row]
            quantized = rational_scores(np.minimum(ns, counts[i] + ns * cap // 100))

            def optimal_pair(endpoints):
                gains = sorted((u - v for u, v in zip(endpoints, row)), reverse=True)
                total = Fraction(0)
                mean_k = float("inf")
                for k, gain in enumerate(gains, 1):
                    total += gain
                    if total > gap:
                        mean_k = k
                        break
                median_k = s if sum(v <= t < u for u, v in zip(endpoints, row)) >= s else float("inf")
                return mean_k, median_k, (mean_k > median_k) - (mean_k < median_k)

            changed += np.not_equal(optimal_pair(continuous), optimal_pair(quantized))
        print(cap, *changed, sep=" | ")


def open_scale_check(open_path):
    table = pd.read_parquet(open_path)
    print("Open LLM: diagnostic of a clipped component-level chance correction")
    print("task | zero displays | fitted b | max abs residual (unit scale)")
    for task in ("IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"):
        raw = table[task + " Raw"].to_numpy()
        display = table[task].to_numpy() / 100
        keep = (display > 1e-6) & (display < 1 - 1e-6)
        b = np.median((raw[keep] - display[keep]) / (1 - display[keep]))
        fitted = np.maximum(0, (raw - b) / (1 - b))
        print(task, np.count_nonzero(display == 0), f"{b:.6g}",
              f"{np.max(abs(display - fitted)):.6g}", sep=" | ")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for name in ("helm", "open_llm", "mmlu_readme"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    helm_lattice_check(args.helm, args.mmlu_readme)
    open_scale_check(args.open_llm)
