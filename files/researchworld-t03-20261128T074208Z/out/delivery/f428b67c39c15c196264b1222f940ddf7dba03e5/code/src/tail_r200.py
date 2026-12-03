"""C1 tail with R=200 reruns per instance (review must 3). Cells results/raw/v200__*.npz (kernel, 30 instances, a mid and the default budget).
Per instance r_k = fraction of the 200 runs whose top-k set equals the reference. Reports frac(r_k < 0.9), mean r_k, and the same statistics from disjoint blocks of
R=20 runs (10 blocks per instance) to show the small-R inflation of the tail statistic. CI: bootstrap over instances (2000 resamples).
python src/tail_r200.py -> results/tables/c1_tail_r200.csv"""
import os, sys, glob
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
import metrics as M
ROOT = os.path.join(os.path.dirname(__file__), "..")

def main():
    rows = []; rng = np.random.RandomState(0)
    for p in sorted(glob.glob(f"{ROOT}/results/raw/v200__*.npz")):
        z = np.load(p, allow_pickle=True); tag, ds, mo, sd = os.path.basename(p)[:-4].split("__")
        ref = z["ref"]; rm = str(z["ref_method"])
        rp = f"{ROOT}/results/refs/{tag}__{ds}__{mo}__{sd}.npz"
        if os.path.exists(rp): zr = np.load(rp, allow_pickle=True); ref = zr["ref"]; rm = str(zr["method"])
        P = z["kernel__phi"].astype(np.float64); n, nb, R, d = P.shape; bud = z["budgets"]
        for bi, b in enumerate(bud):
            for k in (1, 3, 5):
                r = np.array([M.topk_equal(P[i, bi], ref[i], k).mean() for i in range(n)])
                blocks = np.array([[M.topk_equal(P[i, bi, j * 20:(j + 1) * 20], ref[i], k).mean() for j in range(R // 20)] for i in range(n)])   # (n, R/20)
                def stat(v): return (v < 0.9).mean()
                def ci(v):
                    bs = [stat(v[rng.randint(0, n, n)]) for _ in range(2000)]; return np.percentile(bs, 2.5), np.percentile(bs, 97.5)
                lo, hi = ci(r)
                fl20 = (blocks < 0.9).mean(0)                     # frac<0.9 per block position: distribution of the R=20 statistic on the same instances
                rows.append(dict(dataset=ds, model=mo, budget=int(b), k=k, n_inst=n, ref=rm, mean_r=r.mean(), frac_lt90_R200=stat(r), lo=lo, hi=hi,
                                 frac_lt90_R20_mean=fl20.mean(), frac_lt90_R20_min=fl20.min(), frac_lt90_R20_max=fl20.max(),
                                 frac_lt99_R200=(r < 0.99).mean(), frac_r_eq1_R200=(r == 1).mean(), min_r=r.min()))
    df = pd.DataFrame(rows); df.to_csv(f"{ROOT}/results/tables/c1_tail_r200.csv", index=False)
    pd.set_option("display.width", 220); print(df.round(3).to_string())

if __name__ == "__main__":
    main()
