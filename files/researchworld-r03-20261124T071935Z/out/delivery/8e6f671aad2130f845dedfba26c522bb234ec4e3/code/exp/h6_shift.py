"""H6 (post-hoc): shift multiplier for the d3 forecast, estimated from the HISTORY only.
usage: python3 -I exp/h6_shift.py SETTING [--reps 0-4] -> results/H6/<SETTING>/{outer,inner,inner_models,cal}.parquet

For every outer fold of the main cross-fit (the folds, fits and measured errors of results/<SETTING>, family-held-out for the
LLM matrices (E7), random over models for A1/A2) the history is the rows outside the test fold (and outside the test families for
the LLM matrices). Inside that history only:
 * inner folds: leave-one-family-out (families grouped at random into <= 10 folds when there are more; family = the
   run's `groups` for the LLM matrices, the organisation prefix of the model id for A1/A2); the inner fit uses the rank of the
   outer fit (rank selection is not repeated), the A_comp greedy order of the inner fit, and M = the inner history size;
 * per inner fold j and k: measured RMS error on the inner test models (availability-constrained selection, as in the outer eval)
   and the d3 forecast of the inner fit -> rho_j(k) = measured / d3 (RMS scale);
 * cal: one E6-style random split-conformal calibration (25% of the history as calibration models, fit on the rest).
Outer rows: measured RMS, d3, naive, q_k of the outer fit (d3 constants fixed, as analyze_h1.py).
Pre-declared choices (before looking at any H6 score): rho_hat for the gap test = MEAN of rho_j(k) over inner folds and k;
rho_hat for the stopping rule = 0.9-QUANTILE of rho_j(k) over inner folds and k; per-k variants are reported as variants."""
import sys, os, json, glob, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from settings import mteb_setting, llm_setting
from infer import Ctx
import fa as FA, bselect as SEL, theory as TH, analysis as A

D3A, D3B, D3E = 5.3, 3.2, -1.7
KGRID = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30, 40]
LLM = ('OLMB40', 'HELMMMLU', 'HELMLITE', 'OLMB6', 'LIVEBENCH')

ap = argparse.ArgumentParser(); ap.add_argument('setting'); ap.add_argument('--reps', default='0-4')
ap.add_argument('--max_inner', type=int, default=10); ap.add_argument('--out', default='results/H6')
a = ap.parse_args()
r0, r1 = (int(x) for x in a.reps.split('-')); REPS = range(r0, r1 + 1)
s = llm_setting(a.setting) if a.setting in LLM else mteb_setting(a.setting)
X, obs = s['X'], s['obs']; M, N0 = X.shape
fam = np.asarray(s['groups']) if a.setting in LLM else np.array([m.split('__')[0] for m in s['models']])
d = f"results/{a.setting}"; od = f"{a.out}/{a.setting}"; os.makedirs(od, exist_ok=True)
df = A.load(d); df = df[(df.selector == 'greedyAcomp') & (df.method == 'fa')]
info = {(i['rep'], i['fold']): i for f in sorted(glob.glob(f"{d}/info_rep*.json")) for i in json.load(open(f))}


def d3_curve(par, M_hist, ks):
    Lam, psi = par['Lam'], par['psi']; N = len(psi)
    order = SEL.greedy_design(par, np.arange(N), max(ks), 'A_comp')
    out = {}
    for k in ks:
        S = order[:k]
        naive = TH.bayes_error(Lam, psi, S); qk = float(Lam.shape[1] - np.trace(FA.gain_matrix(Lam, psi, S)[1])) if Lam.shape[1] else 0.0
        out[k] = (naive * np.exp((D3A + D3B * qk) / (M_hist - D3E)), naive, qk)
    return out


def measure(par, Xs, ob, ks):
    """per k: array of per-model mse on the model's remaining observed benchmarks, A_comp selection from its observed set."""
    res = {k: [] for k in ks}; N = Xs.shape[1]
    groups = {}
    for i in range(len(Xs)):
        if ob[i].sum() >= 3:
            groups.setdefault(np.where(ob[i])[0].tobytes(), (np.where(ob[i])[0], []))[1].append(i)
    for cand, models in groups.values():
        kg = [k for k in ks if k <= len(cand) - 3]
        if not kg: continue
        order = SEL.greedy_design(par, cand, max(kg), 'A_comp')
        for k in kg:
            S = order[:k]; YH = FA.predict_fa(par, S, Xs[np.ix_(models, S)])
            for a_, i in enumerate(models):
                T = np.setdiff1d(np.where(ob[i])[0], S)
                res[k].append(float(((YH[a_][T] - Xs[i][T]) ** 2).mean()))
    return {k: np.array(v) for k, v in res.items()}


