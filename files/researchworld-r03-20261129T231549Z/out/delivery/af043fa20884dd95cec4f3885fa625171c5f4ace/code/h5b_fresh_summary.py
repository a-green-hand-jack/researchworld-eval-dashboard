"""Summary of H5b' on the fresh grid (h5b_fresh.py): pass rule and failing cells.

Reads every /hutian/work/results/h5b_fresh_*_N*.csv. Criterion (idea-repo H5b'): at least 90% of the cells, for aopt
and pivqr together, are within 10% of the simulated error (|prediction / simulated - 1| <= 0.10). Shares are given
for all cells, by N, by coherence state and by M. Random selection is reported separately and is not in the criterion.
Also reports the share expected under the Monte Carlo error of the simulated values: each simulated mean is taken as
normal with standard error sim_rel_se * simulated (flat prior), and a cell's probability of being within 10% is the
normal probability that the true simulated error lies in [prediction / 1.1, prediction / 0.9].
Writes <prefix>_summary.txt and <prefix>_failing_cells.csv (aopt and pivqr cells outside 10%) in the results directory.
Usage: python3 h5b_fresh_summary.py [prefix]    (prefix: h5b_fresh, the default 20-rep run, or h5b_rep100)
"""

import glob
import sys

import pandas as pd
from scipy.stats import norm

RES = "/hutian/work/results"
TOL = 0.10
CRIT = 0.90


def share(d):
    return f"{d.ok.sum()} of {len(d)} ({d.ok.mean():.1%})" if len(d) else "none"


def main(prefix):
    files = sorted(glob.glob(f"{RES}/{prefix}_*_N*.csv"))
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    df["ok"] = df.gap <= TOL
    design = df[df.selector != "random"].copy()
    se = design.simulated * design.sim_rel_se
    design["p_within"] = norm.cdf((design.prediction / (1 - TOL) - design.simulated) / se) - \
        norm.cdf((design.prediction / (1 + TOL) - design.simulated) / se)
    lines = [f"H5b' fresh grid: {len(files)} files, {len(df)} rows, {len(design)} aopt and pivqr rows",
             f"files: {', '.join(f.split('/')[-1] for f in files)}",
             f"criterion: aopt and pivqr together within {TOL:.0%} in >= {CRIT:.0%} of cells, closed form c = 2.9",
             f"all aopt and pivqr cells: {share(design)}: {'PASS' if design.ok.mean() >= CRIT else 'FAIL'}",
             f"expected share within 10% given the Monte Carlo error of the simulated values: {design.p_within.mean():.1%}"
             f" (the criterion is met in expectation only if this is at least {CRIT:.0%})"]
    for label, key in [("N", "N"), ("coherent", "coherent"), ("selector", "selector"), ("M", "M"),
                       ("spectrum", "spectrum")]:
        lines.append(f"by {label}:")
        for val, g in design.groupby(key):
            lines.append(f"  {label} = {val}: {share(g)}")
    rand = df[df.selector == "random"]
    lines.append("expected share by M (Monte Carlo error): " + ", ".join(
        f"M = {m}: {v:.1%}" for m, v in design.groupby("M").p_within.mean().items()))
    lines.append(f"random (reported separately, not in the criterion): {share(rand)}; "
                 f"median gap {rand.gap.median():.3f}")
    fail = design[~design.ok].sort_values("gap", ascending=False)
    cols = ["N", "spectrum", "coherent", "M", "sigma", "k", "selector", "simulated", "sim_rel_se", "formula",
            "basis_closed", "prediction", "gap"]
    fail[cols].round(4).to_csv(f"{RES}/{prefix}_failing_cells.csv", index=False)
    lines.append(f"failing aopt and pivqr cells: {len(fail)} (all listed in h5b_fresh_failing_cells.csv); "
                 "largest gaps:")
    lines.append(fail[cols].head(10).round(4).to_string(index=False))
    text = "\n".join(lines) + "\n"
    print(text, end="")
    with open(f"{RES}/{prefix}_summary.txt", "w") as f:
        f.write(text)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "h5b_fresh")
