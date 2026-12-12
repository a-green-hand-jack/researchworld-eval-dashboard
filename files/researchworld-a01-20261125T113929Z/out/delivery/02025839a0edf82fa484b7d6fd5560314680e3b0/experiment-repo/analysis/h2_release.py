"""H2(b) release tables: flip_curves.csv, flip_pred.csv, flip_auc.csv (+ results/tables/h2_halves.csv).
Splits: oll->helm, helm->oll (cross-leaderboard); task-half: train on tasks of half A, test on half B, and back (OLL: BBH (24 tasks) vs the other 5
families (15 tasks); HELM: alphabetical halves of the 57 subjects: no family labels are available there, so this split is blocked only alphabetically).
Label = [exact mean price < exact median price] at gamma_label (registered: 2; EXPLORATORY: 4, 6, 8, 12). Score space, ceiling (a), r=1, unweighted rules.
CIs: blocked bootstrap over targets (blocks of 10 status ranks)."""
import os, sys
import numpy as np, pandas as pd
from scipy.stats import skew
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import h2
from src import solvers as V

LABG = [2.0, 4.0, 6.0, 8.0, 12.0]
CURVE_G = np.round(np.concatenate([np.arange(1, 4.01, 0.25), np.arange(4.5, 8.01, 0.5)]), 3)
LB = {"oll": "oll_results", "helm": "helm_mmlu"}


