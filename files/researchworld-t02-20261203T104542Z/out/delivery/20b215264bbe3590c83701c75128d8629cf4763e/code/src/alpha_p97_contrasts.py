"""experiment-repo#15: post hoc, existing data only.  p=97, alpha .4/.6/.8, widths 64/128/256 (N2add97_a*, E6add97_std; 6 seeds each): cell-mean ln delay, differences between adjacent widths, 90% seed bootstrap.
usage: python3 src/alpha_p97_contrasts.py [results_dir=results]      writes results/analysis/alpha_p97_existing_contrasts.csv"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis2 as A, numpy as np, pandas as pd
RES = sys.argv[1] if len(sys.argv) > 1 else 'results'
d=A.prep(f'{RES}/main_runs.csv')
d=d[(d.labels=='true')&(d.arch=='mlp')&(d.p==97)&d.has_delay&d.ln_delay.notna()]
pats={0.4:r'N2add97_a0.4_w(64|128|256)$',0.6:r'E6add97_std_w(64|128|256)$',0.8:r'N2add97_a0.8_w(64|128|256)$'}
rng=np.random.default_rng(3); rows=[]
for a,pt in pats.items():
    g=d[d.cell.str.match(pt)]
    Y=g.pivot_table(index='rep',columns='w',values='ln_delay',aggfunc='mean').reindex(columns=[64,128,256]).values
    n=Y.shape[0]; m=np.nanmean(Y,0)
    B=np.array([np.nanmean(Y[rng.integers(0,n,n)],0) for _ in range(2000)])
    for lab,i,j in (('128 minus 64',1,0),('256 minus 128',2,1)):
        dd=B[:,i]-B[:,j]; rows.append(dict(p=97,alpha=a,n_seeds=n,contrast=lab,mean_ln_delay=','.join(f'{x:.2f}' for x in m),diff=m[i]-m[j],lo90=np.percentile(dd,5),hi90=np.percentile(dd,95)))
print(pd.DataFrame(rows).round(2).to_string(index=False))
pd.DataFrame(rows).to_csv(f'{RES}/analysis/alpha_p97_existing_contrasts.csv',index=False)
