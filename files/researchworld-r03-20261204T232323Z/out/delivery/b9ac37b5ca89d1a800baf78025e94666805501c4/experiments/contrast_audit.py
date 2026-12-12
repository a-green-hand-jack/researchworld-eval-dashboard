"""Paired common-target gains and operational no-query predictions on identical residual cells."""
import sys,json,numpy as np,pandas as pd
from pathlib import Path

def main(which):
 out=Path('outputs')/which; d=pd.read_parquet(out/'cases_blocked.parquet'); K=4 if which=='mteb' else 2
 # Verify that every random replicate and pooled policy shares k=0 target support.
 c=d[~d.operational]; keys=['fold','rotation','row','group','task']; base=c[(c.method=='pooled')&(c.k==0)][keys+['truth','prediction']].copy(); assert not base.duplicated(keys).any(); outputs={}
 if which=='mteb':
  panels=c[(c.k==K)&((c.method=='pooled')|c.method.str.startswith('random'))].copy(); expected=len(base); support=panels.groupby('method').size(); assert (support==expected).all(); merged=panels.merge(base,on=keys,validate='many_to_one',suffixes=('','_zero')); assert len(merged)==len(panels); assert np.allclose(merged.truth,merged.truth_zero)
  merged['error']=(merged.truth-merged.prediction).abs(); merged['zero_error']=(merged.truth-merged.prediction_zero).abs(); merged['policy']=np.where(merged.method=='pooled','pooled','random');
  row=merged.groupby(['policy','method','group','row','rotation'],as_index=False)[['error','zero_error']].mean(); row=row.groupby(['policy','group','row'],as_index=False)[['error','zero_error']].mean(); family=row.groupby(['policy','group'],as_index=False)[['error','zero_error']].mean(); w=family.pivot(index='group',columns='policy',values=['error','zero_error']).dropna(); assert np.allclose(w['zero_error','random'],w['zero_error','pooled']); a=(w['zero_error','random']-w['error','random']).to_numpy(); b=(w['error','random']-w['error','pooled']).to_numpy(); rng=np.random.default_rng(20261204); ix=rng.integers(len(w),size=(2000,len(w)))
  for label,v in [('zero_minus_random',a),('random_minus_pooled',b),('difference',a-b)]: outputs[label]={'mean':float(v.mean()),'ci':np.quantile(v[ix].mean(axis=1),[.025,.975]).tolist()}
  outputs['groups']=len(w); outputs['target_cells_per_panel']=expected; (out/'paired_gain_contrast.json').write_text(json.dumps(outputs,indent=2)+'\n')
 # On each k's target support compare that exact case's no-query and actual prediction.
 op=d[(d.operational)&(d.method=='tail')].copy(); ref=op[op.k==0][keys+['truth','prediction']]; assert not ref.duplicated(keys).any(); op=op.merge(ref,on=keys,validate='many_to_one',suffixes=('','_zero')); assert np.allclose(op.truth,op.truth_zero); op['actual_error']=(op.truth-op.prediction).abs(); op['zero_error']=(op.truth-op.prediction_zero).abs(); op.to_parquet(out/'residual_comparison_cases.parquet',index=False)
 rr=op.groupby(['k','group','row'],as_index=False)[['actual_error','zero_error']].mean(); gg=rr.groupby(['k','group'],as_index=False)[['actual_error','zero_error']].mean(); gg.to_csv(out/'residual_comparison_groups.csv',index=False); ans=gg.groupby('k').agg(actual_mae=('actual_error','mean'),zero_mae=('zero_error','mean'),groups=('group','size')).reset_index(); counts=op.groupby('k').agg(cells=('task','size'),rows=('row','nunique')).reset_index(); ans=ans.merge(counts,on='k'); ans.to_csv(out/'residual_comparison_summary.csv',index=False); print(which,outputs,ans.to_string(index=False))
if __name__=='__main__':main(sys.argv[1])
