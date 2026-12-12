"""Post-hoc convergence sensitivity on the grouped MTEB backtest.

Keep the native split and the first archived masking replicate per fold. Test
only Trace at two relevant budgets; compare original and longer EM fits.
"""
import time
import numpy as np
import pandas as pd
from experiment import DATASETS, OUT, SEED, fold_sets, load, stats, thin
from model import fit_gaussian, greedy, predict


def main():
    x, meta, tasks = load('mteb')
    tasks = np.arange(len(tasks)); ids = meta.index.to_numpy()
    modelrows,fitrows=[],[]
    start=time.perf_counter()
    for kind, f, tr, te, g in fold_sets('mteb',x,meta):
        if kind!='group':
            continue
        for history in ['Native','MCAR','MNAR']:
            seed=SEED+100*(1+DATASETS.index('mteb'))+f+1000
            train=x[tr] if history=='Native' else thin(x[tr],np.random.default_rng(seed),history)
            prev={}
            for cap in [80,500]:
                mu,cov,scale,steps,converged=fit_gaussian(train,max_iter=cap)
                targets=x[te]
                order=greedy(cov,tasks,tasks,'trace',32)
                for k in [8,32]:
                    s=order[:k]
                    if cap==80:
                        prev[k]=s
                    fitrows.append((f,history,cap,steps,converged,k,len(set(s)&set(prev[k]))))
                    pred,var=predict(mu,cov,targets,s)
                    a=stats(targets,pred,var,~np.isin(tasks,s),(-1,1),np.isfinite(targets[:,s]).sum(axis=1))
                    for i,b in enumerate(a):
                        modelrows.append((f,history,cap,k,ids[te[i]],g[te[i]],*b))
            print(f,history,'long fit',steps,converged,flush=True)
    pd.DataFrame(modelrows,columns=['fold','history','cap','k','model','cluster','sq','absolute','count','rawsq','variance','visible','fourth']).to_csv(OUT/'cap_losses.csv',index=False)
    pd.DataFrame(fitrows,columns=['fold','history','cap','steps','converged','k','overlap']).to_csv(OUT/'cap_fits.csv',index=False)
    print('cap sensitivity wall seconds',time.perf_counter()-start,flush=True)

if __name__=='__main__':
    main()
