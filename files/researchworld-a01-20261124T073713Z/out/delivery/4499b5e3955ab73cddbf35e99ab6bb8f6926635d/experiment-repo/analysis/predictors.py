"""E4 / R3: predictors of log price within a rule, fitted on one board and evaluated on another (held out).
usage: predictors.py TABLES_DIR   reads price.csv; writes predictors.csv (contract) in TABLES_DIR.
y = log depth_star at a fixed per-task cap B (points; own-leader incumbent; targets with a positive gap and positive price).
models: 'rank' (log initial official rank), 'gap' (log rule-specific gap), 'gap+disp+corr' (+ target score dispersion across tasks, leader dispersion, corr of the target's and leader's task profiles).
r2_heldout: R^2 of the fitted model's predictions on the other board with its intercept as fitted; r2_recentred: with the intercept re-estimated on the test board (slope transfer only).
CI: cluster bootstrap over the target families of the test board (fitted model fixed).
Also writes predictors_within.csv: leave-one-family-out CV R^2 within each board (same models), a transfer-free version of the R3 question."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from stats import r2_heldout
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
                    fam = pd.factorize(te.family)[0]; k = fam.max() + 1; rng = np.random.default_rng(11); grp = [np.flatnonzero(fam == c) for c in range(k)]
                    bs = []
                    for _ in range(NB):
                        ix = np.concatenate([grp[c] for c in rng.integers(0, k, k)]); bs.append(r2_heldout(te.y.values[ix], pred[ix]))
                    rows.append(dict(fit_board=fb, test_board=tb, rule=rule, model=name, B=B, r2_heldout=r2, ci_lo=np.nanpercentile(bs, 2.5), ci_hi=np.nanpercentile(bs, 97.5),
                                     r2_recentred=r2c, n_fit=len(tr), n_test=len(te), n_clusters=k))
r = pd.DataFrame(rows); r.to_csv(f"{T}/predictors.csv", index=False); print(len(r))
print(r[r.B == 100.0].pivot_table(index=["fit_board", "test_board", "rule"], columns="model", values="r2_heldout").round(2).to_string())

# ---- within-board test of the same question: leave-one-family-out cross-validated R^2 of each model (no transfer across boards, so no scale shift between boards)
rows = []
for B in (10.0, 20.0, 100.0):
    q = p[(p.B == B) & (p.rule.isin(["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]))]
    q = q[(q.gap > 0) & (q.depth_star > 0) & np.isfinite(q.depth_star)].copy()
    q = pd.concat([features(b, g) for b, g in q.groupby("board")]); q["y"] = np.log(q.depth_star)
    for (board, rule), qr in q.groupby(["board", "rule"]):
        if len(qr) < 15: continue
        fam = pd.factorize(qr.family)[0]; k = fam.max() + 1
        if k < 5: continue
        for name, cols in MODELS.items():
            X = design(qr, cols); y = qr.y.values; pred = np.empty(len(y))
            for c in range(k):
                te = fam == c; beta = np.linalg.lstsq(X[~te], y[~te], rcond=None)[0]; pred[te] = X[te] @ beta
            grp = [np.flatnonzero(fam == c) for c in range(k)]; rng = np.random.default_rng(13); bs = []
            for _ in range(NB):
                ix = np.concatenate([grp[c] for c in rng.integers(0, k, k)]); bs.append(r2_heldout(y[ix], pred[ix]))
            rows.append(dict(board=board, rule=rule, model=name, B=B, r2_cv=r2_heldout(y, pred), ci_lo=np.nanpercentile(bs, 2.5), ci_hi=np.nanpercentile(bs, 97.5), n=len(y), n_clusters=k))
w = pd.DataFrame(rows); w.to_csv(f"{T}/predictors_within.csv", index=False); print(len(w))
print(w[w.B == 100.0].pivot_table(index=["board", "rule"], columns="model", values="r2_cv").round(2).to_string())
