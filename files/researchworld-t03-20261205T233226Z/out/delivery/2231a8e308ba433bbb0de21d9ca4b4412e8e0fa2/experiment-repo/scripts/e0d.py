"""E0(d): prefix-of-stream runs (the grid design) vs freshly seeded runs at a single budget.
usage: e0d.py DATASET MODEL  -> $WORK/e0d/DATASET_MODEL.json
 (1) identity: same seed, single-budget call vs grid call -> max |phi difference| (must be 0: prefix property of the code).
 (2) distribution: per-instance reliability (top1, top3set, sign) of the stored grid runs vs R fresh runs with new seeds,
     two budgets, per estimator; paired over instances: mean difference, SE (over instances), z."""
import os, sys, json, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src")); sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "analysis"))
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from shapstab import estimators as E
from metrics import claim_scores
from run_cell import load_tables, budget_grid, EST

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
JSEL = (3, 6)   # indices into the grid: j=-3 and j=0 (default budget)
CL = ("top1", "top3set", "sign")


def main(name, kind, R=100, n_inst=100):
    V, PHI = load_tables(name, kind); d = PHI.shape[1]
    budgets = budget_grid(d); cid = zlib.crc32(f"{name}_{kind}".encode())
    z = np.load(f"{WORK}/scores/{name}_{kind}.npz")
    sel = budgets[list(JSEL)]
    ident = 0.0
    for i in range(3):
        for r in range(3):
            seed = int(np.random.SeedSequence([cid, i, r]).generate_state(1)[0] % (2 ** 31 - 1))
            a = E.run_estimators(V[i], d, budgets, seed, EST); b = E.run_estimators(V[i], d, sel, seed, EST)
            for e in EST:
                for k, kk in enumerate(JSEL):
                    x, y = a[e]["phi"][kk], b[e]["phi"][k]
                    if not (np.isnan(x).all() and np.isnan(y).all()):
                        ident = max(ident, float(np.max(np.abs(x - y))))
    out = dict(cell=f"{name}_{kind}", identity_max_abs_diff=ident, budgets=[int(x) for x in sel], rows=[])
    fresh = {e: {c: np.full((n_inst, R, len(sel)), np.nan) for c in CL} for e in EST}
    for i in range(n_inst):
        for r in range(R):
            seed = int(np.random.SeedSequence([cid, i, r, 77]).generate_state(1)[0] % (2 ** 31 - 1))
            res = E.run_estimators(V[i], d, sel, seed, EST)
            for e in EST:
                ph = res[e]["phi"][None]  # (1,B,d)
                s = claim_scores(np.nan_to_num(ph), PHI[i])
                for c in CL:
                    v = np.array(s[c], dtype=float).reshape(len(sel))
                    v[np.isnan(ph[0]).any(-1)] = np.nan
                    fresh[e][c][i, r] = v
    for e in EST:
        for c in CL:
            for k, kk in enumerate(JSEL):
                x = z[f"{c}__{e}"][:n_inst, :, kk]; f = fresh[e][c][:, :, k]
                rx = (np.nansum(x, 1) + 1) / (np.sum(~np.isnan(x), 1) + 2); rf = (np.nansum(f, 1) + 1) / (np.sum(~np.isnan(f), 1) + 2)
                dlt = rf - rx
                se = dlt.std(ddof=1) / np.sqrt(len(dlt))
                out["rows"].append(dict(est=e, claim=c, budget=int(sel[k]), grid_mean=float(rx.mean()), fresh_mean=float(rf.mean()),
                                        diff=float(dlt.mean()), se=float(se), z=float(dlt.mean() / se) if se > 0 else 0.0))
    os.makedirs(f"{WORK}/e0d", exist_ok=True)
    json.dump(out, open(f"{WORK}/e0d/{name}_{kind}.json", "w"), indent=1)
    zs = [r["z"] for r in out["rows"]]
    print(name, kind, "identity", ident, "max|z|", max(abs(np.array(zs))), "mean diff", np.mean([r["diff"] for r in out["rows"]]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
