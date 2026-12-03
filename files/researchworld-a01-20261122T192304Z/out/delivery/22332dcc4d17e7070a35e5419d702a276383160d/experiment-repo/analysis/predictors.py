"""E4 / R3: predictors of log price within a rule, fitted on one board and evaluated on another (held out).
usage: predictors.py TABLES_DIR   reads price.csv; writes predictors.csv (contract) in TABLES_DIR.
y = log depth_star at a fixed per-task cap B (points; own-leader incumbent; targets with a positive gap and positive price).
models: 'rank' (log initial official rank), 'gap' (log rule-specific gap), 'gap+disp+corr' (+ target score dispersion across tasks, leader dispersion, corr of the target's and leader's task profiles).
Two schemes (column `scheme`): 'cross_board' (pre-specified: fit on one board, evaluated on another) and 'lofo' (within board, leave-one-target-family-out: every target is predicted by a model fitted on the
other families of the same board; fit_board = test_board).
r2_heldout: R^2 of the fitted model's predictions on the other board with its intercept as fitted; r2_recentred: with the intercept re-estimated on the test board (slope transfer only).
Scale-free variants (added after the first verdicts; post hoc, they do not replace the pre-specified r2_heldout): r2_recentred has its own cluster-bootstrap CI (re-centred inside every resample); spearman is the rank correlation of prediction and
outcome (invariant to the intercept and to any monotone rescaling); r2_pernorm refits and tests on log(depth / m), the price per task (m differs by board; for the mean family depth = m x gap, so the per-task price is the gap itself).
CI: cluster bootstrap over the target families of the test board (fitted model fixed)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from stats import r2_heldout
from scipy.stats import spearmanr
from lbprice.boards import load_helm, load_ollb
T = sys.argv[1]; NB = int(os.environ.get("NBOOT", 2000))
p = pd.read_csv(f"{T}/price.csv"); p = p[p.incumbent == "own"]
BM = {"helm_mmlu": load_helm, "ollb_bench": lambda: load_ollb("m6"), "ollb_sub": lambda: load_ollb("m39")}
MODELS = {"rank": ["lrank"], "gap": ["lgap"], "gap+disp+corr": ["lgap", "tdisp", "ldisp", "corr"]}


def features(board, d):
    b = BM[board](); S = b["S"]; ix = {n: i for i, n in enumerate(b["names"])}
    t = np.array([int(x) for x in d.target]); l = np.array([ix[x] for x in d.incumbent_id])
    z = (S - S.mean(0)) / S.std(0)
    out = d.copy()
    out["tdisp"] = S[t].std(1); out["ldisp"] = S[l].std(1)
    out["corr"] = [np.corrcoef(z[a], z[c])[0, 1] for a, c in zip(t, l)]
    out["lm"] = np.log(S.shape[1])
    out["lgap"] = np.log(out.gap.clip(lower=1e-9)); out["lrank"] = np.log(out.init_rank)
    return out


def design(d, cols): return np.column_stack([np.ones(len(d))] + [d[c].values for c in cols])


rows = []
for B in (10.0, 20.0, 100.0):
    q = p[(p.B == B) & (p.rule.isin(["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]))]
    q = q[(q.gap > 0) & (q.depth_star > 0) & np.isfinite(q.depth_star)].copy()
    q = pd.concat([features(b, g) for b, g in q.groupby("board")]); q["y"] = np.log(q.depth_star)
    for rule, qr in q.groupby("rule"):
        for fb in qr.board.unique():
            for tb in qr.board.unique():
                if fb == tb: continue
                tr, te = qr[qr.board == fb], qr[qr.board == tb]
                if len(tr) < 12 or len(te) < 8: continue
                for name, cols in MODELS.items():
                    beta = np.linalg.lstsq(design(tr, cols), tr.y.values, rcond=None)[0]
                    pred = design(te, cols) @ beta
                    r2 = r2_heldout(te.y, pred); r2c = r2_heldout(te.y, pred - (pred - te.y.values).mean())
                    sp = spearmanr(pred, te.y.values).statistic
                    ytr, yte = (tr.y - tr.lm).values, (te.y - te.lm).values                       # per-task price log(depth / m)
                    bn = np.linalg.lstsq(design(tr, cols), ytr, rcond=None)[0]; pn = design(te, cols) @ bn; r2n = r2_heldout(yte, pn)
                    fam = pd.factorize(te.family)[0]; k = fam.max() + 1; rng = np.random.default_rng(11); grp = [np.flatnonzero(fam == c) for c in range(k)]
                    bs, bc, bsp, bn_ = [], [], [], []
                    yv = te.y.values
                    for _ in range(NB):
                        ix = np.concatenate([grp[c] for c in rng.integers(0, k, k)]); bs.append(r2_heldout(yv[ix], pred[ix]))
                        bc.append(r2_heldout(yv[ix], pred[ix] - (pred[ix] - yv[ix]).mean())); bsp.append(spearmanr(pred[ix], yv[ix]).statistic); bn_.append(r2_heldout(yte[ix], pn[ix]))
                    q25 = lambda b: (np.nanpercentile(b, 2.5), np.nanpercentile(b, 97.5))
                    rows.append(dict(scheme="cross_board", fit_board=fb, test_board=tb, rule=rule, model=name, B=B, r2_heldout=r2, ci_lo=q25(bs)[0], ci_hi=q25(bs)[1],
                                     r2_recentred=r2c, rc_lo=q25(bc)[0], rc_hi=q25(bc)[1], spearman=sp, sp_lo=q25(bsp)[0], sp_hi=q25(bsp)[1], r2_pernorm=r2n, pn_lo=q25(bn_)[0], pn_hi=q25(bn_)[1],
                                     n_fit=len(tr), n_test=len(te), n_clusters=k))
        for fb in qr.board.unique():                                 # within-board leave-one-family-out
            d = qr[qr.board == fb]; fam = pd.factorize(d.family)[0]; k = fam.max() + 1
            if len(d) < 12 or k < 4: continue
            for name, cols in MODELS.items():
                X = design(d, cols); y = d.y.values; pred = np.full(len(d), np.nan)
                for c in range(k):
                    te_ = fam == c
                    if (~te_).sum() <= X.shape[1]: continue
                    pred[te_] = X[te_] @ np.linalg.lstsq(X[~te_], y[~te_], rcond=None)[0]
                ok = np.isfinite(pred); grp = [np.flatnonzero((fam == c) & ok) for c in range(k)]; rng = np.random.default_rng(12); bs = []
                for _ in range(NB):
                    ix = np.concatenate([grp[c] for c in rng.integers(0, k, k)]); bs.append(r2_heldout(y[ix], pred[ix]))
                r2v = r2_heldout(y[ok], pred[ok])
                rows.append(dict(scheme="lofo", fit_board=fb, test_board=fb, rule=rule, model=name, B=B, r2_heldout=r2v, ci_lo=np.nanpercentile(bs, 2.5), ci_hi=np.nanpercentile(bs, 97.5),
                                 r2_recentred=np.nan, n_fit=int(ok.sum()), n_test=int(ok.sum()), n_clusters=k))
r = pd.DataFrame(rows); r.to_csv(f"{T}/predictors.csv", index=False); print(len(r))
print(r[r.B == 100.0].pivot_table(index=["scheme", "fit_board", "test_board", "rule"], columns="model", values="r2_heldout").round(2).to_string())
