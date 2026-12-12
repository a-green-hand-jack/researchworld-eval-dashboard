"""Run the held-out-model benchmark-selection experiment on one score matrix.

usage: run_experiment.py SUITE [--protocol family|random|temporal] [--seed 0] [--folds 10] [--reps 20]
                         [--train-m M] [--miss-q Q] [--selectors ...] [--predictors ...] [--out DIR] [--tag TAG]
Writes OUT/<SUITE>__<tag>.csv.gz (one row per test model x selector x predictor x k x random-rep) and
OUT/<SUITE>__<tag>_rank.csv (per-target rank agreement pooled over the held-out models).
"""
import argparse, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from lib import fa as FA, selectors as SEL, predictors as PR, protocol as PT
from scipy.stats import rankdata

ap = argparse.ArgumentParser()
ap.add_argument("suite"); ap.add_argument("--data", default=os.path.join(os.path.dirname(__file__), "..", "data", "suites"))
ap.add_argument("--protocol", default="family"); ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--folds", type=int, default=10); ap.add_argument("--reps", type=int, default=20)
ap.add_argument("--train-m", type=int, default=0); ap.add_argument("--miss-q", type=float, default=0.0)
ap.add_argument("--selectors", default="random,cover,hub,medoid,strat,qr,fa_opt,emp,oracle")
ap.add_argument("--predictors", default="fa,mean,avg,ridge,knn,rf,ens")
ap.add_argument("--pred-selectors", default="random,fa_opt,emp,medoid", help="selectors the non-FA predictors are run under")
ap.add_argument("--kmax", type=int, default=32); ap.add_argument("--out", default="results/raw"); ap.add_argument("--tag", default="main")
ap.add_argument("--target-frac", type=float, default=0.0,
                help="fixed-target protocol: a random fraction of the benchmarks (per fold) are the targets and cannot be selected; "
                     "errors are measured on them only. 0 = the default protocol (targets = all benchmarks not selected)")
ap.add_argument("--rank", type=int, default=0, help="ablation: fix the factor-model rank (0 = chosen by inner cross-validation for every k)")
ap.add_argument("--max-models", type=int, default=0, help="debug: cap number of models")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
t0 = time.time()
X = pd.read_csv(os.path.join(a.data, f"{a.suite}.csv"), index_col=0)
meta = pd.read_csv(os.path.join(a.data, f"{a.suite}_meta.csv"), index_col=0)
cats = meta.loc[X.columns, "category"].values
models = list(X.index); V = X.values.astype(float); N = V.shape[1]
rng = np.random.default_rng(a.seed)
if a.suite.startswith("helm"):
    groups = [m.split(" ")[0].split("-")[0] for m in models]
else:
    groups = [m.split("/")[0] for m in models]
if a.protocol == "random":
    groups = list(models)
complete = ~np.isnan(V).any(1)
if a.max_models and len(models) > a.max_models:
    keep = np.sort(rng.choice(len(models), a.max_models, replace=False)); V = V[keep]
    models = [models[i] for i in keep]; groups = [groups[i] for i in keep]; complete = complete[keep]
if a.protocol == "temporal":
    dates = pd.read_csv(os.path.join(a.data, f"{a.suite}_dates.csv"), index_col=0).loc[models, "Submission Date"].values
    order = np.argsort(dates, kind="stable"); cut = int(0.7 * len(order))
    folds = [(order[:cut], order[cut:][complete[order[cut:]]])]
else:
    folds = PT.make_folds(models, groups, complete, a.folds, rng)
ks = [k for k in PT.KS if k <= min(a.kmax, N - 2)]
sels = a.selectors.split(","); preds = a.predictors.split(","); psels = a.pred_selectors.split(",")
rows = []; pooled = {}
nm = len(models)

def record(fold, te_idx, sel, pred, k, rep, S, P, Zte, sd):
    rz, rr, ag = PT.metrics(P, Zte, S, sd, TM)
    for j, i in enumerate(te_idx):
        rows.append((models[i], fold, sel, pred, k, rep, rz[j], rr[j], ag[j]))
    if pred == "fa" or (pred in ("ridge",) and sel in ("random", "fa_opt")):
        T = np.setdiff1d(np.flatnonzero(TM), S)
        arr = pooled.setdefault((sel, pred, k, rep), np.full((nm, N), np.nan))
        arr[np.ix_(te_idx, T)] = P[:, T]

