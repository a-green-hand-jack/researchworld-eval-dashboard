"""E0: data audit. Writes results/e0_audit.csv"""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scipy import stats
from pwci.data import DATASETS, load, load_raw

rows = []
for name in DATASETS:
    Y, f, X = load(name)
    raw = load_raw(name)
    uy, uf = np.unique(Y), np.unique(f)
    r = dict(dataset=name, M=len(Y), Y_type="binary" if len(uy) == 2 else ("integer" if np.all(Y == np.round(Y)) else "continuous"),
             f_type="binary" if len(uf) == 2 else "score", n_unique_f=len(uf), mean_Y=Y.mean(), sd_Y=Y.std(), mean_f=f.mean(), sd_f=f.std(),
             corr=np.corrcoef(Y, f)[0, 1], has_X=X is not None, X_dim=0 if X is None else X.shape[1])
    if name == "ballots":
        fu = raw["Yhat_unlabeled"]
        r["N_unlabeled_given"] = len(fu)
        r["mean_f_unlabeled"] = fu.mean()
        # labeled vs unlabeled predictor means (binary f): two-proportion z test
        p1, p2, n1, n2 = f.mean(), fu.mean(), len(f), len(fu)
        pp = (p1 * n1 + p2 * n2) / (n1 + n2)
        z = (p1 - p2) / np.sqrt(pp * (1 - pp) * (1 / n1 + 1 / n2))
        r["labeled_vs_unlabeled_f_mean_z"] = z
        r["labeled_vs_unlabeled_f_mean_p"] = 2 * stats.norm.sf(abs(z))
    if name == "plankton":
        fu, yu = raw["Yhat_unlabeled"], raw["Y_unlabeled"]
        r["N_unlabeled_given"] = len(fu)
        r["mean_f_unlabeled"] = fu.mean()
        r["mean_Y_unlabeled(2014 truth)"] = yu.mean()
        r["corr_2014"] = np.corrcoef(yu, fu)[0, 1]
    rows.append(r)
df = pd.DataFrame(rows)
df.to_csv("results/e0_audit.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(df.round(4).to_string())