def halves(bn):
    ar = arena(bn); names = ar.b.tasks
    if bn == "oll":
        A = np.array([i for i, t in enumerate(names) if t.startswith("bbh")])
    else:
        A = np.arange(len(names) // 2 + 1)
    B = np.setdiff1d(np.arange(ar.n), A)
    return {"A": A, "B": B}


def feats(ar, t, cols):
    leader = ar.order[0] if ar.order[0] != t else ar.order[1]
    S = ar.S[:, cols]; sg = ar.sigma[cols]
    z = (S[leader] - S[t]) / sg
    gap = float(np.mean(S[leader] - S[t]))                       # mean point gap on these tasks
    return dict(score_profile=float(skew(z)), score_gap=gap, rank=int(ar.status_rank[t]))


def table(bn, cols, label_g, split, tag):
    ar = arena(bn)
    rows = []
    for t in [int(x) for x in ar.order[:100]]:
        c = h2.sub_costs(ar, t, cols, np.array(label_g))
        f = feats(ar, t, cols)
        for g, (cm, cq) in zip(label_g, c):
            if not (np.isfinite(cm) and np.isfinite(cq)):
                continue
            rows.append(dict(f, leaderboard=LB[bn], target_id=t, split=tag, gamma_label=g, exploratory=bool(g != 2.0),
                             label_mean_cheaper=int(cm < cq), I_mean=cm, I_median=cq))
    return pd.DataFrame(rows)


def evaluate(tr, te, split, g):
    """predictors: profile (skew, sign fixed on train), gap alone, logistic(rank, gap, n) -- baselines; returns one row dict."""
    ytr, yte = tr.label_mean_cheaper.values, te.label_mean_cheaper.values
    base = dict(n_pos_train=int(ytr.sum()), n_pos_test=int(yte.sum()), split=split, gamma_label=g, exploratory=bool(g != 2.0), n_train=len(tr), n_test=len(te),
                p_train=float(ytr.mean()), p_test=float(yte.mean()))
    if len(np.unique(ytr)) < 2 or len(np.unique(yte)) < 2:
        return dict(base, predictor="profile", note="label constant: no ROC")
    sgn = 1 if roc_auc_score(ytr, tr.score_profile) >= 0.5 else -1
    sg_gap = 1 if roc_auc_score(ytr, tr.score_gap) >= 0.5 else -1
    nt, ne = (tr.n.iloc[0], te.n.iloc[0])
    lr = LogisticRegression(max_iter=1000).fit(np.c_[tr[["rank", "score_gap"]].values, np.full(len(tr), nt)], ytr)
    p_lr = lr.predict_proba(np.c_[te[["rank", "score_gap"]].values, np.full(len(te), ne)])[:, 1]
    sc = sgn * te.score_profile.values; gp = sg_gap * te.score_gap.values
    blk = rank_blocks(te["rank"].values); ub = np.unique(blk); groups = [np.where(blk == b)[0] for b in ub]
    rng = np.random.default_rng(SEED); a_b, d_b = [], []
    for _ in range(1000):
        idx = np.concatenate([groups[i] for i in rng.integers(0, len(ub), len(ub))])
        if len(np.unique(yte[idx])) < 2:
            continue
        a = roc_auc_score(yte[idx], sc[idx]); a_b.append(a)
        d_b.append(a - max(roc_auc_score(yte[idx], gp[idx]), roc_auc_score(yte[idx], p_lr[idx])))
    auc = roc_auc_score(yte, sc)
    best = max(roc_auc_score(yte, gp), roc_auc_score(yte, p_lr))
    return dict(base, auc_apriori_sign=roc_auc_score(yte, te.score_profile.values),
                predictor="profile", auc=auc, ci_lo=np.percentile(a_b, 2.5), ci_hi=np.percentile(a_b, 97.5), ci_label="blocked-by-target (10 status ranks)",
                auc_gap_baseline=roc_auc_score(yte, gp), auc_logit_baseline=roc_auc_score(yte, p_lr),
                delta_auc_vs_best_baseline=auc - best, delta_ci_lo=np.percentile(d_b, 2.5), delta_ci_hi=np.percentile(d_b, 97.5), note="")


if __name__ == "__main__":
    full = {bn: table(bn, np.arange(arena(bn).n), LABG, "full", "full").assign(n=arena(bn).n) for bn in ("oll", "helm")}
    half = {}
    for bn in ("oll", "helm"):
        h_ = halves(bn)
        for a, b in (("A", "B"), ("B", "A")):
            for k, cols in ((a, h_[a]), (b, h_[b])):
                pass
        half[bn] = {k: table(bn, cols, LABG, f"half{k}", f"half{k}").assign(n=len(cols)) for k, cols in h_.items()}
    auc_rows, pred = [], []
    for g in LABG:
        sel = lambda d: d[d.gamma_label == g]
        for a, b in (("oll", "helm"), ("helm", "oll")):
            auc_rows.append(evaluate(sel(full[a]), sel(full[b]), f"{a}->{b}", g))
            te = sel(full[b]).copy(); te["split"] = f"{a}->{b}"; pred.append(te)
        for bn in ("oll", "helm"):
            for a, b in (("A", "B"), ("B", "A")):
                tr, te = sel(half[bn][a]), sel(half[bn][b])
                r = evaluate(tr, te, f"task-half {bn} {a}->{b}", g); r["leaderboard"] = LB[bn]; auc_rows.append(r)
                te = te.copy(); te["split"] = f"task-half {bn} {a}->{b}"; pred.append(te)
    P = pd.concat(pred, ignore_index=True)
    lr_ = []
    P["score_logit_baseline"] = np.nan
    P = P.drop(columns=[c for c in ("n", "I_mean", "I_median") if c in P])
    P.to_csv(f"{ROOT}/results/release/flip_pred.csv", index=False)
    A = pd.DataFrame(auc_rows); A.to_csv(f"{ROOT}/results/release/flip_auc.csv", index=False)
    pd.concat([d for h in half.values() for d in h.values()]).to_csv(f"{ROOT}/results/tables/h2_halves.csv", index=False)
    pd.set_option("display.width", 250)
    print(A[["split", "gamma_label", "n_test", "p_train", "p_test", "auc", "ci_lo", "ci_hi", "delta_auc_vs_best_baseline", "delta_ci_lo", "delta_ci_hi", "note"]].round(3).to_string())
    # flip curves for a few example targets (closed form vs solver), gamma 1..8
    rows = []
    for bn in ("oll", "helm"):
        ar = arena(bn); w = np.full(ar.n, 1.0 / ar.n); k = (ar.n + 1) // 2
        for t in [int(x) for x in ar.order[:100]][::5]:
            leader = ar.order[0] if ar.order[0] != t else ar.order[1]
            s = ar.S[t]; m_mean = float(w @ ar.S[leader]); m_q = float(np.sort(ar.S[leader])[::-1][k - 1])
            # threshold of the strongest rival under each rule (r=1)
            m_mean = float(np.max(np.delete(ar.S @ w, t))); m_q = float(np.max(np.delete(np.sort(ar.S, 1)[:, ::-1][:, k - 1], t)))
            cs = h2.sub_costs(ar, t, np.arange(ar.n), CURVE_G)
            from src import theory as T
            for g, (cm, cq) in zip(CURVE_G, cs):
                im = T.closed_mean_root(s, ar.sigma, w, m_mean, g) ** g
                iq = T.closed_quantile_root(s, ar.sigma, m_q, k, g) ** g
                rows.append(dict(leaderboard=LB[bn], target_id=t, gamma=g, I_mean_closed=im, I_median_closed=iq, I_mean_solver=cm, I_median_solver=cq))
    C = pd.DataFrame(rows)
    flips = {}
    for (lb, t), d in C.groupby(["leaderboard", "target_id"]):
        d = d.sort_values("gamma"); sgn = np.sign(np.log(np.maximum(d.I_mean_closed.values, 1e-300)) - np.log(np.maximum(d.I_median_closed.values, 1e-300)))
        fl = [float(np.interp(0, [x1, x0], [g1, g0])) if False else float(d.gamma.values[i + 1]) for i, (x0, x1, g0, g1) in enumerate(zip(sgn[:-1], sgn[1:], d.gamma.values[:-1], d.gamma.values[1:])) if x0 * x1 < 0]
        flips[(lb, t)] = fl[0] if fl else np.nan
    C["ceiling_binds"] = (np.abs(C.I_mean_closed / C.I_mean_solver.replace(0, np.nan) - 1) > 1e-6) | (np.abs(C.I_median_closed - C.I_median_solver) > 1e-6 * (1 + C.I_median_solver))
    C["flip_gamma"] = [flips[(a, b)] for a, b in zip(C.leaderboard, C.target_id)]
    fs = {}
    for (lb, t), d in C.groupby(["leaderboard", "target_id"]):
        d = d.sort_values("gamma"); sg = np.sign(d.I_mean_solver.values - d.I_median_solver.values)
        fl = [float(d.gamma.values[i + 1]) for i in range(len(sg) - 1) if sg[i] * sg[i + 1] < 0]
        fs[(lb, t)] = fl[0] if fl else np.nan
    C["flip_gamma_solver"] = [fs[(a, b)] for a, b in zip(C.leaderboard, C.target_id)]   # first grid gamma after the sign change, with ceilings (a)
    C.to_csv(f"{ROOT}/results/release/flip_curves.csv", index=False)
    ok = C[~C.ceiling_binds]
    print("flip curves:", C.groupby("leaderboard").target_id.nunique().to_dict(), "share of points with a binding ceiling:", C.ceiling_binds.mean().round(3),
          "max rel closed-vs-solver where no ceiling binds:", float(np.nanmax(np.abs(ok.I_mean_closed / ok.I_mean_solver.replace(0, np.nan) - 1))))
