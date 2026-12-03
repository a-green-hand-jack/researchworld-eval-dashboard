"""E3 plan: variance components. Per (dataset, model): 5 retrain seeds (background fixed to seed 0's draw) and 4 further
background draws (model fixed to seed 0); N=100 instances, R=3 runs of arm B at 16d coalitions and at the library default
(d>=12 only; for d<=11 the default enumerates). No MLP enumeration at d=20 (50 s/instance): variance components use arm B runs."""
import json, sys
from plan import D, MODELS
R = 3
NS = {"german": 100, "pima": 100, "gmsc": 100, "acsincome": 100, "acspubcov": 60}
sel = sys.argv[1].split(",") if len(sys.argv) > 1 else ["german", "pima", "gmsc", "acsincome"]
out = open("../jobs/" + (sys.argv[2] if len(sys.argv) > 2 else "e3_cells.txt"), "w")
for ds in sel:
    N = NS[ds]; d = D[ds]; cap = 2 ** d - 2
    spec = {"B": {min(16 * d, cap): [N, R]}}
    if 2 * d + 2048 < cap: spec["B"][2 * d + 2048] = [N, R]
    for mk in MODELS:
        ne = N if not (mk == "mlp" and d >= 12) else 0
        for r in range(5):
            out.write(f"{ds} {mk} e3 {ne} {r} 0 {json.dumps(spec).replace(' ', '')}\n")
        for b in range(1, 5):
            out.write(f"{ds} {mk} e3 {ne} 0 {b} {json.dumps(spec).replace(' ', '')}\n")
