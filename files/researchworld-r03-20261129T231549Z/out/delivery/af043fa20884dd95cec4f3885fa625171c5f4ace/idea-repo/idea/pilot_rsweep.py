# Idea-role pilot, not a result. Paths: needs the matrix built by paper-repo code/build_mteb_matrix.py (pinned MTEB commit) at /hutian/pilot/work/mteb_wide.parquet; run from the repo root.
import sys, numpy as np
sys.argv=['x']
src = open('idea/pilot_selectors.py').read().split("rows = []")[0]
exec(src)
rng = np.random.default_rng(1); KS2=[1,2,3,4,5,6,8,12]
res = {}
for rep in range(2):
    perm = rng.permutation(Y.shape[0]); folds = np.array_split(perm,5)
    for te in folds:
        tr = np.setdiff1d(perm, te)
        Ztr, Zte, mu, sd = common.standardise(Y[tr], Y[te]); L, psi = fa(Ztr)
        ords = {f'aopt_r{r}': common.order_aopt(Ztr, r=r) for r in (2,3,5,8)}
        rnd = [rng.permutation(N) for _ in range(20)]
        for k in KS2:
            def err(S):
                S=np.array(S); t=np.setdiff1d(np.arange(N),S); return np.sqrt(((fa_predict(L,psi,S,Zte[:,S])-Zte)[:,t]**2).mean(1)).mean()
            base = np.mean([err(r_[:k]) for r_ in rnd])
            for n,o in ords.items(): res.setdefault((n,k),[]).append(err(o[:k])-base)
import pandas as pd
print(pd.Series({k:np.mean(v) for k,v in res.items()}).unstack().round(3).to_string())
