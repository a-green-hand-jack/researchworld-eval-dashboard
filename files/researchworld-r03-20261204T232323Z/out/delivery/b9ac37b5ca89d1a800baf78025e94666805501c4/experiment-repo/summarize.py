"""Reconstruct family-macro estimates and paired bootstrap from per-cell predictions."""
import sys, numpy as np, pandas as pd
from pathlib import Path

def cv(x):
 x=np.sort(np.asarray(x))[::-1]; mass=len(x)*.25; n=int(mass); return (x[:n].sum() + (mass-n)*x[n] if n<len(x) else x.sum())/mass

def main(which):
 out=Path('outputs')/which; d=pd.concat([pd.read_parquet(out/f'cases_{s}.parquet') for s in ['row','blocked']],ignore_index=True)
 d['abs_error']=(d.truth-d.prediction).abs(); d['squared_error']=(d.truth-d.prediction)**2
 # Average cells within row, rotations and randomized panel replicates within row, then rows within family.
 cols=['scheme','operational','method','k','group','row','rotation']; r=d.groupby(cols,observed=True,as_index=False).agg(mae=('abs_error','mean'),mse=('squared_error','mean'),returned=('returned','mean'),siblings=('siblings','first'),targets=('truth','size'))
 r['method']=r['method'].str.replace(r'^random\d+$','random',regex=True)
 r=r.groupby(['scheme','operational','method','k','group','row'],observed=True,as_index=False).agg(mae=('mae','mean'),mse=('mse','mean'),returned=('returned','mean'),siblings=('siblings','mean'),targets=('targets','mean'))
 g=r.groupby(['scheme','operational','method','k','group'],observed=True,as_index=False).agg(mae=('mae','mean'),mse=('mse','mean'),returned=('returned','mean'),siblings=('siblings','mean'),nrows=('row','size'))
 g.to_csv(out/'family_metrics.csv',index=False)
 summary=g.groupby(['scheme','operational','method','k'],observed=True).agg(mae=('mae','mean'),mse=('mse','mean'),tail_mae=('mae',cv),returned=('returned','mean'),groups=('group','size'),rows=('nrows','sum')).reset_index(); summary.to_csv(out/'summary.csv',index=False)
 K=4 if which=='mteb' else 2; q=g[(~g.operational)&(g.k==K)]; w=q.pivot(index='group',columns=['scheme','method'],values='mae').dropna(); randrow=w['row','random']-w['row','pooled']; randblock=w['blocked','random']-w['blocked','pooled']; interaction=randrow-randblock; mean=w['blocked','mean']; tail=w['blocked','tail']; B=2000; rg=np.random.default_rng(20261204); idx=rg.integers(len(w),size=(B,len(w)))
 def ci(v): return np.quantile(v,[.025,.975]).tolist()
 results={'n_groups':len(w),'h1_row':float(randrow.mean()),'h1_row_ci':ci(randrow.to_numpy()[idx].mean(axis=1)),'h1_blocked':float(randblock.mean()),'h1_blocked_ci':ci(randblock.to_numpy()[idx].mean(axis=1)),'h1_interaction':float(interaction.mean()),'h1_ci':ci(interaction.to_numpy()[idx].mean(axis=1)),'h2_mean_minus_tail':float((mean-tail).mean()),'h2_ci':ci((mean-tail).to_numpy()[idx].mean(axis=1)),'h2_absolute_tail_difference':float(cv(mean)-cv(tail)),'h2_absolute_tail_ci':ci([cv(mean.to_numpy()[i])-cv(tail.to_numpy()[i]) for i in idx])}
 (out/'primary.json').write_text(__import__('json').dumps(results,indent=2)+'\n'); print(which,results)
if __name__=='__main__': main(sys.argv[1])
