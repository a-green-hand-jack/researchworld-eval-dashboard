"""Calibration of the DEPLOYABLE plug-in z of a single run (unbiased estimator, in-run SE) against that run's correctness.
For every single run (not the median over reruns): z_run = (|phi_(k)|-|phi_(k+1)|) / sqrt(se_(k)^2+se_(k+1)^2), all from that one run
(order statistics of the run's own |phi|); correct = the run's top-k set equals the reference top-k set.
Bins of z_run; P(correct) with Clopper-Pearson (runs treated as independent) and instance-cluster bootstrap (2000) intervals, next to the
naive pairwise-normal expectation Phi(z); AUC of z_run for correctness. Cells: results/raw/*.npz at the budgets stored (coalitions).
python src/zcal.py [glob] -> results/tables/zcal_bins.csv, results/tables/zcal_auc.csv"""
import os, sys, glob
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from scipy.stats import norm
import metrics as M
from sklearn.metrics import roc_auc_score

ROOT = os.path.join(os.path.dirname(__file__), "..")
BINS = [0, 0.5, 1, 1.645, 2, 3, np.inf]

def ref_for(z, path):
    tag, ds, model, sd = os.path.basename(path)[:-4].split("__"); ref = z["ref"]; method = str(z["ref_method"])
    for cand in (f"{tag}__{ds}__{model}__{sd}", f"{tag}x__{ds}__{model}__{sd}", f"main__{ds}__{model}__{sd}x"):
        rp = os.path.join(ROOT, "results", "refs", cand + ".npz")
        if os.path.exists(rp):
            zr = np.load(rp, allow_pickle=True); return zr["ref"], str(zr["method"])
    return ref, method

def runs(path, ks=(1, 3), budgets=None):
    z = np.load(path, allow_pickle=True)
    if "unbiased__phi" not in z.files: return []
    ref, method = ref_for(z, path)
    if method == "unbiased_ref": return []
    P = z["unbiased__phi"].astype(float); S = z["unbiased__se"].astype(float); n = len(ref); bud = z["budgets"]
    tag, ds, model, sd = os.path.basename(path)[:-4].split("__"); out = []
    for bi, b in enumerate(bud):
        if budgets is not None and int(b) not in budgets: continue
        for k in ks:
            if k >= P.shape[-1]: continue
            phi = P[:n, bi]; se = S[:n, bi]                                  # (n, R, d)
            o = np.argsort(-np.abs(phi), -1); ap = np.take_along_axis(np.abs(phi), o, -1); sp = np.take_along_axis(se, o, -1)
            zr = (ap[..., k - 1] - ap[..., k]) / np.sqrt(sp[..., k - 1] ** 2 + sp[..., k] ** 2)
            corr = M.topk_equal(phi, ref[:, None, :], k)
            for i in range(n):
                for r in range(phi.shape[1]):
                    out.append((ds, model, int(sd[1:]), int(b), k, i, float(zr[i, r]), bool(corr[i, r])))
    return out

def main():
    files = sorted(glob.glob(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "results", "raw", "*.npz")))
    rows = []
    for f in files: rows += runs(f, budgets=None)
    df = pd.DataFrame(rows, columns=["dataset", "model", "mseed", "budget", "k", "inst", "z", "correct"])
    df = df[np.isfinite(df.z)]
    rng = np.random.RandomState(0); bins, aucs = [], []
    for key, pool_name, g in [((ds, mo, b, k), "cell", g) for (ds, mo, b, k), g in df.groupby(["dataset", "model", "budget", "k"])]:
        ds, mo, b, k = key
        g = g.assign(cl=g.mseed * 100000 + g.inst, bin=pd.cut(g.z, BINS, right=False))
        cls = g.cl.unique()
        for bn, gb in g.groupby("bin", observed=True):
            n, c = len(gb), int(gb.correct.sum())
            lo, hi = M.clopper_pearson(c, n)
            cn = gb.groupby("cl").correct.agg(["sum", "count"]).reindex(cls, fill_value=0); bs = []
            for _ in range(1000):
                s = rng.randint(0, len(cls), len(cls)); t = cn["count"].values[s].sum()
                if t: bs.append(cn["sum"].values[s].sum() / t)
            bins.append(dict(dataset=ds, model=mo, budget=b, k=k, z_lo=bn.left, z_hi=bn.right, n_runs=n, n_inst=gb.cl.nunique(), p_correct=c / n,
                             cp_lo=lo, cp_hi=hi, boot_lo=np.percentile(bs, 2.5) if bs else np.nan, boot_hi=np.percentile(bs, 97.5) if bs else np.nan,
                             phi_z_mean=float(norm.cdf(gb.z).mean())))
        auc = roc_auc_score(g.correct, g.z) if g.correct.nunique() == 2 else np.nan
        aucs.append(dict(dataset=ds, model=mo, budget=b, k=k, n_runs=len(g), p_correct=g.correct.mean(), auc_z=auc, median_z=g.z.median()))
    pd.DataFrame(bins).to_csv(os.path.join(ROOT, "results", "tables", "zcal_bins.csv"), index=False)
    A = pd.DataFrame(aucs); A.to_csv(os.path.join(ROOT, "results", "tables", "zcal_auc.csv"), index=False)
    pd.set_option("display.width", 200); print(A.round(3).to_string())

if __name__ == "__main__":
    main()
