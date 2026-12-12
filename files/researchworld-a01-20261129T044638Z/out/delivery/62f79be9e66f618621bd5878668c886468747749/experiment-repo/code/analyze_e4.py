"""E4: predictors of log price (free depth in mean-task-sigma units) across targets, fit on one board and tested on another.
Prices are per task and in mean-task-sigma units; gaps are in sd of the rule\'s scores over models. Features per target t (incumbent = best rival under the official rule): rule-specific log gap (R3), concentration of deficits to the incumbent
(Herfindahl share of the deficit vector), share of tasks where t is behind the incumbent, deficit dispersion (CV), and
the mean task-task correlation over the top-30 models (board property, constant within board).
Models: gap only vs gap + shape features.  Reported: in-board leave-one-family-out R2 and cross-board R2.  Usage: analyze_e4.py R3GAPCSV OUTDIR"""
import sys, os
import numpy as np, pandas as pd
import boards
from analyze_e1_boards import board_matrix

gap_csv, outdir = sys.argv[1], sys.argv[2]; os.makedirs(outdir, exist_ok=True)
G = pd.read_csv(gap_csv)
G = G[(G.gap > 0) & (G.depth > 0) & np.isfinite(G.depth)].copy()
feat = {}
for b in G.board.unique():
    Bd = board_matrix(b); S = Bd["S"]; off = Bd["official"]; order = np.argsort(-off)
    top = S[order[:30]]; C = np.corrcoef(top.T); rho = (C.sum() - len(C)) / (len(C) * (len(C) - 1))
    sig = S.std(0, ddof=1); inc = S[order[0]]
    for name in set(G[G.board == b].target):
        t = Bd["models"].index(name); s = S[t]
        d = np.maximum(inc - s, 0) / sig                      # deficits to the leader, sigma units
        tot = d.sum() + 1e-12
        feat[(b, name)] = dict(hhi=float(((d / tot) ** 2).sum()), frac_behind=float((inc > s).mean()), cv=float(d.std() / (d.mean() + 1e-12)), rho=float(rho))
F = pd.DataFrame([dict(board=b, target=t, **v) for (b, t), v in feat.items()])
G = G.merge(F, on=["board", "target"])
G["y"] = np.log(G.depth_sigma); G["lgap"] = np.log(G.gap_rel)
def design(d, cols): return np.column_stack([np.ones(len(d))] + [d[c].values for c in cols])
def r2(y, p): return 1 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2)
SETS = {"gap": ["lgap"], "gap+shape": ["lgap", "hhi", "frac_behind", "cv"]}
rows = []
for r in sorted(G.rule.unique()):
    for tr in G.board.unique():
        a = G[(G.rule == r) & (G.board == tr)]
        if len(a) < 12: continue
        if a.lgap.std() < 1e-9: continue                      # constant gap: nothing to fit (see r3)
        for te in G.board.unique():
            c = G[(G.rule == r) & (G.board == te)]
            if len(c) < 12: continue
            for nm, cols in SETS.items():
                X = design(a, cols); beta = np.linalg.lstsq(X, a.y.values, rcond=None)[0]
                if tr == te:      # leave-one-family-out inside the board
                    pr = np.empty(len(a))
                    for fam in a.family.unique():
                        msk = (a.family == fam).values
                        if (~msk).sum() < len(cols) + 2: pr[msk] = a.y.values[~msk].mean(); continue
                        bb = np.linalg.lstsq(X[~msk], a.y.values[~msk], rcond=None)[0]; pr[msk] = X[msk] @ bb
                    rows.append(dict(rule=r, fit=tr, eval=te, features=nm, n=len(a), r2=r2(a.y.values, pr), kind="lofo"))
                else:
                    rows.append(dict(rule=r, fit=tr, eval=te, features=nm, n=len(c), r2=r2(c.y.values, design(c, cols) @ beta), kind="cross-board"))
pd.DataFrame(rows).to_csv(f"{outdir}/e4_predictors.csv", index=False)
print(pd.DataFrame(rows).pivot_table(index=["rule", "fit", "eval", "kind"], columns="features", values="r2").round(3).to_string())
