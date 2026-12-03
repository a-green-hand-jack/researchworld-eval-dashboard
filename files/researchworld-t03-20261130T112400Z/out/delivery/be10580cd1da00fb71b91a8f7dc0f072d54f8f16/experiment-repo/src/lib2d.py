"""What the shipped shap 0.51.0 KernelExplainer does at 2d and 4d coalitions (results/q2d, parts `q2d` of grid.py), next to our paired Kernel SHAP (arm B).
Arms: A_kernel = library as shipped (l1_reg="num_features(10)"), A_kernel_l1off = same library sampler with l1_reg=0, B = our paired sampler (rank-aware solve).
Per run, against the exact reference of the instance: non-finite output, max|phi| above 3x / 10x the exact max|phi|, relative L2 error, top-1 equal to
the exact top-1. Shares are over runs; interval = percentile 95% of B=2000 cluster-bootstrap resamples of instances (runs of one instance are not independent).
Run from the repo root: python3 src/lib2d.py [results/q2d] [out.parquet]"""
import glob, json, os, sys
import numpy as np, pandas as pd

ARM = {"A_kernel": "A_K (library default, l1_reg=num_features(10))", "A_kernel_l1off": "A_K sampler, l1_reg=0", "B": "B (paired, rank-aware solve)"}
MODEL = {"gbdt": "GBDT", "rf": "RF"}


def share_ci(ind, B=2000, seed=0):
    """ind: (N,R) bool -> share over runs and cluster-bootstrap (over instances) percentile interval."""
    per = ind.mean(1); rng = np.random.default_rng(seed)
    b = per[rng.integers(0, len(per), (B, len(per)))].mean(1)
    return float(per.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def main(dirn="results/q2d", out=None):
    rows = []
    for f in sorted(glob.glob(f"{dirn}/*.npz")):
        z = np.load(f, allow_pickle=True); meta = json.load(open(f.replace(".npz", ".json")))
        ex = z["exact"]; d = meta["d"]; N = len(ex)
        for key in [k for k in z.files if k.startswith("phi__")]:
            _, arm, s = key.split("__"); s = int(s); P = z[key].astype(np.float64)[:N]
            info = meta["arms"][f"{arm}__{s}"]
            fin = np.isfinite(P).all(2)
            Pf = np.where(np.isfinite(P), P, 0.0)
            mx = np.abs(Pf).max(2) / np.abs(ex).max(1)[:, None]
            rel = np.linalg.norm(Pf - ex[:, None, :], axis=2) / np.linalg.norm(ex, axis=1)[:, None]
            top1 = (np.argmax(np.abs(Pf), 2) == np.argmax(np.abs(ex), 1)[:, None]) & fin
            r = dict(dataset=meta["dataset"], d=d, model=MODEL[meta["model"]], arm=arm, arm_label=ARM[arm], nominal_s=s, budget_mult=s // d,
                     coalitions_per_run=info["coalitions_per_run"], n_instances=N, R=info["R"], n_runs=int(fin.size),
                     median_rel_l2=float(np.median(rel[fin])) if fin.any() else np.nan, mean_rel_l2=float(rel[fin].mean()) if fin.any() else np.nan,
                     max_ratio_max=float(mx[fin].max()) if fin.any() else np.nan)
            for name, ind in (("nonfinite", ~fin), ("maxphi_gt_3x", mx > 3), ("maxphi_gt_10x", mx > 10), ("top1_equals_exact", top1)):
                v, lo, hi = share_ci(ind); r[name], r[name + "_lo"], r[name + "_hi"] = v, lo, hi
            r["n_nonfinite"] = int((~fin).sum()); r["n_maxphi_gt_10x"] = int((mx > 10).sum())
            rows.append(r)
    T = pd.DataFrame(rows).sort_values(["dataset", "model", "nominal_s", "arm"])
    if out: T.to_parquet(out, index=False)
    return T


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 40)
    T = main(*sys.argv[1:])
    print(T[["dataset", "model", "arm", "nominal_s", "coalitions_per_run", "n_runs", "n_nonfinite", "n_maxphi_gt_10x", "maxphi_gt_3x", "median_rel_l2", "max_ratio_max", "top1_equals_exact"]].round(3).to_string())