def fit_inner(tr, cols, r, seed):
    ctx = Ctx(X[np.ix_(tr, cols)], obs[np.ix_(tr, cols)], r=r, seed=seed)
    return ctx


outer, inner, inner_models, cal = [], [], [], []
for rep in REPS:
    for fold in range(5):
        if (rep, fold) not in info: continue
        z = np.load(f"{d}/fit_rep{rep}_fold{fold}.npz"); Lam, psi, cols, te = z['Lam'], z['psi'], z['cols'], z['te']
        r = Lam.shape[1]; Nc = len(cols); Mh = info[(rep, fold)]['M']
        tr = np.setdiff1d(np.arange(M), te)
        if a.setting in LLM: tr = np.setdiff1d(tr, np.where(np.isin(fam, fam[te]))[0])
        assert len(tr) == Mh, (len(tr), Mh)
        ks = [k for k in KGRID if k <= Nc - 3]
        # outer: d3 of the outer fit and measured error of the main run (same rows as analyze_h1.py)
        od3 = d3_curve(dict(Lam=Lam, psi=psi), Mh, ks)
        g = df[(df.rep == rep) & (df.fold == fold)]
        for k in ks:
            gk = g[g.k == k]
            if len(gk) == 0: continue
            outer.append(dict(rep=rep, fold=fold, k=k, M=Mh, N=Nc, r=r, n_test=len(gk), measured=float(gk.mse.mean()),
                              d3=od3[k][0], naive=od3[k][1], qk=od3[k][2]))
        # inner leave-one-family-out inside the history
        rng = np.random.default_rng([rep, fold, 606])
        uf = rng.permutation(np.unique(fam[tr])); K = min(a.max_inner, len(uf))
        fo = {f: i % K for i, f in enumerate(uf)}; fi = np.array([fo[f] for f in fam[tr]])
        for j in range(K):
            te_in, tr_in = tr[fi == j], tr[fi != j]
            ctx = fit_inner(tr_in, cols, r, seed=rep * 100 + fold)
            Xt = (X[np.ix_(te_in, cols)] - ctx.m) / ctx.sd; ot = obs[np.ix_(te_in, cols)]
            mm = measure(ctx.par, Xt, ot, ks); dj = d3_curve(ctx.par, len(tr_in), ks)
            for k in ks:
                if len(mm[k]) == 0: continue
                inner.append(dict(rep=rep, fold=fold, inner=j, k=k, M_in=len(tr_in), n_test=len(mm[k]), measured=float(mm[k].mean()),
                                  d3=dj[k][0], naive=dj[k][1], qk=dj[k][2]))
                inner_models.append(pd.DataFrame(dict(rep=rep, fold=fold, inner=j, k=k, rmse=np.sqrt(mm[k]).astype(np.float32))))
        # E6-style split-conformal calibration: random 25% of the history as calibration models
        h = rng.permutation(tr); nc = max(len(h) // 4, 8); c_, p_ = h[:nc], h[nc:]
        ctx = fit_inner(p_, cols, r, seed=rep * 100 + fold)
        Xc = (X[np.ix_(c_, cols)] - ctx.m) / ctx.sd; oc = obs[np.ix_(c_, cols)]
        mm = measure(ctx.par, Xc, oc, ks)
        for k in ks:
            if len(mm[k]): cal.append(dict(rep=rep, fold=fold, k=k, n_cal=len(mm[k]), measured=float(mm[k].mean()),
                                           q90_rmse=float(np.quantile(np.sqrt(mm[k]), min(np.ceil((len(mm[k]) + 1) * 0.9) / len(mm[k]), 1.0)))))
        print(a.setting, rep, fold, 'r=', r, 'inner folds', K, flush=True)
pd.DataFrame(outer).to_parquet(f"{od}/outer.parquet"); pd.DataFrame(inner).to_parquet(f"{od}/inner.parquet")
pd.concat(inner_models).to_parquet(f"{od}/inner_models.parquet"); pd.DataFrame(cal).to_parquet(f"{od}/cal.parquet")
print('done')
