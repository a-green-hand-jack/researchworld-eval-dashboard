"""E4 / R3, within-board complement: leave-one-family-out (LOFO) R^2 of log price from the rule-specific gap vs gap + dispersion + correlation, board by board.
The pre-registered R3 test (predictors.py) transfers a fit across boards of different m and scale; its held-out R^2 is dominated by that mismatch. This table asks the
within-board question: does gap alone predict log price of an unseen model family, and do the extra features add to it?
usage: predictors_within.py TABLES_DIR   reads price.csv (own-leader incumbent, targets with gap > 0 and finite depth); writes predictors_within.csv.
CI: cluster bootstrap over target families of the pooled LOFO predictions (the fit is not refitted inside the bootstrap)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from stats import r2_heldout
from predictors_feats import features, design, MODELS
T = sys.argv[1]; NB = int(os.environ.get("NBOOT", 2000))
p = pd.read_csv(f"{T}/price.csv"); p = p[p.incumbent == "own"]
rows = []
for B in (10.0, 100.0):
    q = p[(p.B == B) & (p.gap > 0) & (p.depth_star > 0) & np.isfinite(p.depth_star)]
    for board, qb in q.groupby("board"):
        qb = features(board, qb); qb["y"] = np.log(qb.depth_star)
        for rule, qr in qb.groupby("rule"):
            qr = qr.reset_index(drop=True); fam = pd.factorize(qr.family)[0]; k = fam.max() + 1
            if len(qr) < 12 or k < 4: continue
            preds = {}
            for name, cols in MODELS.items():
                X = design(qr, cols); pr = np.full(len(qr), np.nan)
                for c in range(k):
                    te = fam == c; tr = ~te
                    if tr.sum() <= X.shape[1]: continue
                    pr[te] = X[te] @ np.linalg.lstsq(X[tr], qr.y.values[tr], rcond=None)[0]
                preds[name] = pr
            y = qr.y.values; grp = [np.flatnonzero(fam == c) for c in range(k)]; rng = np.random.default_rng(23)
            picks = [np.concatenate([grp[c] for c in rng.integers(0, k, k)]) for _ in range(NB)]
            for name in MODELS:
                r2 = r2_heldout(y, preds[name]); bs = [r2_heldout(y[ix], preds[name][ix]) for ix in picks]
                dl = np.nan; lo = hi = np.nan
                if name != "gap":
                    dl = r2 - r2_heldout(y, preds["gap"]); db = [r2_heldout(y[ix], preds[name][ix]) - r2_heldout(y[ix], preds["gap"][ix]) for ix in picks]
                    lo, hi = np.nanpercentile(db, [2.5, 97.5])
                rows.append(dict(board=board, rule=rule, B=B, model=name, r2_lofo=r2, ci_lo=np.nanpercentile(bs, 2.5), ci_hi=np.nanpercentile(bs, 97.5),
                                 delta_vs_gap=dl, delta_ci_lo=lo, delta_ci_hi=hi, n=len(qr), n_clusters=k))
r = pd.DataFrame(rows); r.to_csv(f"{T}/predictors_within.csv", index=False)
print(r[r.B == 100.0].pivot_table(index=["board", "rule"], columns="model", values="r2_lofo").round(2).to_string())
print(r[(r.B == 100.0) & (r.model != "gap") & (r.model != "rank")][["board", "rule", "model", "delta_vs_gap", "delta_ci_lo", "delta_ci_hi"]].round(2).to_string())
