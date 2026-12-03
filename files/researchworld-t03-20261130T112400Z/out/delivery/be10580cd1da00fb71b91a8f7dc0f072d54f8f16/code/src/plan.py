"""Grid plan (E2): which (dataset, model, arm, budget) cells run with which N (instances) and R (runs), and the
CPU-hour estimate from the pilot cost model. Prints the table; `python plan.py jobs` writes jobs/*.sh commands."""
import json, sys
import numpy as np
from grid import budgets

US_ROW = {"lr": 0.73, "rf": 2.86, "gbdt": 2.25, "mlp": 2.97}      # pilot, median over runs with >=1000 coalitions
OVERHEAD = {"lr": 0.0007, "rf": 0.02, "gbdt": 0.004, "mlp": 0.002}   # per run, pilot small-budget medians
D = {"german": 20, "pima": 8, "gmsc": 10, "acsincome": 10, "acspubcov": 18}
MODELS = ["lr", "rf", "gbdt", "mlp"]
NMAX = {"german": 200, "pima": 200, "gmsc": 200, "acsincome": 200, "acspubcov": 60}
EXACT_N = {("german", "mlp"): 60}


def cell_spec(ds, mk):
    d = D[ds]; bl = budgets(d); cap = 2 ** d - 2; default = min(2 * d + 2048, cap)
    N = NMAX[ds]
    if (ds, mk) in EXACT_N: N = EXACT_N[(ds, mk)]
    spec = {"B": {}, "D": {}}
    big = [s for s in bl if s > default]            # 4x default (only when d>=12)
    for s in bl:
        n, r = (N, 20)
        if s in big: n, r = (min(N, 60), 10)       # 4x-default point: thinner (cost)
        if ds == "acspubcov": r = 10
        spec["B"][s] = [n, r]
        spec["D"][s] = [n, r]
    if d >= 12 or True:
        if 500 <= cap and 500 not in spec["D"]:
            spec["D"][500] = [N, 20 if ds != "acspubcov" else 10]   # permutation default max_evals=500
    # B at the enumerating default (d<=11): deterministic, 2 runs suffice (identical by construction)
    if default == cap:
        spec["B"][cap] = [N, 2]
    if d >= 12:
        spec["A_kernel"] = {0: [min(N, 100), 20 if ds != "acspubcov" else 10]}
    else:
        spec["A_kernel"] = {0: [min(N, 40), 2]}
    return spec


def est_hours(mk, d, spec):
    tot = 0.0
    for arm, bl in spec.items():
        for s, (n, r) in bl.items():
            if arm == "A_kernel": per = 0.45 + 0.1; s_eff = 2 * d + 2048 if d >= 12 else 2 ** d - 2
            else: s_eff = s
            per = OVERHEAD[mk] + US_ROW[mk] * 1e-6 * s_eff * 100 + (0.5 if arm == "A_kernel" else 0)
            tot += per * n * r
    return tot / 3600


def exact_hours(ds, mk):
    if mk == "mlp" and D[ds] >= 12:
        n = EXACT_N.get((ds, mk), NMAX[ds])
        return n * (50 if D[ds] == 20 else 12) / 3600
    return 0.0


if __name__ == "__main__":
    rows = []; total = 0
    for ds in D:
        for mk in MODELS:
            sp = cell_spec(ds, mk); h = est_hours(mk, D[ds], sp) + exact_hours(ds, mk); total += h
            rows.append((ds, mk, D[ds], h))
            print(f"{ds:10s} {mk:5s} d={D[ds]:2d} est CPU-h {h:5.2f}  B:{ {s:tuple(v) for s,v in sp['B'].items()} }")
    print("TOTAL E2 est CPU-h:", round(total, 1))
    if len(sys.argv) > 1 and sys.argv[1] == "jobs":
        import os; os.makedirs("../jobs", exist_ok=True)  # run from src/
        sel_ds = sys.argv[2].split(",") if len(sys.argv) > 2 else [x for x in D if x != "acspubcov"]   # default: E2 core grid
        with open("../jobs/" + (sys.argv[3] if len(sys.argv) > 3 else "e2_cells.txt"), "w") as f:
            for ds in sel_ds:
                for mk in MODELS:
                    sp = cell_spec(ds, mk); d = D[ds]; cap = 2 ** d - 2; default = min(2 * d + 2048, cap)
                    ne = EXACT_N.get((ds, mk), NMAX[ds])
                    parts = {"ref": ({}, ne), "A": ({"A_kernel": sp.pop("A_kernel")}, 0)}
                    for part, sel in (("lo", lambda s: s < default), ("def", lambda s: s == default), ("big", lambda s: s > default)):
                        ps = {arm: {s: v for s, v in bl.items() if sel(s)} for arm, bl in sp.items()}
                        ps = {a: b for a, b in ps.items() if b}
                        if ps: parts[part] = (ps, 0)
                    for part, (ps, n) in parts.items():
                        f.write(f"{ds} {mk} {part} {n} {json.dumps(ps).replace(' ', '')}\n")
