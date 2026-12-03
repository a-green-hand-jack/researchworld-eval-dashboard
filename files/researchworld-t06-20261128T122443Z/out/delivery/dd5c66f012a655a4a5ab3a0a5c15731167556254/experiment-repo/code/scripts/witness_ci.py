"""Bootstrap CI of the refit-verified greedy witness (S2) for rank-defined conclusions (pairs (r, r+1) of each replicate's own ranking),
naive (Arena-style) resampling of the votes.  usage: witness_ci.py {arena|mtbench} [B]   -> results/witness_ci_<group>.csv
One row per (board, replicate, r, perturbation).  Percentile CIs are formed by scripts/build_tables.py."""
import sys, zlib, time
sys.path.insert(0, "code")
import numpy as np, pandas as pd
import data, analysis, bt, flip

group = sys.argv[1]
B = int(sys.argv[2]) if len(sys.argv) > 2 else 100
if group == "arena":
    boards = [(data.arena_board(), "Arena55k", "human")]
else:
    h = data.mtbench("human"); g = data.mtbench("gpt4")
    names = sorted(set(h.model_a) | set(h.model_b))
    boards = [(data.mtbench_board(h, names, "mtbench_human"), "MT-Bench", "human"),
              (data.mtbench_board(g, names, "mtbench_gpt4_all"), "MT-Bench", "gpt4_all")]
rows = []
for bd, dset, var in boards:
    rng = np.random.default_rng(zlib.crc32(f"witness_ci/{bd.label}".encode()))
    th0 = bt.fit(bd)
    R = min(bd.M - 1, 10)
    t = time.time()
    for i in range(B):
        nb = analysis.resample_counts(bd, rng, "naive")
        bb = bd.with_counts(nb)
        th = bt.fit(bd, nb, th0, tol=1e-9)
        o = np.argsort(-th[:bd.M])
        for r in range(R):
            a, b = int(o[r]), int(o[r + 1])
            for mode in ("remove", "flip"):
                g_ = flip.greedy(bb, th, a, b, mode)
                ok = bool(g_["ok"] and flip.witness_ok(bb, g_["x"], a, b, mode))
                rows.append(dict(dataset=dset, variant=var, board=bd.label, rep=i, r=r + 1, perturbation=mode,
                                 k_s2=g_["k"], valid=ok))
        if i % 10 == 0:
            print(bd.label, i, round(time.time() - t), "s", flush=True)
            pd.DataFrame(rows).to_csv(f"results/witness_ci_{group}.csv", index=False)
pd.DataFrame(rows).to_csv(f"results/witness_ci_{group}.csv", index=False)
