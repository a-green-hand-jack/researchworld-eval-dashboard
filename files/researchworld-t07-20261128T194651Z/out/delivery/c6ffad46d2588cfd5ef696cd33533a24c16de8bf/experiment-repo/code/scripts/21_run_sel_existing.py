"""Existing item selections run with the same plug-in (arm S, analysis request #5; Addendum A2): the coreset chosen by the published
`benchpred` code from the source models only -- `anchor` (k-medoids anchor points, S seeds) and `metabench` (Fisher-information
selection, deterministic; realised size can be < n) -- then plug-in and cross-fit AIPW with the `auto` predictor fitted on the whole
source set, exactly as for the arm-S subsets in scripts/18_run_select.py (accuracy only: no design, no interval).
  python -I code/scripts/21_run_sel_existing.py BENCH PROTO OUTDIR [S] [ns]
Writes OUTDIR/BENCH/se_PROTO_s{split}_n{n}.npz  (arrays (S_m,T): se_{anchor,metabench}_{plugin,aipw}; info_{m}_n realised sizes, info_{m}_sets)"""
import sys, os, time, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import numpy as np
from bpred import data, splits, core, predict as P
spec = importlib.util.spec_from_file_location("run15", os.path.join(HERE, "15_run_benchpred.py")); bp = importlib.util.module_from_spec(spec); spec.loader.exec_module(bp)
import benchpred

bench, proto, outdir = sys.argv[1:4]
S = int(sys.argv[4]) if len(sys.argv) > 4 else 5
ns = [int(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else [25, 50, 100, 200]
X, names = data.load(bench); M, N = X.shape; acc = X.mean(1)
os.makedirs(f"{outdir}/{bench}", exist_ok=True)
if proto == "extrap":
    plans = [(0, *splits.extrap_topk(acc))]
elif proto in ("interp_family", "interp_family2"):
    g = data.groups(names)
    if g is None:
        print("no model names for", bench); sys.exit(0)
    base = 7000 if proto == "interp_family" else 7100
    plans = [(r, *splits.interp_family(g, np.random.default_rng(base + r))) for r in range(4)]
elif proto == "bp_interp":
    plans = [(r, *splits.bp_interp(M, np.random.default_rng(8000 + r))) for r in range(4)]
else:
    raise SystemExit("unknown proto")
for (r, src, tst) in plans:
    A = X[src]; Y = X[tst]
    for n in ns:
        f = f"{outdir}/{bench}/se_{proto}_s{r}_n{n}.npz"
        if os.path.exists(f): continue
        t0 = time.time(); out = {}
        cv_rng = np.random.default_rng([10000 * (r + 1) + n, 999])
        predictor = P.AutoPred(A, P.make_folds(len(A), 10, cv_rng))
        for m in ("anchor", "metabench"):
            Sm = 1 if m == "metabench" else S
            ep = np.full((Sm, len(tst)), np.nan, np.float32); ea = ep.copy(); used = np.zeros(Sm, np.int32); sets = []
            for s in range(Sm):
                obj = benchpred.all_methods[bp.REG[m]]()
                obj.fit(A, n, seed=1000 * r + s)
                cs = np.sort(np.asarray(obj.get_coreset())); used[s] = len(cs); sets.append(cs)
                G, cv, h = core.fit_g(predictor, Y, cs); last = predictor.last
                ep[s] = core.plugin(Y, G, cs, N)
                predictor.last = last
                th, _, _ = core.crossfit_est(predictor, Y, cs, h, G, 5, np.random.default_rng([r, n, s, 21]), N)
                ea[s] = th
            out[f"se_{m}_plugin"] = ep; out[f"se_{m}_aipw"] = ea; out[f"info_{m}_n"] = used
            out[f"info_{m}_sets"] = np.concatenate(sets)             # the S coresets one after the other; lengths in info_{m}_n
        out["theta"] = Y.mean(1).astype(np.float32)
        np.savez_compressed(f, src=src, tst=tst, N=N, n=n, pred="auto", n1_frac=0.0, s1_arm="sel_existing", **out)
        print(f"{bench} {proto} split{r} n={n} T={len(tst)} Ms={len(src)} {time.time()-t0:.0f}s", flush=True)
