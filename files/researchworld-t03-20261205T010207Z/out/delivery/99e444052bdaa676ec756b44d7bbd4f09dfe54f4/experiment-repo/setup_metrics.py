"""Fixed-model held-out performance and score-scale sensitivity."""
import os,pickle,glob,json
import numpy as np,pandas as pd
from sklearn.metrics import roc_auc_score,balanced_accuracy_score
from game import score,signed_top
os.makedirs('artifacts/summaries',exist_ok=True)
os.makedirs('artifacts/exports',exist_ok=True)
rows=[]
for name in ('german','acs'):
 with open('artifacts/'+name+'.pkl','rb') as f:s=pickle.load(f)
 idx=s['test'];X=s['X'][idx];y=s['y'][idx]
 for key,model in s['models'].items():
  sc=score(model,key,X);pred=sc>=(.5 if key=='rf' else 0.)
  auc=roc_auc_score(y,sc);bal=balanced_accuracy_score(y,pred);rng=np.random.default_rng(20261205);ab=[];bb=[]
  for _ in range(1000):
   j=rng.integers(0,len(y),len(y))
   if len(np.unique(y[j]))==2:ab.append(roc_auc_score(y[j],sc[j]));bb.append(balanced_accuracy_score(y[j],pred[j]))
  row={'dataset':name,'model':key,'score':'positive probability' if key=='rf' else 'positive raw margin','n':len(y),'positive':int(y.sum()),'AUROC':auc,'AUROC_lo':np.quantile(ab,.025),'AUROC_hi':np.quantile(ab,.975),'balanced_accuracy':bal,'balanced_accuracy_lo':np.quantile(bb,.025),'balanced_accuracy_hi':np.quantile(bb,.975),'threshold':.5 if key=='rf' else 0.,'fit_n':len(s['fit']),'cal_n':len(s['cal']),'test_n':len(s['test']),'background_n':len(s['background'])}
  rows.append(row)
pd.DataFrame(rows).to_csv('artifacts/summaries/setup.csv',index=False)
# Same fit and identical path seeds, but different coalition game.
files=glob.glob('artifacts/score_sensitivity/*.npz')
if len(files)!=128:raise RuntimeError(f'incomplete probability sensitivity {len(files)}/128')
result=[]
for path in files:
 n=int(os.path.basename(path)[:-4]);p=np.load(path);r=np.load(f'artifacts/cases/acs_gb_test/{n:04}.npz');ps=signed_top(p['exact']);rs=signed_top(r['exact']);
 for rep in range(4,16):
  pp=signed_top(p['pairs'][rep].mean(axis=0));rr=signed_top(r['pairs_8'][rep].mean(axis=0));result.append({'case':n,'replicate':rep,'raw_error':int(rr!=rs),'prob_error':int(pp!=ps),'exact_game_changed':int(rs!=ps)})
pd.DataFrame(result).to_csv('artifacts/exports/score_scale.csv.gz',index=False,compression='gzip')
