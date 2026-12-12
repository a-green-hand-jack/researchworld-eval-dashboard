"""Write the real-arm replay grids for the configs the matrix has completed: K per generator in {1, 4, 16, K_g} (K_g = completed configs of
that generator, the generator's K_max), capped at K_g. Usage: make_real_grids.py MATRIX_DIR OUTDIR
Writes real_rs.json (random search), real_sh_greedy.json (successive halving and greedy) and real_e5.json (greedy adaptivity sweep at K = min(16, K_g))."""
import json, sys, numpy as np
mdir, out = sys.argv[1:3]
z = np.load(mdir + "/pool_matrix.npz", allow_pickle=True)
gens = [g for g in ["Ti", "Tf", "P", "D"] if (z["gen"] == g).any()]
cnt = {g: int((z["gen"] == g).sum()) for g in gens}
N = [30, 50, 100, 200, 300]
Ks = {g: sorted({k for k in (1, 4, 16, cnt[g]) if k <= cnt[g]}) for g in gens}


def dump(name, cells):
    for i, c in enumerate(cells): c["id"] = i
    json.dump(cells, open(f"{out}/{name}.json", "w")); print(name, len(cells), cnt)


dump("real_rs", [dict(gen=g, n=n, K=K, proc="rs", params={}, protocols=True) for g in gens for n in N for K in Ks[g]])
dump("real_sh_greedy", [dict(gen=g, n=n, K=K, proc=p, params={}, protocols=True) for g in gens for p in ["sh", "greedy"] for n in N for K in Ks[g] if K > 1])
dump("real_qaware", [dict(gen=g, n=n, K=K, proc="qaware", params=dict(rounds=4), protocols=True) for g in gens for n in N for K in (4, 16) if K <= cnt[g]])
dump("real_e5", [dict(gen=g, n=n, K=min(16, cnt[g]), proc="greedy", params=dict(rounds=r, beta=b), protocols=True)
                 for g in gens if cnt[g] >= 4 for n in [50, 200] for r in sorted({1, 3, min(15, min(16, cnt[g]) - 1)}) for b in [0.0, 6.0]])
