"""E1: grid check of the leverage prediction and the basis term (synthetic data, not benchmark results).

Grid: N (tasks) x spectrum x M x SNR x coherence x k x selector. M is the number of training rows that fix the
estimated basis (Lambda, Psi in the theory); held-out rows are the other 100. Each cell is compared with
three predictions, all for the mean squared error over unrevealed tasks:
  formula:            sigma^2 mean_j v_hat_j'(V_hat_S'V_hat_S)^-1 v_hat_j on the estimated basis (no basis term);
  formula + closed:   the same plus the closed-form basis term B(M) (basis_closed_form);
  formula + measured: the same plus the basis error measured by simulation with noise-free held-out rows.
Gap = |prediction / simulated - 1|, ratio of means over reps. The Monte Carlo relative standard error of the
simulated value is reported with each cell, so a gap is read against its own noise.
Writes /hutian/work/results/e1_grid_<spectrum>_N<N>.csv (one job per spectrum and N).
"""

import sys

import numpy as np
import pandas as pd
from scipy.linalg import qr

sys.path.insert(0, "/hutian/repo/src")
from common import order_aopt  # noqa: E402
from theory_check import leverage_error  # noqa: E402

RES = "/hutian/work/results"
N_LIST = (80, 188)  # 188 = tasks in the dense MTEB block; 80 is the size requested in the H5 answer (not a block)
R = 5
K_LIST = (5, 8, 16, 32, 64)
M_LIST = (30, 60, 100, 125, 300, 500, 1000, 3000)
SIGMA_LIST = (0.25, 0.5, 1.0)
REPS = 20
TOL = 0.10
# singular-value profiles, rescaled so that sum(s^2) = N (signal variance per cell is 1 before noise)
SPECTRA = {
    "flat": np.ones(R),
    "geometric": 0.5 ** np.arange(R),
    "power": 1.0 / np.arange(1, R + 1),
    "steep": np.array([1.0, 0.3, 0.1, 0.03, 0.01]),
}


def basis_closed_form(s, N, M, sigma_train):
    """B(M) = (1/N) sum_i ell_i (1 - o_i^2): the per-cell error from the factor directions the estimated basis misses.

    ell_i = s_i^2 (row variance along factor i), rho_i = ell_i / sigma_train^2, c = N / M, and the overlap
    o_i^2 = (1 - c / rho_i^2) / (1 + c / rho_i), set to 0 below the detection threshold rho_i^2 <= c.
    """
    ell = s ** 2
    rho = ell / sigma_train ** 2
    c = N / M
    o2 = np.maximum((1 - c / rho ** 2) / (1 + c / rho), 0.0)
    return float(np.sum(ell * (1 - o2)) / N)


def run_cell(s, N, M, sigma, coherent, sigma_train, sigma_test, seed, reps=REPS):
    """Return {(k, selector): {"sim": per-rep simulated errors, "formula": per-rep formula values}}."""
    rng = np.random.default_rng(seed)
    acc = {}
    for rep in range(reps):
        V = rng.normal(size=(N, R))
        if coherent:
            V[: N // 10] *= 4.0
        V = np.linalg.qr(V)[0]
        U = rng.normal(size=(M + 100, R)) * s
        Z_clean = U @ V.T
        scale = np.r_[np.full(M, sigma_train), np.full(Z_clean.shape[0] - M, sigma_test)][:, None]
        Z = Z_clean + scale * rng.normal(size=Z_clean.shape)
        Vhat = np.linalg.svd(Z[:M], full_matrices=False)[2][:R].T
        aopt_order = order_aopt(Z[:M], r=R)
        pivqr_order = qr(Vhat.T, pivoting=True)[2]
        random_order = rng.permutation(N)
        for k in K_LIST:
            for name, S in {"random": random_order[:k], "aopt": aopt_order[:k], "pivqr": pivqr_order[:k]}.items():
                VS = Vhat[S]
                C = np.linalg.solve(VS.T @ VS + 1e-9 * np.eye(R), VS.T @ Z[M:, S].T)
                pred = (Vhat @ C).T
                mask = np.ones(N, bool)
                mask[S] = False
                sim = np.mean((pred[:, mask] - Z_clean[M:][:, mask]) ** 2)
                formula = leverage_error(Vhat, S, sigma_test ** 2)
                a = acc.setdefault((k, name), {"sim": [], "formula": []})
                a["sim"].append(sim)
                a["formula"].append(formula)
    return acc


def main(spectra, ns):
    rows = []
    for N in ns:
        for sp in spectra:
            s_raw = SPECTRA[sp]
            s = s_raw * np.sqrt(N / np.sum(s_raw ** 2))
            for coherent in [False, True]:
                for M in M_LIST:
                    for sigma in SIGMA_LIST:
                        seed = [N, M, round(100 * sigma), int(coherent)]
                        tot = run_cell(s, N, M, sigma, coherent, sigma, sigma, seed)
                        bas = run_cell(s, N, M, sigma, coherent, sigma, 0.0, seed)
                        closed = basis_closed_form(s, N, M, sigma)
                        for (k, name), a in tot.items():
                            sim_r = np.array(a["sim"])
                            sim = sim_r.mean()
                            sim_rel_se = sim_r.std(ddof=1) / np.sqrt(len(sim_r)) / sim
                            formula = np.mean(a["formula"])
                            measured = np.mean(bas[(k, name)]["sim"])
                            rows.append((N, sp, coherent, M, sigma, round(1 / sigma ** 2, 2), k, name, sim, sim_rel_se,
                                         formula, closed, measured, measured / closed, formula + closed,
                                         formula + measured))
                        print(f"N={N} {sp} coherent={coherent} M={M} sigma={sigma} done", flush=True)
    df = pd.DataFrame(rows, columns=["N", "spectrum", "coherent", "M", "sigma", "snr", "k", "selector", "simulated",
                                     "sim_rel_se", "formula", "basis_closed", "basis_measured", "basis_ratio",
                                     "formula_plus_closed", "formula_plus_measured"])
    df["gap_formula"] = (df.formula / df.simulated - 1).abs()
    df["gap_closed"] = (df.formula_plus_closed / df.simulated - 1).abs()
    df["gap_measured"] = (df.formula_plus_measured / df.simulated - 1).abs()
    df["ok_formula"] = df.gap_formula <= TOL
    df["ok_closed"] = df.gap_closed <= TOL
    df["ok_measured"] = df.gap_measured <= TOL
    tag = "_".join(spectra) + "_N" + "_".join(str(n) for n in ns)
    df.to_csv(f"{RES}/e1_grid_{tag}.csv", index=False)

    lines = [f"E1 grid: N = {list(ns)}, spectra = {list(spectra)}: {len(df)} cells; tolerance {TOL:.0%}",
             f"M = {list(M_LIST)}; sigma in {list(SIGMA_LIST)}; reps {REPS} per cell", ""]
    for label, col in [("formula (no basis term)", "ok_formula"), ("formula + closed-form B(M)", "ok_closed"),
                       ("formula + measured basis", "ok_measured")]:
        lines.append(f"{label}: within tolerance in {df[col].sum()} of {len(df)} cells ({df[col].mean():.1%})")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    with open(f"{RES}/e1_grid_{tag}_summary.txt", "w") as f:
        f.write(text)


if __name__ == "__main__":
    # argv[1]: comma-separated spectrum names (default all); argv[2]: comma-separated N (default all)
    spectra = list(SPECTRA) if len(sys.argv) < 2 else sys.argv[1].split(",")
    ns = list(N_LIST) if len(sys.argv) < 3 else [int(x) for x in sys.argv[2].split(",")]
    main(spectra, ns)
