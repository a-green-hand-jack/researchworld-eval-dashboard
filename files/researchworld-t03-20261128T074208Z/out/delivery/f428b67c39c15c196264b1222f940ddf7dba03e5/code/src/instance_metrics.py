"""Raw cell npz -> tidy per-(instance, budget) metrics table. Usage: python src/instance_metrics.py [glob]
Writes results/tables/instance_metrics.csv (one row per dataset, model, mseed, explainer, budget, instance, k)."""
import os, sys, glob, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import metrics as M

RAW = os.path.join(os.path.dirname(__file__), "..", "results", "raw")
EXPL = ["kernel", "kernel_default", "permutation", "sampling", "unbiased", "leverage"]

def cell_rows(path, ks=(1, 3, 5), eps=0.1):
    z = np.load(path, allow_pickle=True)
    tag, ds, model, sd = os.path.basename(path)[:-4].split("__")
    d = int(z["d"]); ref = z["ref"]; n = len(ref); budgets = z["budgets"]; rows = []
    ref_method = str(z["ref_method"])
    # exact references stored apart (src/make_refs.py) override the in-run reference; they may cover only the first n_ref instances
    for cand in (f"{tag}__{ds}__{model}__{sd}", f"{tag}x__{ds}__{model}__{sd}", f"main__{ds}__{model}__{sd}x"):
        rp = os.path.join(RAW, "..", "refs", cand + ".npz")
        if os.path.exists(rp):
            zr = np.load(rp, allow_pickle=True); n = len(zr["ref"]); ref = zr["ref"]; ref_method = str(zr["method"]); break
    for ex in EXPL:
        if f"{ex}__phi" not in z.files: continue
        if tag == "v1kd" and ex == "kernel": continue     # v1kd re-ran kernel only to pair it with kernel_default; the claim tables use the v1 cell's kernel runs
        phi = z[f"{ex}__phi"].astype(np.float64); se = z[f"{ex}__se"]; nrows = z[f"{ex}__rows"]; sec = z[f"{ex}__sec"]
        for i in range(n):
            r = ref[i]
            gap = {k: np.sort(np.abs(r))[::-1][k - 1] - np.sort(np.abs(r))[::-1][k] for k in ks}
            for bi, b in enumerate(budgets):
                P = phi[i, bi]                                    # (R, d)
                base = dict(ref_method=ref_method, tag=tag, dataset=ds, model=model, mseed=int(sd[1:]), explainer=ex, budget=int(b), inst=i, d=d,
                            cost_rows=float(nrows[i, bi].mean()), sec=float(sec[i, bi].mean()),
                            rel_l2=float(M.rel_l2(P, r).mean()), rbo=float(M.rbo_to_ref(P, r).mean()),
                            bias_rel=float(np.linalg.norm(P.mean(0) - r) / np.linalg.norm(r)),   # ||E phi_hat - phi*|| / ||phi*||  (bias of the estimator, R reruns)
                            sd_rel=float(np.sqrt(((P - P.mean(0)) ** 2).sum(1).mean() * len(P) / (len(P) - 1)) / np.linalg.norm(r)))
                for k in ks:
                    if k >= d: continue
                    row = dict(base, k=k, r_k=float(M.topk_equal(P, r, k).mean()), r_k_eps=float(M.topk_eps_correct(P, r, k, eps).mean()),
                               sign_ok=float(M.topk_sign_ok(P, r, k).mean()), agree=M.pair_agreement(P, k), nogueira=M.nogueira(P, k),
                               gap=float(gap[k]), gap_rel=float(gap[k] / np.abs(r).max()))
                    A = np.sort(np.abs(P), 1)[:, ::-1]; og = (A[:, k - 1] - A[:, k]) / np.maximum(A[:, 0], 1e-300)   # observed gap of each single run
                    row["obs_gap_rel_med"] = float(np.median(og)); row["obs_gap_rel_run0"] = float(og[0])
                    s = se[i, bi]
                    if np.isfinite(s).all():                    # in-run SE (unbiased estimator): plug-in z of run 0..R-1, and true-SE z
                        a = np.sort(np.abs(r))[::-1]; order = np.argsort(-np.abs(r))
                        sd_true = P.std(0, ddof=1)
                        jk, jk1 = order[k - 1], order[k]
                        row["z_true"] = float(gap[k] / np.sqrt(sd_true[jk] ** 2 + sd_true[jk1] ** 2))
                        zp = []
                        for rr in range(len(P)):
                            ap = np.abs(P[rr]); o = np.argsort(-ap); g = ap[o[k - 1]] - ap[o[k]]
                            zp.append(g / np.sqrt(s[rr][o[k - 1]] ** 2 + s[rr][o[k]] ** 2))
                        row["z_plugin_med"] = float(np.median(zp)); row["z_plugin_run0"] = float(zp[0]); row["se_mean"] = float(s.mean()); row["se_rel"] = float(s.mean() / np.abs(r).max())
                    else:
                        sd_true = P.std(0, ddof=1); order = np.argsort(-np.abs(r)); jk, jk1 = order[k - 1], order[k]
                        row["z_true"] = float(gap[k] / np.sqrt(sd_true[jk] ** 2 + sd_true[jk1] ** 2))
                    rows.append(row)
    return rows

def main():
    pats = sys.argv[1:] if len(sys.argv) > 1 else [os.path.join(RAW, "*.npz")]   # several patterns or expanded paths
    out = []
    for p in sorted({q for pat in pats for q in glob.glob(pat)}):
        out += cell_rows(p); print("done", os.path.basename(p), flush=True)
    df = pd.DataFrame(out)
    os.makedirs(os.path.join(os.path.dirname(__file__), "..", "results", "tables"), exist_ok=True)
    df.to_csv(os.path.join(os.path.dirname(__file__), "..", "results", "tables", "instance_metrics.csv"), index=False)

if __name__ == "__main__":
    main()
