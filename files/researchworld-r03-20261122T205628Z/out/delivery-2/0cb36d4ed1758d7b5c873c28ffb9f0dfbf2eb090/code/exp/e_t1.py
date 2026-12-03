"""T1 (idea-repo H1, split-history forecast), dense matrices.
Per rep and outer fold (5 folds of models = test models, history H = the rest): H is split at random into halves A and B (n_split times).
The factor model is fitted on A (rank by held-out likelihood), the greedyAcomp order S is chosen on that fit, and error(k) is forecast from the A fit
with M = |A|: naive plug-in (a) and forecast_fpe (a)x(M+p)/(M-p). It is measured on B (held-out models, same selection), on the test models (same fit),
and in sample on A (optimism). Units: standardised by the A fit (history A only).
python exp/e_t1.py SETTING OUT [--reps 5] [--nsplit 4] -> OUT/t1_SETTING.parquet ; analysis in exp/analyze_t1.py"""
import sys, os, argparse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
import fa as FA, bselect as SEL, theory as TH
from settings import mteb_setting, llm_setting

ap = argparse.ArgumentParser(); ap.add_argument('setting'); ap.add_argument('out')
ap.add_argument('--reps', type=int, default=5); ap.add_argument('--nsplit', type=int, default=4)
ap.add_argument('--kgrid', default='1,2,3,5,8,12,20'); ap.add_argument('--max_models', type=int, default=0)
a = ap.parse_args()
s = llm_setting(a.setting) if a.setting in ('OLMB40', 'HELMMMLU', 'HELMLITE', 'OLMB6', 'LIVEBENCH') else mteb_setting(a.setting)
X, obs = s['X'], s['obs']
if not obs.all():              # complete-case rows, only when almost all rows are complete (HELMLITE: 90 of 91); sparser matrices (LIVEBENCH) are out of scope
    cc = obs.all(1); assert cc.mean() >= 0.9, 'dense matrices only'
    X, obs = X[cc], obs[cc]; s = dict(s, groups=np.asarray(s['groups'])[cc]) if 'groups' in s else s
G = np.asarray(s.get('groups', np.arange(len(X))))
Mtot, N = X.shape
KS = [int(k) for k in a.kgrid.split(',') if int(k) < N - 3]
ranks = [r for r in (0, 1, 2, 3, 4, 6, 8, 12, 16, 24) if r < N // 2 + 1]
rows = []; os.makedirs(a.out, exist_ok=True)
for rep in range(a.reps):
    rng = np.random.default_rng([rep, 11, sum(map(ord, a.setting))])
    fams = rng.permutation(np.unique(G)); fo = {f: i % 5 for i, f in enumerate(fams)}
    fold = np.array([fo[g] for g in G])                # family-grouped outer folds (singleton families on MTEB: = random folds)
    for f in range(5):
        te = np.where(fold == f)[0]; H = np.where(fold != f)[0]
        for sp in range(a.nsplit):
            h = rng.permutation(H); A, B = h[:len(h) // 2], h[len(h) // 2:]
            Bk = B
            mu = X[A].mean(0); sd = X[A].std(0, ddof=1)
            Z = lambda r_: (X[r_] - mu) / sd
            XA, XB, XT = Z(A), Z(Bk), Z(te)
            r_cv, _ = FA.cv_select_rank(XA, np.ones(XA.shape, bool), ranks, nfold=3, seed=rep * 10 + sp)
            par = FA.fit_fa(XA, np.ones(XA.shape, bool), r_cv, seed=rep * 10 + sp)
            order = SEL.greedy_design(par, np.arange(N), max(KS), 'A_comp')
            for k in KS:
                S = order[:k]; T = np.setdiff1d(np.arange(N), S)
                err = lambda Xr: float(((FA.predict_fa(par, S, Xr[:, S])[:, T] - Xr[:, T]) ** 2).mean())
                rows.append(dict(setting=a.setting, rep=rep, fold=f, split=sp, k=k, M=len(A), r=r_cv, n_test=len(te), n_B=len(Bk),
                                 insample_A=err(XA), measured_B=err(XB), measured_test=err(XT),
                                 naive=TH.bayes_error(par['Lam'], par['psi'], S), fpe=TH.forecast_fpe(par['Lam'], par['psi'], len(A), S)))
        print(a.setting, rep, f, flush=True)
    pd.DataFrame(rows).to_parquet(f"{a.out}/t1_{a.setting}.parquet")
