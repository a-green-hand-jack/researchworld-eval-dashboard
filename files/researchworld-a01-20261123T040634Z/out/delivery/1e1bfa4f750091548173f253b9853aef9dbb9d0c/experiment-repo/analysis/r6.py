"""R6 (post hoc, Brief rev 5 sec. 6b): do scale-free profile features of (target, incumbent) predict (a) which rule is cheapest in depth and (b) log(depth_median / depth_mean), across boards?
usage: r6.py TABLES_DIR   reads price.csv (own incumbent, unit points, caps B = 10, 20, 100 points); writes r6_cheapest.csv, r6_ratio.csv, r6_features.csv.
Features (per target t; incumbent l of the rule's own leader; sigma-bar = mean over tasks of the board's task standard deviation; d_j = V - S_tj with V the level the incumbent's score requires:
V = mean_j S_lj for the mean rule, median_j S_lj for the median rule): net gap per task mean_j d_j / sigma-bar; positive-part gap mean_j max(d_j, 0) / sigma-bar; share of tasks already at the level mean_j [d_j <= 0];
dispersion of the shortfalls sd_j(d_j) / sigma-bar. They are computed for the mean-rule incumbent and the median-rule incumbent (8 features). Undefined for the other rules: borda, plurality and Copeland
require passing models on tasks (no per-task level), z-mean and min are not given a separate profile; their prices are predicted from the same 8 features.
(a) cheapest rule: multinomial logistic regression on standardised features (C = 1) and a random forest (100 trees, seed 0), against the majority-rule baseline, accuracy = the predicted rule is among the rules tied for the lowest depth.
(b) ratio: ridge regression (alpha = 1) and random forest; held-out R^2 = 1 - SSE / SST around the held-out board's mean (can be negative); Pearson and Spearman correlations also given.
Train on one board, test on each other board (and train on two, test on the third); and leave-one-family-out within each board. CIs: percentile, bootstrap of the test targets' families (predictions fixed)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from scipy.stats import spearmanr
from predictors_feats import BM
T = sys.argv[1]; NB = int(os.environ.get("NBOOT", 2000))
LABEL = "exploratory, not pre-registered at first look (post hoc formulation)"
FEAT = [f"{r}_{f}" for r in ("mean", "median") for f in ("net", "pos", "share_at", "disp")]
RULES = ["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]
p = pd.read_csv(f"{T}/price.csv"); p = p[(p.incumbent == "own") & (p.unit == "points")]


def profile(S, t, lead, V, sbar):
    d = V(S[lead]) - S[t]
    return dict(net=d.mean() / sbar, pos=np.maximum(d, 0).mean() / sbar, share_at=float((d <= 0).mean()), disp=d.std() / sbar)


def table(B):
    rows = []
    for board, q in p[p.B == B].groupby("board"):
        b = BM[board](); S = b["S"]; ix = {n: i for i, n in enumerate(b["names"])}; sbar = S.std(axis=0).mean()
        D = q.pivot_table(index="target", columns="rule", values="depth_star", aggfunc="first").replace(np.nan, np.inf)[RULES]
        inc = {r: q[q.rule == r].set_index("target").incumbent_id for r in ("mean", "median")}; fam = q.drop_duplicates("target").set_index("target").family
        for t in D.index:
            d = D.loc[t].values
            if not (d > 0).all(): continue          # already first under some rule: no price comparison
            row = dict(board=board, target=int(t), family=fam[t], B=B)
            for r, V in (("mean", np.mean), ("median", np.median)):
                row.update({f"{r}_{k}": v for k, v in profile(S, int(t), ix[inc[r][t]], V, sbar).items()})
            fin = np.isfinite(d); row.update({f"depth_{r}": x for r, x in zip(RULES, d)})
            row["cheapest_set"] = "|".join(np.array(RULES)[fin & (d <= d[fin].min() * (1 + 1e-9))]) if fin.any() else ""
            row["n_feasible_rules"] = int(fin.sum())
            row["log_ratio"] = np.log(d[2] / d[0]) if fin[0] and fin[2] else np.nan
            rows.append(row)
    return pd.DataFrame(rows)


def boot_ci(stat, fam, nb, seed):
    lab = pd.factorize(fam)[0]; k = lab.max() + 1; grp = [np.flatnonzero(lab == c) for c in range(k)]; rng = np.random.default_rng(seed)
    v = [stat(np.concatenate([grp[c] for c in rng.integers(0, k, k)])) for _ in range(nb)]
    return np.nanpercentile(v, [2.5, 97.5]), k


def fit_cls(kind, Xtr, ytr):
    if kind == "logit": return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)).fit(Xtr, ytr)
    return RandomForestClassifier(100, random_state=0, min_samples_leaf=2).fit(Xtr, ytr)


def fit_reg(kind, Xtr, ytr):
    if kind == "ridge": return make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(Xtr, ytr)
    return RandomForestRegressor(100, random_state=0, min_samples_leaf=2).fit(Xtr, ytr)


def cheapest_task(d):
    d = d[d.n_feasible_rules >= 1].copy(); sets = d.cheapest_set.str.split("|")
    return d, sets


def splits(d):
    """(name, train index, test index, test board label): one board -> another, the other two -> the third, leave-one-family-out within each board."""
    boards = sorted(d.board.unique()); out = []
    for a in boards:
        for c in boards:
            if a != c: out.append((f"{a} -> {c}", d.index[d.board == a], d.index[d.board == c]))
    for c in boards: out.append((f"others -> {c}", d.index[d.board != c], d.index[d.board == c]))
    return out


FEATS = []; CH = []; RA = []
for B in (100.0, 20.0, 10.0):
    d = table(B); FEATS.append(d)
    dc, sets = cheapest_task(d[d.n_feasible_rules >= 2]); dc = dc.assign(_sets=sets)
    dr = d[np.isfinite(d.log_ratio)]
    # ---- (a) cheapest rule
    for name, tr, te in splits(dc):
        trd, ted = dc.loc[tr], dc.loc[te]
        if len(trd) < 10 or len(ted) < 5: continue
        cover = pd.Series([r for s in trd._sets for r in s]).value_counts()                       # how often each rule is among the cheapest in training
        base = cover.index[0]; ybase = np.array([base in s for s in ted._sets], float)
        ytr = [max(s, key=lambda r: cover.get(r, 0)) for s in trd._sets]
        for kind in ("logit", "forest"):
            if len(set(ytr)) < 2: continue
            mdl = fit_cls(kind, trd[FEAT].values, ytr); pred = mdl.predict(ted[FEAT].values); ok = np.array([pr in s for pr, s in zip(pred, ted._sets)], float)
            (lo, hi), k = boot_ci(lambda ix: ok[ix].mean() - ybase[ix].mean(), ted.family.values, NB, 6)
            CH.append(dict(B=B, split=name, model=kind, n_train=len(trd), n_test=len(ted), accuracy=ok.mean(), baseline_rule=base, baseline_accuracy=ybase.mean(), gain=ok.mean() - ybase.mean(), gain_ci_lo=lo, gain_ci_hi=hi, n_clusters=k, label=LABEL))
    for c in sorted(dc.board.unique()):                                                          # leave-one-family-out within board
        dd = dc[dc.board == c]; fam = pd.factorize(dd.family)[0]; K = fam.max() + 1
        if K < 4: continue
        for kind in ("logit", "forest"):
            ok = np.zeros(len(dd)); yb = np.zeros(len(dd))
            for f in range(K):
                te = fam == f; trd = dd[~te]
                cover = pd.Series([r for s in trd._sets for r in s]).value_counts(); base = cover.index[0]
                ytr = [max(s, key=lambda r: cover.get(r, 0)) for s in trd._sets]
                if len(set(ytr)) < 2: ok[te] = np.nan; continue
                pred = fit_cls(kind, trd[FEAT].values, ytr).predict(dd[te][FEAT].values)
                ok[te] = [pr in s for pr, s in zip(pred, dd[te]._sets)]; yb[te] = [base in s for s in dd[te]._sets]
            (lo, hi), k = boot_ci(lambda ix: np.nanmean(ok[ix]) - np.nanmean(yb[ix]), dd.family.values, NB, 7)
            CH.append(dict(B=B, split=f"within {c} (leave one family out)", model=kind, n_train=len(dd), n_test=len(dd), accuracy=np.nanmean(ok), baseline_rule="majority of the training families", baseline_accuracy=np.nanmean(yb),
                           gain=np.nanmean(ok) - np.nanmean(yb), gain_ci_lo=lo, gain_ci_hi=hi, n_clusters=k, label=LABEL))
    # ---- (b) log(depth_median / depth_mean)
    for name, tr, te in splits(dr):
        trd, ted = dr.loc[tr], dr.loc[te]
        if len(trd) < 10 or len(ted) < 5: continue
        for kind in ("ridge", "forest"):
            pred = fit_reg(kind, trd[FEAT].values, trd.log_ratio.values).predict(ted[FEAT].values); y = ted.log_ratio.values
            r2 = lambda ix: 1 - ((y[ix] - pred[ix]) ** 2).sum() / ((y[ix] - y[ix].mean()) ** 2).sum()
            (lo, hi), k = boot_ci(r2, ted.family.values, NB, 8)
            RA.append(dict(B=B, split=name, model=kind, n_train=len(trd), n_test=len(ted), r2_heldout=r2(np.arange(len(y))), ci_lo=lo, ci_hi=hi, pearson=float(np.corrcoef(y, pred)[0, 1]) if pred.std() > 0 else np.nan,
                           spearman=float(spearmanr(y, pred).statistic), n_clusters=k, threshold=0.5, label=LABEL))
    for c in sorted(dr.board.unique()):
        dd = dr[dr.board == c]; fam = pd.factorize(dd.family)[0]; K = fam.max() + 1
        if K < 4: continue
        for kind in ("ridge", "forest"):
            pred = np.full(len(dd), np.nan); y = dd.log_ratio.values
            for f in range(K):
                te = fam == f; pred[te] = fit_reg(kind, dd[~te][FEAT].values, y[~te]).predict(dd[te][FEAT].values)
            r2 = lambda ix: 1 - ((y[ix] - pred[ix]) ** 2).sum() / ((y[ix] - y[ix].mean()) ** 2).sum()
            (lo, hi), k = boot_ci(r2, dd.family.values, NB, 9)
            RA.append(dict(B=B, split=f"within {c} (leave one family out)", model=kind, n_train=len(dd), n_test=len(dd), r2_heldout=r2(np.arange(len(y))), ci_lo=lo, ci_hi=hi, pearson=float(np.corrcoef(y, pred)[0, 1]),
                           spearman=float(spearmanr(y, pred).statistic), n_clusters=k, threshold=0.5, label=LABEL))
pd.concat(FEATS).assign(label=LABEL).to_csv(f"{T}/r6_features.csv", index=False)
CH = pd.DataFrame(CH); RA = pd.DataFrame(RA); CH.to_csv(f"{T}/r6_cheapest.csv", index=False); RA.to_csv(f"{T}/r6_ratio.csv", index=False)
print(CH[CH.B == 100].round(3).drop(columns=["label"]).to_string()); print(RA[RA.B == 100].round(3).drop(columns=["label"]).to_string())
