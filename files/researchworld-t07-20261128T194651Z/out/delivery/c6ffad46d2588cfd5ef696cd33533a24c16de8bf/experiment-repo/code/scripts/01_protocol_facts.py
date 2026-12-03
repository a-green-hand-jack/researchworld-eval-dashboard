"""Protocol facts per benchmark after cleaning, and the near-twin diagnostic of the splits.
python -I code/scripts/01_protocol_facts.py OUTDIR"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd, joblib
from bpred import data, splits

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
rows, twin = [], []
for b in data.ALL:
    X, names = data.load(b); M, N = X.shape; acc = X.mean(1)
    raw = np.asarray(joblib.load(f"{data.DATA_DIR}/scores/{b}.jbl")).shape[0]
    g = data.groups(names)
    k = splits.topk_size(M)
    row = dict(benchmark=b, suite="openllm" if b in data.OPENLLM else "helm", raw_models=raw, models=M, N=N,
               zero_acc_dropped=int(((np.asarray(joblib.load(f"{data.DATA_DIR}/scores/{b}.jbl")).mean(1)) <= 1e-8).sum()),
               topk=k, topk_source=M - k)
    if g is not None:
        ug, cnt = np.unique(g, return_counts=True)
        row.update(families=len(ug), singleton_families=int((cnt == 1).sum()), largest_family=int(cnt.max()),
                   largest_family_name=ug[cnt.argmax()], bare_names=int(sum("/" not in n and "_" not in n for n in names)))
        T = [len(splits.interp_family(g, np.random.default_rng(7000 + r))[1]) for r in range(4)]
        row.update(family_test_sizes="/".join(map(str, T)))
    rows.append(row)
    # near-twin diagnostic: for each test model, max item-agreement with any source model
    def twins(src, tst):
        agree = (X[tst][:, None, :] == X[src][None, :, :]).mean(2)
        return agree.max(1)
    sp = {"topk": [splits.extrap_topk(acc)]}
    sp["random25"] = [splits.bp_interp(M, np.random.default_rng(8000 + r)) for r in range(4)]
    if g is not None:
        sp["family"] = [splits.interp_family(g, np.random.default_rng(7000 + r)) for r in range(4)]
    for p, lst in sp.items():
        a = np.concatenate([twins(s, t) for s, t in lst])
        twin.append(dict(benchmark=b, split=p, test_models=len(a), max_agree_mean=a.mean(), max_agree_median=np.median(a),
                         max_agree_p90=np.percentile(a, 90), frac_agree_ge_0_95=(a >= .95).mean()))
pd.DataFrame(rows).to_csv(f"{out}/protocol_facts.csv", index=False)
pd.DataFrame(twin).to_csv(f"{out}/near_twin.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 30)
print(pd.DataFrame(rows).to_string()); print(pd.DataFrame(twin).round(3).to_string())
