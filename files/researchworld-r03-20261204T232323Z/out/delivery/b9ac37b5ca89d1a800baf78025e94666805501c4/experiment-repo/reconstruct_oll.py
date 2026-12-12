"""Reconstruct OLL truths from pinned public parquet, or prepare a truth-redacted artifact."""
import sys, shutil
from pathlib import Path
import numpy as np,pandas as pd
from experiment import load

def main():
 src=Path('outputs/oll'); mode=sys.argv[1]
 if mode=='redact':
  # Cell-level gain components can be joined to fixed-panel predictions to recover truth;
  # singleton proxy-group losses can also expose individual outcomes via cross-policy joins.
  for name in ['gain_cases.parquet','family_metrics.csv','gain_families.csv','matched_families.csv','ridge_families.csv','selector_families.csv','residual_comparison_groups.csv']:
   (src/name).unlink(missing_ok=True)
  for f in src.glob('*.parquet'):
   if f.name=='matrix.parquet': f.unlink(); continue
   d=pd.read_parquet(f); cols=[c for c in ['truth','truth_zero','actual_error','zero_error'] if c in d]
   if cols: d.drop(columns=cols).to_parquet(f,index=False)
 elif mode=='reconstruct':
  dest=Path(sys.argv[2]); dest.mkdir(parents=True,exist_ok=True); X,names,groups,tasks=load('oll'); rows=pd.read_csv(src/'rows.csv',keep_default_na=False); assert np.array_equal(rows.row.to_numpy(),np.arange(len(X))) and np.array_equal(rows.name.to_numpy(),names)
  for f in src.iterdir():
   if f.suffix!='.parquet': shutil.copy2(f,dest/f.name); continue
   d=pd.read_parquet(f)
   if 'prediction' in d and {'row','task'}.issubset(d.columns):
    y=X[d.row.to_numpy(dtype=int),d.task.to_numpy(dtype=int)]; assert np.isfinite(y).all(); d['truth']=y
    if 'prediction_zero' in d:
     d['truth_zero']=y; d['actual_error']=np.abs(y-d.prediction.to_numpy()); d['zero_error']=np.abs(y-d.prediction_zero.to_numpy())
   d.to_parquet(dest/f.name,index=False)
  pd.DataFrame(X,index=names,columns=tasks).to_parquet(dest/'matrix.parquet')
 else: raise ValueError('Use redact or reconstruct DEST')
if __name__=='__main__':main()
