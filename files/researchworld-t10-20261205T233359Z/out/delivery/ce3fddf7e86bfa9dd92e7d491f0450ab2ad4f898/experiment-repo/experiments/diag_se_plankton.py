"""Diagnostic for the under-reported se of CalPPI on plankton (results/diag_se.csv).
usage: diag_se_plankton.py <source> <n> <N> <reps>
For each repetition, cross-fitted statistics are computed once per K; the mean estimators are then formed with the package's combine() (the same code
as the grid) and with a ridge-stabilised two-control variant (lambda solved with relative ridge rho) to test whether the extra deficit of the 2-control
arm comes from the nearly collinear pair (h(f), f). Reports mean reported se / SD of the estimate per variant."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from calppi.paths import RESULTS
from calppi.pools import get_source
from calppi.sim import cell_seed
from calppi.estimators import combine, sort_and_stats
src_name, n, N, reps = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
src = get_source(src_name)
g0 = np.zeros(1)

def ridge_combine(ML, SL, MU, SU, n, N, rho):
    Li, Ui = [1, 2], [0, 1]
    SLcc, CL, SUcc = SL[:, Li][:, :, Li], SL[:, 0, Li], SU[:, Ui][:, :, Ui]
    A = SLcc + (n / N) * SUcc
    A = A + rho * np.eye(2)[None] * (np.trace(A, axis1=1, axis2=2)[:, None, None] + 1e-30)
    lm = np.linalg.solve(A, CL[:, :, None])[:, :, 0]
    est = ML[:, 0] - np.einsum("gi,gi->g", lm, ML[:, Li] - MU[:, Ui])
    vL = SL[:, 0, 0] - 2 * np.einsum("gi,gi->g", lm, CL) + np.einsum("gi,gij,gj->g", lm, SLcc, lm)
    vU = np.einsum("gi,gij,gj->g", lm, SUcc, lm)
    return est, np.sqrt(np.maximum(np.maximum(vL, 0) / n + vU / N, 1e-300)), lm

res = {}
for r in range(reps):
    rng = np.random.default_rng([11, cell_seed(src.name, n, N), r])
    fL, YL, fU = src.draw(rng, n, N)
    for K in (2, 5, 20):
        S = sort_and_stats(fL, YL, fU, K, g0, True, True, np.random.default_rng([12, r]))
        arms = {f"calppi_K{K}": combine(*S, n, N, "both", "tuned"), f"cal_tuned_K{K}": combine(*S, n, N, "cal", "tuned")}
        for rho in (1e-6, 1e-3, 1e-2):
            e, s, _ = ridge_combine(*S, n, N, rho)
            arms[f"calppi_ridge{rho:g}_K{K}"] = (e, s)
        if K == 5:
            arms["ppi++"] = combine(*S, n, N, "lin", "tuned")
        for k, (e, s) in arms.items():
            res.setdefault(k, []).append((e[0], s[0]))
rows = []
for k, v in res.items():
    v = np.array(v)
    rows.append(dict(source=src_name, n=n, N=N, variant=k, reps=reps, se_over_sd=v[:, 1].mean() / v[:, 0].std(ddof=1), sd_of_estimate=v[:, 0].std(ddof=1), mean_se=v[:, 1].mean()))
df = pd.DataFrame(rows)
path = os.path.join(RESULTS, "diag_se.csv")  # one row per (source, n, N, variant); a rerun of a cell replaces its rows
if os.path.exists(path):
    old = pd.read_csv(path)
    df = pd.concat([old[~((old.source == src_name) & (old.n == n) & (old.N == N))], df], ignore_index=True)
df.to_csv(path, index=False)
print(df.round(4).to_string())
