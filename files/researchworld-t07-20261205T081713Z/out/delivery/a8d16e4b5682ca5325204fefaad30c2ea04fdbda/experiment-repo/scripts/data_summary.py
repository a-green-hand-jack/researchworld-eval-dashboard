import sys, json
sys.path.insert(0, "src")
import numpy as np
from bpexp import data
rows = []
for b in data.BENCHMARKS:
    Y, models = data.load(b)
    S, T = data.split(Y, "extrapolation")
    acc = Y.mean(1)
    uniq = len({tuple(c) for c in Y.T})
    fam = [data.family(m) for m in models]
    r = dict(bench=b, models=Y.shape[0], items=Y.shape[1], unique_items=uniq, mean_acc=float(acc.mean()),
             n_src=len(S), n_tgt=len(T), best_src=float(acc[S].max()), tgt_min=float(acc[T].min()), tgt_max=float(acc[T].max()),
             unsolved_by_src=float((Y[S].sum(0) == 0).mean()), n_families=len(set(fam)),
             n_families_tgt=len({fam[i] for i in T}), mean_src_acc=float(acc[S].mean()))
    rows.append(r); print(r)
json.dump(rows, open("results/data_summary.json", "w"), indent=1)
