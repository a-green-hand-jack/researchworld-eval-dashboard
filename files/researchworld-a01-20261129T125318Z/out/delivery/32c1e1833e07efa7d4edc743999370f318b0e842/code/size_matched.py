"""Size-matched cap (OLLB boards): a target of #Params = p may be raised on task j only up to the best score on j among
all (clean) models of the dataset with 0 < #Params <= p (other than the target), just above it; compared with the same
cap without the size restriction ('full_best', all clean models of the dataset).  Targets: rows 2..31 of the top-100 board.
   python code/size_matched.py <ollfine|oll6raw|ollbbh24> <out.csv>      (rows with unknown #Params, i.e. <= 0, are skipped)
For every target and rule: breadth k* and depth under both caps (exact solvers)."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, datasets
from run_grid import rules_for

RULES = ["min", "geo", "mean", "q25", "median", "q75", "borda", "plurality", "copeland"]

def main(ds, out):
    board = datasets.load(ds, 100, clean=True); allm = datasets.load(ds, None, clean=True)
    par = pd.read_csv(datasets.D / "oll_coarse_raw.csv", index_col=0)["#Params (B)"]
    X = board.values; n, m = X.shape; rules = {r: v for r, v in rules_for(m).items() if r in RULES}; A = allm.values; pa = par.loc[allm.index].values
    rows = []; t0 = time.time()
    for t in range(1, 31):
        name = board.index[t]; p = par.loc[name]
        if not p > 0: continue
        others = (allm.index != name)
        def lvl(mask): return np.minimum(1.0, A[mask & others].max(0) + I.ETA)
        capv = {"full_best": ("vec", lvl(np.ones(len(A), bool))), "size_matched": ("vec", lvl((pa > 0) & (pa <= p)))}
        for rname, rule in rules.items():
            for cname, cap in capv.items():
                try: k = I.breadth(X, t, rule, cap); d = I.depth(X, t, rule, cap)
                except I.SolverLimit: k, d = np.nan, np.nan
                rows.append(dict(dataset=ds, target=name, rank_mean=t + 1, params_B=p, rule=rname, cap=cname, m=m, breadth=k,
                                 depth=np.inf if d is None else d, n_models_in_cap_pool=int(((pa > 0) & (pa <= p) & others).sum() if cname == "size_matched" else others.sum())))
        print("target", t, round(time.time() - t0), "s", flush=True); pd.DataFrame(rows).to_csv(out, index=False)

if __name__ == "__main__":
    main(*sys.argv[1:3])