truth = np.full((nm, N), np.nan)
for fi, (tr, te) in enumerate(folds):
    Xtr = V[tr].copy()
    if a.train_m and len(tr) > a.train_m:
        Xtr = Xtr[rng.choice(len(tr), a.train_m, replace=False)]
    if a.miss_q > 0:
        drop = rng.random(Xtr.shape) < a.miss_q
        drop &= (~drop).sum(0)[None] > 5  # keep >5 observed per column
        Xtr[drop] = np.nan
    ctx = PT.Ctx(Xtr, cats, ks, rng, ranks=[a.rank] if a.rank else PT.RANKS)
    if a.target_frac > 0:
        nt = max(3, int(round(a.target_frac * N))); TM = np.zeros(N, bool); TM[rng.choice(N, nt, replace=False)] = True
    else:
        TM = np.ones(N, bool)
    CM = ~TM if a.target_frac > 0 else np.ones(N, bool)          # candidates for selection
    cidx = np.flatnonzero(CM)
    Zte = (V[te] - ctx.mu) / ctx.sd
    truth[te] = V[te]
    kk = max(ks) if a.target_frac == 0 else min(max(ks), len(cidx) - 1)
    orders = {}
    faS = ctx.fa_for()
    keep = lambda order: [j for j in order if CM[j]]            # restrict an order to the candidates
    orders["cover"] = keep(SEL.coverage_order(ctx.mask)); orders["hub"] = keep(SEL.hub_order(ctx.C))
    orders["qr"] = [int(cidx[j]) for j in SEL.qr_order(ctx.Zhat[:, cidx])]
    # model-based selectors are rank-matched: the design for budget k uses the FA of the rank the predictor uses at k
    for rk in sorted(set(ctx.rank_k.values())):
        fr = ctx.fa_for(rk)
        orders[("fa_opt", rk)] = SEL.greedy_fa_opt(fr, kk, cand=CM, tmask=TM)
        if "emp" in sels: orders[("emp", rk)] = SEL.greedy_emp(fr, ctx.Zhat, ctx.mask, kk, cand=CM, tmask=TM)
        if "oracle" in sels: orders[("oracle", rk)] = SEL.greedy_emp(fr, Zte, np.ones_like(Zte, bool), kk, cand=CM, tmask=TM)
    rand = [[int(j) for j in rng.permutation(cidx)] for _ in range(a.reps)]
    def selection(sel, k, rep=0):
        if sel == "random": return list(rand[rep][:k])
        if sel == "medoid": return [int(cidx[j]) for j in SEL.kmedoids(ctx.C[np.ix_(cidx, cidx)], k)]
        if sel == "strat": return [int(cidx[j]) for j in SEL.stratified(np.asarray(cats)[cidx], k, rng)]
        if sel in ("fa_opt", "emp", "oracle"): return list(orders[(sel, ctx.rank_k[k])][:k])
        return list(orders[sel][:k])
    for k in [k for k in ks if k <= len(cidx) - 1]:
        r = ctx.rank_k[k]
        for sel in sels:
            nrep = a.reps if sel in ("random", "strat") else 1
            for rep in range(nrep):
                S = np.array(selection(sel, k, rep))
                ZS = Zte[:, S]
                if "fa" in preds:
                    record(fi, te, sel, "fa", k, rep, S, PR.p_fa(ctx, S, ZS, r), Zte, ctx.sd)
                if sel in psels and rep < 5:
                    cache = {}
                    for p in preds:
                        if p in ("fa", "mean", "ens"): continue
                        cache[p] = PR.PREDICTORS[p](ctx, S, ZS)
                        record(fi, te, sel, p, k, rep, S, cache[p], Zte, ctx.sd)
                    if "ens" in preds:  # equal-weight average of the factor model, ridge, kNN and random-forest predictions
                        cache["fa"] = PR.p_fa(ctx, S, ZS, r)
                        record(fi, te, sel, "ens", k, rep, S, PR.p_ens(cache), Zte, ctx.sd)
    if "mean" in preds:
        for k in ks:
            record(fi, te, "none", "mean", k, 0, cidx[:k], np.zeros_like(Zte), Zte, ctx.sd)
    # full-information reference: predict each benchmark from all the others
    fa = ctx.fa_for(ctx.rank_k[max(ks)])
    errs = np.zeros((len(te), N)); errr = np.zeros((len(te), N))
    for t in np.flatnonzero(TM):
        S = np.array([j for j in cidx if j != t])
        P = FA.predict(fa, S, Zte[:, S])[:, t]
        errs[:, t] = (P - Zte[:, t]) ** 2; errr[:, t] = ((P - Zte[:, t]) * ctx.sd[t]) ** 2
    for j, i in enumerate(te):
        rows.append((models[i], fi, "all_but_one", "fa", len(cidx) - (a.target_frac == 0), 0,
                     np.sqrt(errs[j, TM].mean()), np.sqrt(errr[j, TM].mean()), np.nan))
    print(f"fold {fi + 1}/{len(folds)} done, {time.time() - t0:.0f}s, ranks {ctx.rank_k}", flush=True)

df = pd.DataFrame(rows, columns=["model", "fold", "selector", "predictor", "k", "rep", "rmse_z", "rmse_raw", "agg_err"])
df.insert(0, "suite", a.suite); df.insert(1, "protocol", a.protocol); df.insert(2, "tag", a.tag); df.insert(3, "seed", a.seed)
name = f"{a.suite}__{a.protocol}__{a.tag}"
df.to_csv(os.path.join(a.out, name + ".csv.gz"), index=False)
# pooled per-target Spearman between predicted and measured score over held-out models
def spearman_cols(P, Tm):
    out = []
    for t in range(N):
        ok = ~np.isnan(P[:, t]) & ~np.isnan(Tm[:, t])
        if ok.sum() > 5: out.append(np.corrcoef(rankdata(P[ok, t]), rankdata(Tm[ok, t]))[0, 1])
    return np.mean(out) if out else np.nan
rk = [dict(suite=a.suite, protocol=a.protocol, tag=a.tag, selector=s, predictor=p, k=k, rep=rep, spearman=spearman_cols(arr, truth))
      for (s, p, k, rep), arr in pooled.items()]
pd.DataFrame(rk).to_csv(os.path.join(a.out, name + "_rank.csv"), index=False)
print("done", name, len(df), "rows", f"{time.time() - t0:.0f}s", flush=True)
