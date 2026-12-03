"""H5a at N = 80 (known basis): the leverage closed form against the simulated error, with the true basis.

idea-repo's H5a: with the basis known, the closed form sigma^2 mean_j v_j'(V_S'V_S)^-1 v_j reproduces error(k).
theory_check.simulate with true_basis=True predicts the held-out rows with the true V; the selection still uses the
noisy training rows, as in the estimated-basis runs. Cells: coherence x sigma x k x selector, 20 reps each.
Criterion as in the earlier H5a check: a cell is within tolerance when |simulated / closed form - 1| <= 10%.

Writes /hutian/work/results/h5a_known_N80.csv (one row per cell) and h5a_known_N80_summary.txt.
Usage: python3 h5a_known.py
"""

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/hutian/repo/src")
from theory_check import simulate  # noqa: E402

RES = "/hutian/work/results"
N = 80
K_LIST = (5, 8, 16, 32, 64)
SIGMA_LIST = (0.25, 0.5, 1.0)
REPS = 20
TOL = 0.10


def main():
    rows = []
    for coherent in [False, True]:
        for sigma in SIGMA_LIST:
            out = simulate(N=N, coherent=coherent, true_basis=True, sigma=sigma, reps=REPS, k_list=K_LIST,
                           seed=[N, round(100 * sigma), int(coherent), 11])
            df = pd.DataFrame(out, columns=["rep", "k", "selector", "simulated_mse", "leverage_prediction"])
            for (k, name), g in df.groupby(["k", "selector"]):
                sim = g.simulated_mse.mean()
                theo = g.leverage_prediction.mean()
                rel_se = g.simulated_mse.std(ddof=1) / np.sqrt(len(g)) / sim
                gap = abs(sim / theo - 1)
                rows.append((N, coherent, sigma, k, name, sim, rel_se, theo, sim / theo, gap, gap <= TOL))
            print(f"coherent={coherent} sigma={sigma} done", flush=True)
    cols = ["N", "coherent", "sigma", "k", "selector", "simulated", "sim_rel_se", "leverage_closed", "ratio", "gap",
            "ok"]
    res = pd.DataFrame(rows, columns=cols)
    res.to_csv(f"{RES}/h5a_known_N{N}.csv", index=False)
    lines = [f"H5a, N = {N}, true basis, {REPS} reps per cell, tolerance {TOL:.0%}"]
    for label, sel in [("aopt and pivqr", res.selector != "random"), ("random (reported separately)",
                                                                    res.selector == "random")]:
        d = res[sel]
        lines.append(f"{label}: within tolerance in {d.ok.sum()} of {len(d)} cells ({d.ok.mean():.1%}); "
                     f"median ratio {d.ratio.median():.3f}, range {d.ratio.min():.3f} to {d.ratio.max():.3f}")
    lines.append("cells outside tolerance:")
    bad = res[~res.ok]
    lines.append(bad[["coherent", "sigma", "k", "selector", "ratio"]].round(3).to_string(index=False)
                 if len(bad) else "none")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    with open(f"{RES}/h5a_known_N{N}_summary.txt", "w") as f:
        f.write(text)


if __name__ == "__main__":
    main()
