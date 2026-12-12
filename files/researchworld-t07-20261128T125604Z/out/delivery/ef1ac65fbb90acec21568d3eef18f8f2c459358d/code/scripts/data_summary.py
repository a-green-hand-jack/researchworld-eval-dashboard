"""Table of data and splits: per benchmark counts, dedup, constants; per split numbers of sources/targets; family assignments."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import numpy as np, pandas as pd
from data import *

out = sys.argv[1] if len(sys.argv) > 1 else "results"
os.makedirs(out, exist_ok=True)
rows, srows, frows, drows = [], [], [], []
for b in BENCHES:
    Y, names, info = load_bench(b)
    if names is not None:
        info = dict(info, n_family_none=sum(family_of(x) is None or family_of(x) == "none" for x in names), n_size_unparsed=sum(size_b(x) is None or (isinstance(size_b(x), float) and np.isnan(size_b(x))) for x in names))
    rows.append(info)
    for s in make_splits(b, Y, names):
        Ys, Yt = Y[s["src"]], Y[s["tgt"]]
        acc = Yt.mean(1)
        # distance from sources (pre-registered): D_nn Hamming to nearest source; D_acc outside the source accuracy range
        D = np.array([np.abs(Ys - y[None, :]).mean(1).min() for y in Yt])
        sa = Ys.mean(1)
        Da = np.maximum(0, np.maximum(acc - sa.max(), sa.min() - acc))
        for j, (ti, d_, da_) in enumerate(zip(s["tgt"], D, Da)):
            drows.append(dict(bench=b, split=s["split"], fold=s["fold"], t=j, model=(names[ti] if names is not None else None), true_acc=float(acc[j]), D_nn=float(d_), D_acc=float(da_)))
        srows.append(dict(bench=b, split=s["split"], fold=s["fold"], n_src=len(s["src"]), n_tgt=len(s["tgt"]), n=Y.shape[1],
                          tgt_acc_mean=acc.mean(), tgt_acc_min=acc.min(), tgt_acc_max=acc.max(), src_acc_mean=sa.mean(),
                          Dnn_mean=D.mean(), Dnn_max=D.max(), Dacc_mean=Da.mean(), Dacc_max=Da.max()))
    if names is not None:
        for i, nm in enumerate(names):
            frows.append(dict(bench=b, model=nm, family=family_of(nm), size_b=size_b(nm), acc=float(Y[i].mean())))
pd.DataFrame(rows).to_csv(f"{out}/data_summary.csv", index=False)
pd.DataFrame(srows).to_csv(f"{out}/splits_summary.csv", index=False)
pd.DataFrame(frows).to_csv(f"{out}/model_families.csv", index=False)
pd.DataFrame(drows).to_csv(f"{out}/target_distances.csv", index=False)
