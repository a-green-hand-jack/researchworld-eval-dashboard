"""Source-only inner cross-validation that picks the best existing baseline (claim M's reference; Addendum A1 of protocol_frozen.md).
For each outer cell (benchmark, protocol, split, n) the outer protocol is replayed *inside the source set*: a pseudo-test part of the
source models is held out (top-k: the strongest k' source models; family: whole organisations, seed 9000+split; bp_extrap: the published
rule), the five baselines (anchor, irt_anchor, metabench: scripts/15; strat_prop, strat_neyman: scripts/16) are run on the rest and scored
against the pseudo-test models' true accuracies.  The outer test models are never used.
  python -I code/scripts/17_inner_cv.py BENCH PROTO OUTCSV [S seeds] [D draws] [ns] [split ids]
Writes one row per (split, n, method): inner_rmse (over seeds/draws and pseudo-test models), inner_T, inner_Ms.
"""
import sys, os, time, csv, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import numpy as np
from bpred import data, splits


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, fn)); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); return m


bp = _load("run15", "15_run_benchpred.py"); st = _load("run16", "16_run_strat.py")
import benchpred

bench, proto, outcsv = sys.argv[1:4]
S = int(sys.argv[4]) if len(sys.argv) > 4 else 3
D = int(sys.argv[5]) if len(sys.argv) > 5 else 50
ns = [int(x) for x in sys.argv[6].split(",")] if len(sys.argv) > 6 else [25, 50, 100, 200]
only = [int(x) for x in sys.argv[7].split(",")] if len(sys.argv) > 7 else None
X, names = data.load(bench); M, N = X.shape; acc = X.mean(1)
gr = data.groups(names)
if proto == "extrap":
    plans = [(0, *splits.extrap_topk(acc))]
elif proto == "bp_extrap":
    plans = [(0, *splits.bp_extrap(acc))]
elif proto == "interp_family":
    if gr is None: sys.exit(0)
    plans = [(r, *splits.interp_family(gr, np.random.default_rng(7000 + r))) for r in range(4)]
elif proto == "interp_family2":                                  # confirmation splits (Addendum A3)
    if gr is None: sys.exit(0)
    plans = [(r, *splits.interp_family(gr, np.random.default_rng(7100 + r))) for r in range(4)]
else:
    raise SystemExit("unknown proto")
METHODS = ["anchor", "irt_anchor", "metabench", "strat_prop", "strat_neyman"]
rows = []
if os.path.exists(outcsv):
    rows = list(csv.DictReader(open(outcsv)))
done = {(int(r["split"]), int(r["n"])) for r in rows}
os.makedirs(os.path.dirname(os.path.abspath(outcsv)), exist_ok=True)
for (r, src, tst) in plans:
    if only is not None and r not in only: continue
    A = X[src]; Ms = len(src); accs = acc[src]
    if proto in ("extrap",):
        i_in, i_out = splits.extrap_topk(accs)
    elif proto == "bp_extrap":
        i_in, i_out = splits.bp_extrap(accs)
    else:
        i_in, i_out = splits.interp_family(gr[src], np.random.default_rng(9000 + r))
    Ain, Yout = A[i_in], A[i_out]; theta = Yout.mean(1)
    for n in ns:
        if (r, n) in done: continue
        t0 = time.time(); res = {}
        for m in ["anchor", "irt_anchor", "metabench"]:
            Sm = 1 if m == "metabench" else S
            est = np.full((Sm, len(i_out)), np.nan)
            for s in range(Sm):
                obj = benchpred.all_methods[bp.REG[m]]()
                kw = dict(epochs=1) if m == "irt_anchor" else {}
                obj.fit(Ain, n, seed=1000 * r + s + 500, **kw)
                cs = np.asarray(obj.get_coreset()); est[s] = obj.predict(Yout[:, cs])
            res[m] = est
        o = st.run(Ain, Yout, n, D, seed=10000 * (r + 1) + n + 77)
        res["strat_prop"] = o["strat_prop"]; res["strat_neyman"] = o["strat_neyman"]
        for m in METHODS:
            e = res[m].astype(np.float64) - theta[None]
            rows.append(dict(benchmark=bench, protocol=proto, split=r, n=n, method=m, inner_rmse=float(np.sqrt(np.mean(e ** 2))),
                             inner_T=len(i_out), inner_Ms=len(i_in), seeds=res[m].shape[0]))
        with open(outcsv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        print(f"{bench} {proto} split{r} n={n} inner T={len(i_out)} Ms={len(i_in)} {time.time()-t0:.0f}s", flush=True)
