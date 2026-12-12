"""Write the grids (JSON cell lists) used by the experiments. Usage: make_grids.py OUTDIR"""
import json, sys, itertools
out = sys.argv[1]


def dump(name, cells):
    for i, c in enumerate(cells): c["id"] = i
    json.dump(cells, open(f"{out}/{name}.json", "w"))
    print(name, len(cells))


# E4/E1 synthetic (non-adaptive search): protocols on
dump("synth_e4", [dict(gen="S", n=n, K=K, proc="rs", params={}, protocols=True)
                  for n in [50, 100, 200, 400, 800] for K in [1, 4, 16, 64]])
# E5 synthetic adaptivity sweep: greedy hill-climb with `rounds` adaptive rounds at fixed nominal K=64
dump("synth_e5", [dict(gen="S", n=n, K=64, proc="greedy", params=dict(rounds=r, beta=b), protocols=True)
                  for n in [100, 400] for r in [1, 2, 4, 8, 16, 63] for b in [0.0, 6.0]])
# E1/E2 synthetic Delta grid (no protocols; decade-plus range of n)
dump("synth_e1", [dict(gen="S", n=n, K=K, proc=p, params={}, protocols=False)
                  for n in [50, 100, 200, 400, 800, 1600, 3200] for K in [1, 2, 4, 8, 16, 32, 64, 128] for p in ["rs", "sh"]])

# E0 resolution / real-arm-shaped grid (N=1000 pool, <=40 candidates per generator): n over a full decade, K up to 40
RES_N = [30, 50, 100, 200, 300]; RES_K = [1, 4, 16, 40]
dump("res_rs", [dict(gen=g, n=n, K=K, proc="rs", params={}, protocols=True) for g in ["S", "D"] for n in RES_N for K in RES_K])
dump("res_sh_greedy", [dict(gen="S", n=n, K=K, proc=p, params={}, protocols=True) for p in ["sh", "greedy"] for n in RES_N for K in RES_K if K > 1])

# Real arm (160 configs: Ti, Tf, P, D x 40; pool N=1000): replay grids. D cells with n=30 contain the 12-question reservoir (40% of S).
REAL_N = [30, 50, 100, 200, 300]; REAL_K = [1, 4, 16, 40]; GENS = ["Ti", "Tf", "P", "D"]
dump("real_rs", [dict(gen=g, n=n, K=K, proc="rs", params={}, protocols=True) for g in GENS for n in REAL_N for K in REAL_K])
dump("real_sh_greedy", [dict(gen=g, n=n, K=K, proc=p, params={}, protocols=True) for g in GENS for p in ["sh", "greedy"] for n in REAL_N for K in REAL_K if K > 1])
# adaptivity sweep (E5, real): greedy hill-climb at K=16 with `rounds` adaptive rounds (rounds=1 is non-adaptive batch)
dump("real_e5", [dict(gen=g, n=n, K=16, proc="greedy", params=dict(rounds=r, beta=b), protocols=True)
                 for g in ["Ti", "P"] for n in [50, 200] for r in [1, 3, 15] for b in [0.0, 6.0]])
