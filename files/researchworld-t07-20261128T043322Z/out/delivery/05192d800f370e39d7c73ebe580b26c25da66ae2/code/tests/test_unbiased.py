"""Unit test: design-unbiasedness of source-only (exact) and sample-split (approximate, low power here) estimators (Monte Carlo over subset draws,
fixed target models), and measured bias of same-sample variants. Usage: python tests/test_unbiased.py <benchmark> <n> <draws> [designs, comma list]"""
import sys, os, numpy as np, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src import data
from src.estimators import Src, estimate, target_cache
from src.designs import Designs

bench, n, R = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
Y, names = data.load(bench)
M = Y.shape[0]
rng0 = np.random.default_rng(1)
perm = rng0.permutation(M)
tg, sr = perm[: M // 5][:20], perm[M // 5:]
src = Src(Y[sr], d=2, steps=200)
src.set_regime("iid")  # fixes the single source column of pair_fix (sources and regime only)
tgt = target_cache(src, Y[tg])
des = Designs(src, n, seed=0)
rng = np.random.default_rng(2)
t0 = time.time()
for kind in (sys.argv[4].split(",") if len(sys.argv) > 4 else ["srs", "strat", "neyman", "anchor"]):
    acc = {}
    covered = {}
    for r in range(R):
        I, pi = des.draw(kind, rng)
        out, ci = estimate(src, tgt, I, pi, kind, rng)
        for k, v in out.items():
            acc.setdefault(k, []).append(v - tgt["theta"])
        for k, h in ci.items():
            if k.startswith("lam"): continue
            covered.setdefault(k, []).append(np.abs(out[k] - tgt["theta"]) <= h)
    print(f"== {bench} n={n} design={kind} draws={R} ({time.time()-t0:.0f}s)")
    print(f"{'estimator':14s} {'mean signed err (avg over targets)':>36s} {'max |bias|/MCse over targets':>30s} {'rmse':>8s} {'cover95':>8s}")
    for k, v in acc.items():
        v = np.array(v)  # [R,T]
        b = v.mean(0); se = v.std(0, ddof=1) / np.sqrt(R)
        z = np.abs(b) / np.maximum(se, 1e-12)
        cv = np.mean(covered[k]) if k in covered else float("nan")
        print(f"{k:14s} {b.mean():36.5f} {z.max():30.2f} {np.sqrt((v**2).mean()):8.4f} {cv:8.3f}")
