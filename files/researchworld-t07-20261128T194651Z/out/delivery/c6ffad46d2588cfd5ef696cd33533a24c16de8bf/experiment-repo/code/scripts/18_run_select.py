"""Arm S: item selection for the single-phase plug-in and cross-fit AIPW (plan rev. 5; analysis request #5).
Subsets (all chosen from the source models only; test models are never used):
  s1  stratified random by source difficulty (one random item per stratum of the n equal-size strata), a fresh subset per draw
  s2  D-optimal for the recalibration features (bpred.predict.dopt_items), deterministic
  s3  learned subset (bpred.select.greedy_s3): greedy forward, pseudo-extrapolation split of the source set; the three cuts
      CUTS give three different deterministic subsets, used round-robin over draws (draw d uses cut d mod 3)
Per subset the estimators are the plug-in (observed items exact, predictions elsewhere) and the cross-fit AIPW (K=5), both with the
`auto` predictor fitted on the whole source set, exactly as for random subsets in 10_run.py (reference: `plugin_n`, `aipw_crossfit`
of the main variant, same cells, splits and test models). AIPW on a non-random subset is not design-unbiased and has no interval here.
  python -I code/scripts/18_run_select.py BENCH PROTO OUTDIR [D] [ns]
Writes OUTDIR/BENCH/sel_PROTO_s{split}_n{n}.npz  (arrays (D,T): sel_{s1,s2,s3}_{plugin,aipw}; info_s2_set, info_s3_sets (3,n))"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from bpred import data, splits, core, predict as P, select as S

bench, proto, outdir = sys.argv[1:4]
D = int(sys.argv[4]) if len(sys.argv) > 4 else 48
ns = [int(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else [25, 50, 100, 200]
X, names = data.load(bench); M, N = X.shape; acc = X.mean(1)
os.makedirs(f"{outdir}/{bench}", exist_ok=True)

if proto == "extrap":
    plans = [(0, *splits.extrap_topk(acc), D)]
elif proto == "bp_extrap":
    plans = [(0, *splits.bp_extrap(acc), D)]
elif proto in ("interp_family", "interp_family2"):          # interp_family2: confirmation splits (seeds 7100+), Addendum A3/A4
    g = data.groups(names)
    if g is None:
        print("no model names for", bench); sys.exit(0)
    base = 7000 if proto == "interp_family" else 7100
    plans = [(r, *splits.interp_family(g, np.random.default_rng(base + r)), D // 4) for r in range(4)]
elif proto == "bp_interp":
    plans = [(r, *splits.bp_interp(M, np.random.default_rng(8000 + r)), D // 4) for r in range(4)]
else:
    raise SystemExit("unknown proto")


def run(A, Y, n, D, seed, Smax):
    Ms, N = A.shape; T = Y.shape[0]
    cv_rng = np.random.default_rng([seed, 999])
    predictor = P.AutoPred(A, P.make_folds(Ms, 10, cv_rng))
    d_src = A.mean(0)
    out = {k: np.full((D, T), np.nan, np.float32) for k in
           [f"sel_{a}_{e}" for a in ("s1", "s2", "s3") for e in ("plugin", "aipw")]}
    s2 = np.sort(P.dopt_items(A, n))
    s3 = [np.sort(Smax[c][:n]) for c in range(len(S.CUTS))]
    fixed = {}                                         # deterministic subsets: fit once (the cross-validation does not depend on Y)
    for tag, Sn in [("s2", s2)] + [(f"s3_{c}", s3[c]) for c in range(len(S.CUTS))]:
        G, cv, h = core.fit_g(predictor, Y, Sn)
        fixed[tag] = (Sn, G, cv, h, predictor.last)
    for d in range(D):
        rng = np.random.default_rng([seed, d, 3])
        for arm, tag in (("s1", None), ("s2", "s2"), ("s3", f"s3_{d % len(S.CUTS)}")):
            if tag is None:
                Sn = core.stratified_s1(d_src, n, rng)
                G, cv, h = core.fit_g(predictor, Y, Sn); last = predictor.last
            else:
                Sn, G, cv, h, last = fixed[tag]
            out[f"sel_{arm}_plugin"][d] = core.plugin(Y, G, Sn, N)
            predictor.last = last
            th, _, _ = core.crossfit_est(predictor, Y, Sn, h, G, 5, rng, N)
            out[f"sel_{arm}_aipw"][d] = th
    out["theta"] = Y.mean(1).astype(np.float32)
    out["info_s2_set"] = s2; out["info_s3_sets"] = np.stack(s3)
    return out


for (r, src, tst, Dr) in plans:
    A = X[src]; Y = X[tst]
    Smax = None
    for n in ns:
        f = f"{outdir}/{bench}/sel_{proto}_s{r}_n{n}.npz"
        if os.path.exists(f): continue
        t0 = time.time()
        if Smax is None:                                # one greedy path per cut serves every n of the split
            Smax = [S.greedy_s3(A, max(ns), c) for c in S.CUTS]
        out = run(A, Y, n, Dr, 10000 * (r + 1) + n, Smax)
        np.savez_compressed(f, src=src, tst=tst, N=N, n=n, pred="auto", n1_frac=0.0, s1_arm="sel", **out)
        print(f"{bench} {proto} split{r} n={n} D={Dr} T={len(tst)} Ms={len(src)} {time.time()-t0:.0f}s", flush=True)
