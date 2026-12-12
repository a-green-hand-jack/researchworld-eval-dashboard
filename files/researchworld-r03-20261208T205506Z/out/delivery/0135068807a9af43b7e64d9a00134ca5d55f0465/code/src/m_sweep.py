"""E7 diagnostic: does the label-free selector (ours-pvgreedy-cv) beat the wrapper at small training size M?
usage: python3 -I m_sweep.py BOARD M_TOTAL DRAW OUT_DIR
Keeps whole random families of BOARD until >= M_TOTAL models are kept (so the number of training models of a
leave-family-out fold is about M_TOTAL minus one family), runs the nested leave-family-out protocol
(5 random P/T splits, selectors random / wrapper / ours-cv, imputers ridge / ppca-cv), writes per-model errors."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import protocol

board, Mt, draw, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
bd = "results/boards"
X = pd.read_csv(f"{bd}/{board}_scores.csv", index_col=0)
tasks = pd.read_csv(f"{bd}/{board}_tasks.csv"); models = pd.read_csv(f"{bd}/{board}_models.csv")
rng = np.random.default_rng([11, Mt, draw])
fams = rng.permutation(models.family.unique())
keep, n = [], 0
for f in fams:
    idx = np.where(models.family.values == f)[0]
    keep += list(idx); n += len(idx)
    if n >= Mt:
        break
keep = np.array(sorted(keep))
splits = protocol.make_splits(X.shape[1], 5, 0.3, 1000 + draw, tasks.category.values)
res = protocol.run_protocol(X.values[keep], models.family.values[keep], tasks.category.values, splits,
                            ["random", "wrapper", "ours_cv"], ["colmean", "ridge", "facv"], seed=1000 + draw, D_rand=100, D_slow=30,
                            keep_pred=False)
pc = res["per_case"]; pc["draw"] = draw; pc["M_total"] = len(keep); pc["M_req"] = Mt
pc["family"] = models.family.values[keep][pc.model.values]
os.makedirs(out, exist_ok=True)
pc.to_parquet(f"{out}/msweep_{board}_M{Mt}_d{draw}.parquet")
print("done", board, Mt, draw, len(keep), flush=True)
