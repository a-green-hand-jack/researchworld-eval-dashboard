"""Re-run arm B at the two smallest budgets (2d, 4d) of one `lo` cell with the rank-aware solver of explain._solve_efficient.

Why: at 2d coalitions ~20% of runs have a numerically singular Kernel SHAP normal matrix; `np.linalg.solve` then returns LAPACK
noise (up to 1e14) without raising. The minimum-norm least-squares solution replaces it, and the flag is stored as sing__B__<s> (N,R) bool.
The runs use the same seeds as the original runs (grid.run_seed), so runs whose matrix is well conditioned must reproduce exactly:
the script checks that and prints the maximum difference. Usage: python3 src/rerun_low_budget_B.py results/main/<cell>__lo.npz"""
import json, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from common import Pipeline
from explain import Game, kernel_shap_paired
from grid import run_seed


def main(path):
    z = dict(np.load(path)); info = json.load(open(path.replace(".npz", ".json")))
    ds, kind, seed = info["dataset"], info["model"], info["seed"]
    P = Pipeline(ds, kind, seed=seed, bg_seed=info.get("bg_seed"))
    inst = z["inst"]; X = P.Zte[inst]
    keys = sorted((int(k.split("__")[2]) for k in z if k.startswith("phi__B__")))[:2]
    for s in keys:
        old = z[f"phi__B__{s}"]; N, R, d = old.shape
        new = np.zeros_like(old); sing = np.zeros((N, R), bool)
        for i in range(N):
            for r in range(R):
                g = Game(P, X[i])
                phi, ex = kernel_shap_paired(g, s, np.random.default_rng(run_seed(ds, kind, seed if info.get("sampler_seed") is None else info["sampler_seed"], inst[i], "B", s, r)), return_extra=True)
                new[i, r] = phi; sing[i, r] = ex["singular"]
        ok = ~sing
        diff = float(np.abs(new[ok] - old[ok]).max() / (np.abs(old[ok]).max() + 1e-12)) if ok.any() else float("nan")
        print(f"{os.path.basename(path)} B s={s}: singular share {sing.mean():.4f}; old non-finite/huge (>1e6) {(np.abs(old).max(2) > 1e6).mean():.4f}; "
              f"max relative difference on well-conditioned runs {diff:.2e}; new finite {np.isfinite(new).all()}", flush=True)
        z[f"phi__B__{s}"] = new; z[f"sing__B__{s}"] = sing
    np.savez_compressed(path, **z)


if __name__ == "__main__":
    main(sys.argv[1])
