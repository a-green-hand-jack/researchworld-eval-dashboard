"""Power analysis driver. Inputs are pilot-calibrated (see results/power/README.md); output results/power/power_v1.csv.
For each design (n-window, widths, seeds per cell) and each true edge exponent beta, simulate the full analysis
(logistic edge fit over cells; random-label capacity fit) and report the sampling SD of beta_hat, of the capacity
exponent gamma_hat and of the P1 statistic r = beta_hat*gamma_hat (slope of ln d_edge on ln d_mem; =1 under the capacity account)."""
import numpy as np, csv, os, sys
from analysis.power import simulate

def grid_d(lo, k): return np.log(lo * 2 ** (np.arange(k) / 2))
def run(reps=300):
    P = 2809                       # p=53
    designs = {
        "A_f.4-.75x8_S4":  (grid_d(16, 9), np.log(np.linspace(.40, .75, 8) * P), 4),
        "A_f.4-.75x8_S6":  (grid_d(16, 9), np.log(np.linspace(.40, .75, 8) * P), 6),
        "A_f.4-.75x8_S10": (grid_d(16, 9), np.log(np.linspace(.40, .75, 8) * P), 10),
        "B_f.4-.75x4_S10": (grid_d(16, 9), np.log(np.linspace(.40, .75, 4) * P), 10),
        "C_f.3-.9x10_S6":  (grid_d(16, 9), np.log(np.linspace(.30, .90, 10) * P), 6),
    }
    lnd_m = np.log([11, 16, 23, 32, 45, 64]); lnn_m = np.log([600, 900, 1200, 1600, 2000, 2400, 3000]); S_m = 6
    rows = []
    for name, (lnd, lnn, S) in designs.items():
        for beta in (0.5, 1.0, 1.2, 3.0):
            for w_e in (0.15, 0.3):
                gamma = 1.0                                  # capacity exponent used to generate M data (pilot: ~1)
                a = np.log(45) - beta * np.log(1404)          # edge at n=1404 is d~45 (pilot: R2 at d=32, R3 at d=64)
                c = np.log(1300) - gamma * np.log(23)         # M(23)~1300 (pilot)
                out = simulate(lnd, lnn, S, lnd_m, lnn_m, S_m, a, beta, w_e, gamma, c, 0.15, reps, seed=hash((name, beta, w_e)) % 2**31)
                b, g = out[:, 0], out[:, 1]; r = b * g
                ok = np.isfinite(r)
                rows.append(dict(design=name, S=S, n_cells_n=len(lnn), beta_true=beta, w_e=w_e, n_runs=len(lnd) * len(lnn) * S,
                                 beta_mean=b.mean(), beta_sd=b.std(), gamma_sd=g.std(), r_mean=r.mean(), r_sd=r.std(),
                                 halfwidth95=1.96 * b.std(),
                                 # fraction of replicates whose 95% interval (b +- 1.96 SD) excludes each alternative
                                 excl_half=float(np.mean(np.abs(b - 0.5) > 1.96 * b.std())), excl_1=float(np.mean(np.abs(b - 1.0) > 1.96 * b.std())),
                                 excl_1p2=float(np.mean(np.abs(b - 1.2) > 1.96 * b.std()))))
    os.makedirs("results/power", exist_ok=True)
    with open("results/power/power_v1.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for r in rows: print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
if __name__ == "__main__": run(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
