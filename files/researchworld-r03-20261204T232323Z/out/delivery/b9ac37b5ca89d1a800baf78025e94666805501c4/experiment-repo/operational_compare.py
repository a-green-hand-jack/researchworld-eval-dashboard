"""Descriptive policies and exact-residual zero-query MAE; outputs no OLL cell truths/group losses."""
import sys,numpy as np,pandas as pd
from pathlib import Path
from experiment import load

def main(which):
 out=Path('outputs')/which; d=pd.read_parquet(out/'cases_blocked.parquet'); d=d[d.operational].copy(); X,names,groups,tasks=load(which)
 if 'truth' not in d: d['truth']=X[d.row.to_numpy(dtype=int),d.task.to_numpy(dtype=int)]
 assert np.isfinite(d.truth).all(); keys=['fold','rotation','row','group','task']; ref=d[(d.method=='pooled')&(d.k==0)][keys+['truth','prediction']]; assert not ref.duplicated(keys).any()
 d=d.merge(ref,on=keys,suffixes=('','_zero'),validate='many_to_one'); assert np.array_equal(d.truth.to_numpy(),d.truth_zero.to_numpy()); d['error']=(d.truth-d.prediction).abs(); d['zero_error']=(d.truth-d.prediction_zero).abs(); d['policy']=d.method.str.replace(r'^random\d+$','random',regex=True)
 # Score cases within row and draw, then average random draws for each row and family.
 r=d.groupby(['policy','method','k','group','row'],as_index=False).agg(mae=('error','mean'),zero_mae=('zero_error','mean'),returned=('returned','first'))
 r=r.groupby(['policy','k','group','row'],as_index=False)[['mae','zero_mae','returned']].mean(); g=r.groupby(['policy','k','group'],as_index=False).agg(mae=('mae','mean'),zero_mae=('zero_mae','mean'),returned=('returned','mean'),rows=('row','size')); summary=g.groupby(['policy','k'],as_index=False).agg(mae=('mae','mean'),zero_mae=('zero_mae','mean'),returned=('returned','mean'),groups=('group','size'),rows=('rows','sum'))
 # The random row/group union can count a row scorable in any replicate; expose actual per-draw support too.
 support=d.groupby(['policy','method','k']).agg(cells=('task','size'),rows=('row','nunique'),groups=('group','nunique')).reset_index(); support=support.groupby(['policy','k'],as_index=False).agg(mean_draw_cells=('cells','mean'),min_draw_rows=('rows','min'),max_draw_rows=('rows','max'),min_draw_groups=('groups','min'),max_draw_groups=('groups','max')); summary=summary.merge(support,on=['policy','k']); published=pd.read_csv(out/'summary.csv'); published=published[(published.scheme=='blocked')&published.operational]; check=summary.merge(published,left_on=['policy','k'],right_on=['method','k'],validate='one_to_one'); assert len(check)==len(summary) and np.allclose(check.mae_x,check.mae_y); residual=pd.read_csv(out/'residual_comparison_summary.csv'); tail=summary[summary.policy=='tail'].merge(residual,on='k',validate='one_to_one'); assert np.allclose(tail.zero_mae_x,tail.zero_mae_y); summary.to_csv(out/'operational_policy_summary.csv',index=False)
 # Per-task evaluation support, averaged over random draws. Counts are records, not losses.
 count=d.groupby(['policy','method','k','task']).size().rename('cells').reset_index(); repeats=d.groupby(['policy','k']).method.nunique().rename('draws'); count=count.groupby(['policy','k','task'],as_index=False).cells.sum(); count=count.merge(repeats,on=['policy','k']); count['mean_cells_per_draw']=count.cells/count.draws; count['task_name']=tasks[count.task.to_numpy(dtype=int)]; count.drop(columns='cells').to_csv(out/'operational_policy_task_support.csv',index=False)
 # Panel frequency across fold/draw instances: each fit has its own panel.
 p=pd.read_csv(out/'panels.csv').fillna(''); p=p[(p.scheme=='blocked')&(p.operational)].copy(); p['policy']=p.method.str.replace(r'^random\d+$','random',regex=True); entries=[]
 for (policy,k),z in p.groupby(['policy','k']):
  total=len(z); ct={}
  for panel in z.panel:
   for task in panel.split('|') if panel else []: ct[task]=ct.get(task,0)+1
  for task,n in sorted(ct.items()): entries.append((policy,k,task,n,total,n/total))
 pd.DataFrame(entries,columns=['policy','k','task_name','selected_fit_draws','fit_draws','selected_fraction']).to_csv(out/'operational_policy_panel_support.csv',index=False)
 print(which,summary.to_string(index=False))
if __name__=='__main__':main(sys.argv[1])
