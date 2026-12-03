"""H5b' on a fresh grid (idea-repo round 4, after its #7): replacement basis term, tested on new seeds.

Prediction for A-optimal and pivoted QR, per cell (spectrum x N x coherence x M x sigma x k):
  formula + B(M) (1 + c / k), with formula = leverage term on the estimated basis (theory_check.leverage_error),
  B(M) = basis_closed_form (e1_grid.py) and c = 2.9, fixed before this run (the constant from the cross-N fit).
Pass (idea-repo H5b'): at least 90% of the cells within 10% of the simulated error, for aopt and pivqr together.
Random selection is reported separately and is not in the criterion.

Grid as declared in idea-repo's request: N in {40, 300}, the four spectra of e1_grid.py, M in {30, 60, 125, 500},
sigma in {0.25, 0.5, 1}, k in {5, 8, 16, 32}. Coherence is not in the declared cell list; it is run in both states
as in E1 and the criterion is reported for each state and for both together. New seeds: the E1 seeds carry a
trailing 7, so no cell repeats an E1 draw.

Usage: python3 h5b_fresh.py <spectra,comma-separated> <N> [reps]
Writes /hutian/work/results/h5b_fresh_<spectra>_N<N>.csv (reps = REPS, 20), one job per N and spectrum group.
With more reps the same seeds are used, so the first 20 replicates of each cell are those of the default run; the
file is then h5b_rep<reps>_<spectra>_N<N>.csv (summarised by h5b_fresh_summary.py h5b_rep<reps>).
"""

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/hutian/repo/src")
from e1_grid import REPS, SPECTRA, TOL, basis_closed_form, run_cell  # noqa: E402

RES = "/hutian/work/results"
C_FIXED = 2.9
M_FRESH = (30, 60, 125, 500)
K_FRESH = (5, 8, 16, 32)
SIGMA_FRESH = (0.25, 0.5, 1.0)
SELECTORS = ("aopt", "pivqr", "random")
SEED_TAG = 7


def main(spectra, N, reps=REPS):
    rows = []
    for sp in spectra:
        s_raw = SPECTRA[sp]
        s = s_raw * np.sqrt(N / np.sum(s_raw ** 2))
        for coherent in [False, True]:
            for M in M_FRESH:
                for sigma in SIGMA_FRESH:
                    seed = [N, M, round(100 * sigma), int(coherent), SEED_TAG]
                    tot = run_cell(s, N, M, sigma, coherent, sigma, sigma, seed, reps=reps)
                    bas = run_cell(s, N, M, sigma, coherent, sigma, 0.0, seed, reps=reps)
                    closed = basis_closed_form(s, N, M, sigma)
                    for (k, name), a in tot.items():
                        if k not in K_FRESH:
                            continue
                        sim_r = np.array(a["sim"])
                        sim = sim_r.mean()
                        sim_rel_se = sim_r.std(ddof=1) / np.sqrt(len(sim_r)) / sim
                        formula = np.mean(a["formula"])
                        measured = np.mean(bas[(k, name)]["sim"])
                        pred = formula + closed * (1 + C_FIXED / k)
                        gap = abs(pred / sim - 1)
                        rows.append((N, sp, coherent, M, sigma, round(1 / sigma ** 2, 2), k, name, sim, sim_rel_se,
                                     formula, closed, measured, pred, gap, gap <= TOL))
                    print(f"N={N} {sp} coherent={coherent} M={M} sigma={sigma} done", flush=True)
    cols = ["N", "spectrum", "coherent", "M", "sigma", "snr", "k", "selector", "simulated", "sim_rel_se", "formula",
            "basis_closed", "basis_measured", "prediction", "gap", "ok"]
    df = pd.DataFrame(rows, columns=cols)
    tag = "_".join(spectra) + f"_N{N}"
    prefix = "h5b_fresh" if reps == REPS else f"h5b_rep{reps}"
    df.to_csv(f"{RES}/{prefix}_{tag}.csv", index=False)
    print(df.round(4).to_string(index=False), flush=True)


if __name__ == "__main__":
    main(sys.argv[1].split(","), int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else REPS)
