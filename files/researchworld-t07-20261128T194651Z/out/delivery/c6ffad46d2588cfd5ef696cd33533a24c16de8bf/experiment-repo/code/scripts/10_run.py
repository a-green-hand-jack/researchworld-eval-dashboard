"""Run all cells of one (benchmark, protocol, variant).
  python -I scripts/10_run.py BENCH PROTO OUTDIR [D] [ns] [pred] [n1_frac] [s1_arm]
PROTO: extrap | interp_family | interp_family2 | bp_extrap | bp_interp   (see bpred/splits.py)
pred: auto | ridge | lr | src (src: n1=0 difference estimator with the source-mean predictor) ; n1_frac: pilot share of n ;
s1_arm: uniform | strat | dopt
Writes OUTDIR/BENCH/PROTO_s{split}_n{n}.npz  (arrays (D,T) per method, theta, source/test indices).
Variant-independent baselines (random mean, regression, published AIPW) are stored only for the default variant."""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from bpred import data, splits, core

bench, proto, outdir = sys.argv[1:4]
D = int(sys.argv[4]) if len(sys.argv) > 4 else 200
ns = [int(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else [25, 50, 100, 200]
pred = sys.argv[6] if len(sys.argv) > 6 else "auto"
n1f = float(sys.argv[7]) if len(sys.argv) > 7 else 0.5
s1arm = sys.argv[8] if len(sys.argv) > 8 else "uniform"
default_variant = (pred == "auto" and n1f == 0.5 and s1arm == "uniform")
X, names = data.load(bench); M, N = X.shape; acc = X.mean(1)
os.makedirs(f"{outdir}/{bench}", exist_ok=True)

if proto == "extrap":
    plans = [(0, *splits.extrap_topk(acc), D)]
elif proto == "bp_extrap":
    plans = [(0, *splits.bp_extrap(acc), D)]
elif proto in ("interp_family", "interp_family2"):      # interp_family2: confirmation splits (seeds 7100+), Addendum A3
    g = data.groups(names)
    if g is None:
        print("no model names for", bench, "- family split impossible"); sys.exit(0)
    R = 4; plans = []; base = 7000 if proto == "interp_family" else 7100
    for r in range(R):
        s, t = splits.interp_family(g, np.random.default_rng(base + r)); plans.append((r, s, t, D // R))
elif proto == "bp_interp":
    R = 4; plans = []
    for r in range(R):
        s, t = splits.bp_interp(M, np.random.default_rng(8000 + r)); plans.append((r, s, t, D // R))
else:
    raise SystemExit("unknown proto")

for (r, src, tst, Dr) in plans:
    for n in ns:
        f = f"{outdir}/{bench}/{proto}_s{r}_n{n}.npz"
        if os.path.exists(f): continue
        t0 = time.time()
        if pred == "src":
            out = core.run_cell_src(X[src], X[tst], n, Dr, seed=10000 * (r + 1) + n)
        else:
            out = core.run_cell(X[src], X[tst], n, Dr, seed=10000 * (r + 1) + n, pred=pred, n1_frac=n1f,
                                s1_arm=s1arm, baselines=default_variant)
        np.savez_compressed(f, src=src, tst=tst, N=N, n=n, pred=pred, n1_frac=n1f, s1_arm=s1arm, **out)
        print(f"{bench} {proto} split{r} n={n} D={Dr} T={len(tst)} Ms={len(src)} {time.time()-t0:.0f}s", flush=True)
