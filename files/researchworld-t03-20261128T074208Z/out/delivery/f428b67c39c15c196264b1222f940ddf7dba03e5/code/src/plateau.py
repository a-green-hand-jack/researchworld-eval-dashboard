"""Review of v1 (must 1): is the slow rise of the unbiased (Covert-Lee) arm at large budgets bias, variance, or a reference mismatch?
Per instance over the R runs of a cell/stream: relative bias of the mean estimate against the reference, its sampling-noise-corrected value
(the mean of R runs carries sd^2/R of its own), run-to-run SD relative to ||phi*||, and top-k disagreement (a) of the mean of the runs, (b) of the majority of runs.
Two sources: the raw cells (unbiased vs kernel at every budget; results/raw/v1__*) and the E5 stream (trajectory to T=65 batches = 8320 coalitions).
Writes results/tables/plateau_cells.csv, plateau_stream.csv, plateau_summary.csv.  python src/plateau.py"""
import os, sys, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)

def topk(v, k): return frozenset(np.argsort(-np.abs(v))[:k].tolist())

def per_instance(P, r, ks=(1, 3, 5)):
    """P (R, d) estimates, r (d,) reference."""
    R = len(P); nr = np.linalg.norm(r); mu = P.mean(0)
    var = ((P - mu) ** 2).sum(1).sum() / (R - 1)              # total variance of one run
    b2 = float(((mu - r) ** 2).sum())
    out = dict(bias_rel=np.sqrt(b2) / nr, sd_rel=np.sqrt(var) / nr, sd_mean_rel=np.sqrt(var / R) / nr,
               bias_corr_rel=np.sqrt(max(b2 - var / R, 0.0)) / nr)       # E||mean-r||^2 = ||bias||^2 + var/R
    a = np.sort(np.abs(r))[::-1]
    for k in ks:
        tr = topk(r, k)
        runs = [topk(p, k) for p in P]
        frac = np.mean([s == tr for s in runs])
        out[f"r{k}"] = frac
        out[f"mean_wrong{k}"] = int(topk(mu, k) != tr)
        out[f"majority_wrong{k}"] = int(frac <= 0.5)
        out[f"gap_rel{k}"] = (a[k - 1] - a[k]) / nr
    return out

def cell_ref(path):
    z = np.load(path, allow_pickle=True); tag, ds, model, sd = os.path.basename(path)[:-4].split("__")
    ref = z["ref"]; n = len(ref)
    for cand in (f"{tag}__{ds}__{model}__{sd}", f"{tag}x__{ds}__{model}__{sd}", f"main__{ds}__{model}__{sd}x"):
        rp = os.path.join(ROOT, "results", "refs", cand + ".npz")
        if os.path.exists(rp): zr = np.load(rp, allow_pickle=True); ref = zr["ref"]; n = len(ref); break
    return z, ref, n

def main():
    rows = []
    for path in sorted(set(glob.glob(os.path.join(ROOT, "results", "raw", "*__german__*.npz")))):
        tag, ds, model, sd = os.path.basename(path)[:-4].split("__")
        if tag not in ("v1", "main", "addctl") or model not in ("gbdt_logit", "lr", "lr_logit"): continue
        z, ref, n = cell_ref(path)
        for ex in ("kernel", "unbiased"):
            if f"{ex}__phi" not in z.files: continue
            phi = z[f"{ex}__phi"].astype(np.float64)
            for bi, b in enumerate(z["budgets"]):
                for i in range(n):
                    rows.append(dict(tag=tag, dataset=ds, model=model, mseed=int(sd[1:]), explainer=ex, budget=int(b), inst=i, **per_instance(phi[i, bi], ref[i])))
    c = pd.DataFrame(rows); c.to_csv(os.path.join(ROOT, "results", "tables", "plateau_cells.csv"), index=False)
    rows = []
    for path in sorted(glob.glob(os.path.join(ROOT, "results", "e5", "german__*.npz"))):
        ds, model, sd = os.path.basename(path)[:-4].split("__"); z = np.load(path)
        V = z["values"][:, :, :, 0, :].astype(np.float64); ref = z["ref"]; n, R, T, d = V.shape
        for t in sorted({3, 7, 15, 31, 47, 64}):
            for i in range(n):
                rows.append(dict(dataset=ds, model=model, mseed=int(sd[1:]), explainer="unbiased_stream", budget=(t + 1) * int(z["batch_coalitions"]), inst=i, **per_instance(V[i, :, t], ref[i])))
    s = pd.DataFrame(rows); s.to_csv(os.path.join(ROOT, "results", "tables", "plateau_stream.csv"), index=False)
    def summ(df, keys):
        g = df.groupby(keys)
        o = g.agg(n_inst=("inst", "size"), bias_rel_med=("bias_rel", "median"), bias_corr_rel_med=("bias_corr_rel", "median"), bias_corr_rel_q90=("bias_corr_rel", lambda x: x.quantile(.9)),
                  sd_rel_med=("sd_rel", "median"), sd_mean_rel_med=("sd_mean_rel", "median"), r3=("r3", "mean"), mean_wrong3=("mean_wrong3", "sum"), majority_wrong3=("majority_wrong3", "sum"),
                  r1=("r1", "mean"), mean_wrong1=("mean_wrong1", "sum"), majority_wrong1=("majority_wrong1", "sum"),
                  r5=("r5", "mean"), mean_wrong5=("mean_wrong5", "sum"), majority_wrong5=("majority_wrong5", "sum"), gap_rel3_med=("gap_rel3", "median")).reset_index()
        return o
    out = pd.concat([summ(c, ["tag", "dataset", "model", "mseed", "explainer", "budget"]), summ(s, ["dataset", "model", "mseed", "explainer", "budget"])], ignore_index=True)
    out.to_csv(os.path.join(ROOT, "results", "tables", "plateau_summary.csv"), index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print(out[(out.explainer != "kernel")].drop(columns=["r1", "r5", "mean_wrong5", "majority_wrong5", "mean_wrong1", "majority_wrong1"]).round(3).to_string())
    print(out[(out.explainer == "kernel")][["tag","model","mseed","budget","n_inst","bias_rel_med","bias_corr_rel_med","sd_rel_med","r3","mean_wrong3","majority_wrong3"]].round(3).to_string())

if __name__ == "__main__":
    main()
