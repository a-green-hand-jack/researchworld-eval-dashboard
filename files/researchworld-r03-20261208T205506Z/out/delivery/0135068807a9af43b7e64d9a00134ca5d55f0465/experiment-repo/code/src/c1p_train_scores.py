"""Training-side (nested) error of the simple-design selectors, for the C1' comparator chosen without held-out rows.
usage: python3 -I c1p_train_scores.py RUN_DIR OUT_CSV
For every split and held-out group of a leave-family-out run, the leverage-QR, reliability-only and wrapper orders are
rebuilt exactly as in protocol.py (same seeds, standardiser and PA-rank factor model, fitted on the training models
only) and each prefix S_k is scored by the training models' leave-one-model-out ridge error on the fixed targets T
(min over the ridge penalties; mean squared standardised error). Held-out rows are never used."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import core, protocol

run, out = sys.argv[1], sys.argv[2]
name = os.path.basename(run.rstrip("/"))
board = name.split("__")[0]
seed = int(re.search(r"_s(\d+)$", name).group(1))
bd = "results/boards"
X = pd.read_csv(f"{bd}/{board}_scores.csv", index_col=0).values
models = pd.read_csv(f"{bd}/{board}_models.csv")
groups = models.family.values
splits = pd.read_pickle(f"{run}/splits.pkl")
rows = []
for si, (P, T) in enumerate(splits):
    kg = protocol.kgrid(len(P))[:-1]
    for g in np.unique(groups):
        te = np.where(groups == g)[0]; tr = np.where(groups != g)[0]
        mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
        Ztr = (X[tr] - mu) / sd
        r_hat, _ = core.parallel_analysis(Ztr, np.random.default_rng([seed, si, int(te[0])]))
        B, psi = core.fit_fa(Ztr, r_hat)
        orders = {"reliab": core.reliability_order(psi, P, len(P)), "pivqr": core.pivoted_qr_order(Ztr, P, len(P)),
                  "wrapper": None}
        ow = core.wrapper_greedy_order(Ztr, P, T, min(24, len(P)))
        orders["wrapper"] = ow + [j for j in P if j not in ow]       # as protocol.py: rank-order filler beyond k=24
        Zt = Ztr[:, T]
        for s, o in orders.items():
            for k in kg:
                if k > len(o):
                    continue
                sse = core.ridge_loo_sse(Ztr[:, o[:k]], Zt, (0.3, 3.0, 30.0)).min()
                rows.append(dict(run=name, split=si + 100 * seed, group=g, selector=s, k=k, train_loo_mse=sse / Zt.size))
    print("split", si, flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
