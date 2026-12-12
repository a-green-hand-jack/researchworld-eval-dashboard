"""H2: (a) closed form vs solver (see scripts/check_closed_forms.py), flip locations; (b) profile-statistic prediction of which of
mean/median is cheaper to game, with cross-leaderboard and held-out-task-half transfer. Score space, ceiling (a), r=1."""
import sys
import numpy as np, pandas as pd
from scipy.stats import skew
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from common import *
from src import solvers as V, theory as T

GRID = np.array([1.0, 1.05, 1.1, 1.2, 1.35, 1.5, 1.75, 2, 2.5, 3, 4, 6, 8, 12, 20, 40])


def features(ar, t, cols=None):
    cols = np.arange(ar.n) if cols is None else cols
    leader = ar.order[0] if ar.order[0] != t else ar.order[1]
    z = (ar.S[leader, cols] - ar.S[t, cols]) / ar.sigma[cols]
    return dict(skew=float(skew(z)), gap=float(ar.official[leader] - ar.official[t]),
                rank=int(ar.status_rank[t]), mean_z=float(z.mean()), sd_z=float(z.std()))


def sub_costs(ar, t, cols, gammas, ceil_u=1.0):
    """exact mean and median costs on the sub-leaderboard of columns `cols` (rivals fixed, unweighted rules)."""
    S = ar.S[:, cols]
    sig = ar.sigma[cols]
    n = len(cols)
    out = []
    for g in gammas:
        inst = V.Inst(S, t, sig, np.full(n, ceil_u), gamma=g, space="score", r=1)
        cm = V.solve(inst, ("pm", 1))["cost"]
        cq = V.solve(inst, ("q", (n + 1) // 2))["cost"]
        out.append((cm, cq))
    return np.array(out)


def flip_table(bn, tag="main"):
    ar = arena(bn)
    ts = [t for t in ar.order[:100] if True]
    rows = []
    for t in ts:
        t = int(t)
        c = sub_costs(ar, t, np.arange(ar.n), GRID)
        ok = np.isfinite(c).all(1) & (c > 0).all(1)
        mean_cheaper = c[:, 0] < c[:, 1]
        # root-scale log-ratio (comparable across gamma)
        sgn = np.where(c[:, 0] < c[:, 1], -1, np.where(c[:, 0] > c[:, 1], 1, 0))
        flips = int(np.sum(sgn[1:] * sgn[:-1] < 0))
        f = features(ar, t)
        f.update(board=bn, target=t, flips=flips, mean_cheaper_g1=bool(mean_cheaper[0]), mean_cheaper_g2=bool(mean_cheaper[GRID.tolist().index(2)]),
                 mean_cheaper_any=bool(mean_cheaper.any()), median_cheaper_any=bool((~mean_cheaper).any()),
                 n_mean_cheaper=int(mean_cheaper.sum()), cost_mean_g2=float(c[GRID.tolist().index(2), 0]),
                 cost_med_g2=float(c[GRID.tolist().index(2), 1]))
        f.update({f"mc_g{g:g}": bool(v) for g, v in zip(GRID, mean_cheaper)})
        rows.append(f)
    return pd.DataFrame(rows)


def auc_sign(y, x, sign=None):
    if len(np.unique(y)) < 2:
        return np.nan, 1
    a = roc_auc_score(y, x)
    if sign is None:
        sign = 1 if a >= 0.5 else -1
    return (a if sign == 1 else 1 - a), sign


def block_boot_auc(df_f, y, fn, B=1000, seed=SEED):
    """resample targets in blocks of 10 status-quo ranks."""
    rng = np.random.default_rng(seed)
    blk = rank_blocks(df_f["rank"].values)
    ub = np.unique(blk); groups = [np.where(blk == b)[0] for b in ub]
    st = []
    for _ in range(B):
        idx = np.concatenate([groups[i] for i in rng.integers(0, len(ub), len(ub))])
        if len(np.unique(y[idx])) < 2:
            continue
        st.append(fn(idx))
    return np.percentile(st, [2.5, 97.5]) if st else (np.nan, np.nan)


def h2b(ft, train_board=None, test_board=None, label="mean_cheaper_g2"):
    """AUC of skew (sign from training board) vs baselines on test board; label = mean cheaper than median at gamma=2."""
    tr = ft[ft.board == train_board] if train_board else ft
    te = ft[ft.board == test_board]
    ytr = tr[label].values.astype(int); yte = te[label].values.astype(int)
    if len(np.unique(ytr)) < 2 or len(np.unique(yte)) < 2:
        return dict(label=label, train=train_board, test=test_board, note="label constant", p_train=ytr.mean(), p_test=yte.mean())
    a_tr, sgn = auc_sign(ytr, tr["skew"].values)
    a_te = roc_auc_score(yte, sgn * te["skew"].values)
    b1 = roc_auc_score(yte, -te.gap.values) if roc_auc_score(ytr, -tr.gap.values) >= 0.5 else roc_auc_score(yte, te.gap.values)
    Xtr = tr[["rank", "gap"]].values; Xte = te[["rank", "gap"]].values
    lr = LogisticRegression(max_iter=1000).fit(np.c_[Xtr, np.full(len(Xtr), ARN[train_board])], ytr)
    b2 = roc_auc_score(yte, lr.predict_proba(np.c_[Xte, np.full(len(Xte), ARN[test_board])])[:, 1])
    best = max(b1, b2)
    sc = sgn * te["skew"].values
    def d(idx):
        yy = yte[idx]; return roc_auc_score(yy, sc[idx]) - max(roc_auc_score(yy, -te.gap.values[idx]) if roc_auc_score(ytr, -tr.gap.values) >= 0.5 else roc_auc_score(yy, te.gap.values[idx]), b2)
    lo, hi = block_boot_auc(te.reset_index(drop=True), yte, lambda idx: roc_auc_score(yte[idx], sc[idx]))
    dlo, dhi = block_boot_auc(te.reset_index(drop=True), yte, d)
    return dict(label=label, train=train_board, test=test_board, auc_skew=a_te, auc_ci=(lo, hi), auc_gap=b1, auc_logit=b2,
                dauc=a_te - best, dauc_ci=(dlo, dhi), p_train=ytr.mean(), p_test=yte.mean(), sign=sgn)


ARN = {"oll": 39, "helm": 57}

if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50)
    ft = pd.concat([flip_table(b) for b in ("oll", "helm")], ignore_index=True)
    ft.to_csv(f"{ROOT}/results/tables/h2_flip_targets.csv", index=False)
    print(ft.groupby("board")[["flips", "mean_cheaper_any", "median_cheaper_any", "mean_cheaper_g1", "mean_cheaper_g2"]].mean())
    print(ft.groupby("board").n_mean_cheaper.describe())
    res = [h2b(ft, a, b, lab) for lab in ("mean_cheaper_g2", "mc_g4", "mc_g8", "mc_g12", "mc_g20", "mc_g40")
           for a, b in (("oll", "helm"), ("helm", "oll"), ("oll", "oll"), ("helm", "helm"))]
    out = pd.DataFrame(res); out.to_csv(f"{ROOT}/results/tables/h2b.csv", index=False); print(out)
