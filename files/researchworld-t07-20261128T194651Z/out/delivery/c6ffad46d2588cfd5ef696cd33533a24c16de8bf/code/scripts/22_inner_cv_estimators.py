"""Source-only inner cross-validation for the single-phase estimators of arm R (analysis request #6; Addendum A4 of protocol_frozen.md).
Same replay rule as 17_inner_cv.py (Addendum A1): the outer protocol is replayed *inside the source set* (top-k: strongest k' source
models held out; family: whole organisations of the source set, seed 9000+split) and each candidate is run on the rest, scored against
the pseudo-test models' true accuracies.  The outer test models are never used.  Candidates run here (the five baselines are in 17):
  random_mean      mean of a uniform random n-subset (D draws)
  plugin_n         plug-in, `auto` predictor, uniform random n-subset (D draws)
  aipw_crossfit    cross-fit AIPW (K=5), `auto` predictor, uniform random n-subset (same draws as plugin_n)
  sel_s1_plugin    plug-in, `auto`, stratified-by-source-difficulty n-subset (D draws; arm S1)
  se_anchor_plugin plug-in, `auto`, on the coreset of `anchor` (S seeds; arm "existing selection")
  python -I code/scripts/22_inner_cv_estimators.py BENCH PROTO OUTCSV [S seeds] [D draws] [ns] [split ids]
Writes one row per (split, n, method): inner_rmse (over draws/seeds and pseudo-test models), inner_T, inner_Ms."""
import sys, os, time, csv, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import numpy as np
from bpred import data, splits, core, predict as P


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, fn)); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); return m


bp = _load("run15", "15_run_benchpred.py")
import benchpred

bench, proto, outcsv = sys.argv[1:4]
S = int(sys.argv[4]) if len(sys.argv) > 4 else 3
D = int(sys.argv[5]) if len(sys.argv) > 5 else 50
ns = [int(x) for x in sys.argv[6].split(",")] if len(sys.argv) > 6 else [50, 100]
only = [int(x) for x in sys.argv[7].split(",")] if len(sys.argv) > 7 else None
X, names = data.load(bench); M, N = X.shape; acc = X.mean(1)
gr = data.groups(names)
if proto == "extrap":
    plans = [(0, *splits.extrap_topk(acc))]
elif proto in ("interp_family", "interp_family2"):
    if gr is None: sys.exit(0)
    base = 7000 if proto == "interp_family" else 7100
    plans = [(r, *splits.interp_family(gr, np.random.default_rng(base + r))) for r in range(4)]
else:
    raise SystemExit("unknown proto")
rows = []
if os.path.exists(outcsv):
    rows = list(csv.DictReader(open(outcsv)))
done = {(int(r["split"]), int(r["n"])) for r in rows}
os.makedirs(os.path.dirname(os.path.abspath(outcsv)), exist_ok=True)
for (r, src, tst) in plans:
    if only is not None and r not in only: continue
    A = X[src]; Ms = len(src); accs = acc[src]
    if proto == "extrap":
        i_in, i_out = splits.extrap_topk(accs)
    else:
        i_in, i_out = splits.interp_family(gr[src], np.random.default_rng(9000 + r))
    Ain, Yout = A[i_in], A[i_out]; theta = Yout.mean(1); T = len(i_out); Min = len(i_in)
    d_src = Ain.mean(0)
    for n in ns:
        if (r, n) in done: continue
        t0 = time.time(); seed = 10000 * (r + 1) + n + 177
        predictor = P.AutoPred(Ain, P.make_folds(Min, 10, np.random.default_rng([seed, 999])))
        est = {m: np.full((D, T), np.nan) for m in ("random_mean", "plugin_n", "aipw_crossfit", "sel_s1_plugin")}
        for d in range(D):
            rng = np.random.default_rng([seed, d])
            Sn = np.sort(rng.permutation(N)[:n])
            est["random_mean"][d] = Yout[:, Sn].mean(1)
            Gn, cvn, hn = core.fit_g(predictor, Yout, Sn); last = predictor.last
            est["plugin_n"][d] = core.plugin(Yout, Gn, Sn, N)
            predictor.last = last
            est["aipw_crossfit"][d] = core.crossfit_est(predictor, Yout, Sn, hn, Gn, 5, rng, N)[0]
            rng3 = np.random.default_rng([seed, d, 3])
            S1 = core.stratified_s1(d_src, n, rng3)
            G1, cv1, h1 = core.fit_g(predictor, Yout, S1)
            est["sel_s1_plugin"][d] = core.plugin(Yout, G1, S1, N)
        ea = np.full((S, T), np.nan)
        for s in range(S):
            obj = benchpred.all_methods[bp.REG["anchor"]]()
            obj.fit(Ain, n, seed=1000 * r + s + 500)
            cs = np.sort(np.asarray(obj.get_coreset()))
            G, cv, h = core.fit_g(predictor, Yout, cs)
            ea[s] = core.plugin(Yout, G, cs, N)
        est["se_anchor_plugin"] = ea
        for m, e in est.items():
            err = e - theta[None]
            rows.append(dict(benchmark=bench, protocol=proto, split=r, n=n, method=m, inner_rmse=float(np.sqrt(np.mean(err ** 2))),
                             inner_T=T, inner_Ms=Min, seeds=e.shape[0]))
        with open(outcsv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        print(f"{bench} {proto} split{r} n={n} inner T={T} Ms={Min} {time.time()-t0:.0f}s", flush=True)
