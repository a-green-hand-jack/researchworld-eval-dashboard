"""Export per-request and per-case diagnostics; no inference here.
Requires frozen lock/calibration.json. Raw vectors remain in case NPZ files.
"""
import glob,json,pickle,os
from collections import Counter
from itertools import combinations
import numpy as np,pandas as pd
from game import score,signed_top
from policies import scores,membership_verifier

with open('lock/calibration.json') as f:cal=json.load(f)
os.makedirs('artifacts/exports',exist_ok=True)
requests=[]; diagnostics=[]; policies=[]
for name in ('german','acs'):
 with open('artifacts/'+name+'.pkl','rb') as f:s=pickle.load(f)
 for key in (('rf','gb') if name=='german' else ('rf','gb','mlp')):
  if os.environ.get('CELL') and os.environ['CELL']!=name+'_'+key:continue
  model=s['models'][key]; fit_scores=score(model,key,s['X'][s['fit']]);scale=float(np.quantile(fit_scores,.75)-np.quantile(fit_scores,.25));scale=scale or float(np.ptp(fit_scores))
  paths=sorted(glob.glob(f'artifacts/cases/{name}_{key}_test/*.npz'));expected=len(s['test'])
  if len(paths)!=expected:raise RuntimeError(f'incomplete {name}_{key} {len(paths)}/{expected}')
  compfiles=glob.glob(f'artifacts/comparators/{name}_{key}_test/*.npz')
  if len(compfiles)!=expected:raise RuntimeError(f'incomplete comparators {name}_{key} {len(compfiles)}/{expected}')
  for n,path in enumerate(paths):
   z=np.load(path); ref=z['exact'];truth=signed_top(ref); mag=np.sort(abs(ref))[::-1]; margin=min((mag[2]-mag[3])/2,mag[2]);
   cpath=f'artifacts/comparators/{name}_{key}_test/{n:04}.npz'; comp=np.load(cpath) if os.path.exists(cpath) else None
   for P in (2,8,24):
    pair=z[f'pairs_{P}'];est=pair.mean(axis=1); top=[signed_top(v) for v in est]; pool=Counter(top[:4]);maxvote=max(pool.values());modes=sorted(k for k,v in pool.items() if v==maxvote);mode=modes[0];
    upool=Counter(tuple(i for i,_ in x) for x in top[:4]); umax=max(upool.values()); umodes=sorted(k for k,v in upool.items() if v==umax);umode=umodes[0];utruth=tuple(i for i,_ in truth)
    agreed=[];wrong=[]
    for a,b in combinations(range(4,16),2):
     agree=top[a]==top[b];agreed.append(agree);wrong.append(agree and top[a]!=truth)
    diag={'dataset':name,'model':key,'case':n,'cap':P,'agreement':np.mean(agreed),'wrong_agree':np.mean(wrong),'agreement_seed45':int(top[4]==top[5]),'wrong_agree_seed45':int(top[4]==top[5] and top[4]!=truth),'mode_wrong':int(mode!=truth),'mode_tie':int(len(modes)>1),'unsigned_mode_wrong':int(umode!=utruth),'unsigned_mode_tie':int(len(umodes)>1),'reference_margin':margin,'exact_boundary_tie':int(mag[2]==mag[3]),'exact_selected_zero':int(mag[2]==0),'near_boundary_1e-12':int(abs(mag[2]-mag[3])<=1e-12),'unique_masks_cached':int(z['unique_masks']),'oracle_efficiency_abs':float(abs(ref.sum()-(z['full']-z['baseline'])))}
    diagnostics.append(diag)
    cfg=cal['cells'][name+'_'+key][str(P)];target=cfg['split_rate']
    for r in range(16):
     sc=scores(pair[r]);v=est[r];refset=set(i for i,_ in truth);sel=set(i for i,_ in top[r]); outsiders=set(range(len(v)))-sel
     d={'dataset':name,'model':key,'case':n,'cap':P,'replicate':r,'signed_error':int(top[r]!=truth),'unsigned_error':int(sel!=refset),'linf':float(np.max(abs(v-ref))),'l2':float(np.linalg.norm(v-ref)),'display':repr(top[r]),'reference':repr(truth),'modal_error':int(top[r]!=mode),'unsigned_modal_error':int(tuple(i for i,_ in top[r])!=umode),'margin':sc['margin'],'maxse':sc['maxse'],'contrast':sc['contrast']}
     for tol in (.01,.05):
      t=tol*scale; rank_ok=max(abs(ref[j]) for j in outsiders)-min(abs(ref[j]) for j in sel)<=t
      sign_ok=all(np.sign(v[j])==np.sign(ref[j]) or abs(ref[j])<=t for j in sel)
      d[f'tolerant_error_{int(100*tol)}pct']=int(not(rank_ok and sign_ok))
     requests.append(dict(d,estimator='permutation',emitted=1,nonemission=0,rows=-1,unique=-1,seconds=np.nan))
     verifier=membership_verifier(pair[r]);rand=np.random.default_rng(np.random.SeedSequence([961145,0 if name=='german' else 1,{'rf':0,'gb':1,'mlp':2}[key],n,P,r])).random(5)
     accept={'always':True,'split':sc['split'],'verifier':verifier,'verifier_signed':verifier and sc['directional']>1,'random_match':rand[0]<target}
     for index,field in enumerate(('contrast','margin','maxse'),1):
      for purpose in ('matched','coverage65'):
       rule=cfg['scores'][field][purpose]; const=rule['constant'];thr=rule['threshold'];accept[field+'_'+purpose]=const if const is not None else (sc[field]>thr or (sc[field]==thr and rand[index]<rule['tie_probability']))
     for policy,accepted in accept.items():policies.append({'dataset':name,'model':key,'case':n,'cap':P,'replicate':r,'policy':policy,'accepted':int(accepted),'wrong':int(accepted and top[r]!=truth),'unsigned_wrong':int(accepted and sel!=refset),'unsigned_modal_wrong':int(accepted and tuple(i for i,_ in top[r])!=umode)})
     for method in ('kernel','leverage','wls'):
      vec=comp[f'{method}_{P}_phi'][r] if comp is not None else np.full(len(ref),np.nan);emit=bool(np.isfinite(vec).all());err=int(signed_top(vec)!=truth) if emit else 0
      requests.append({'dataset':name,'model':key,'case':n,'cap':P,'replicate':r,'estimator':method,'emitted':int(emit),'nonemission':int(not emit),'signed_error':err,'unsigned_error':int(set(i for i,_ in signed_top(vec))!=refset) if emit else 0,'linf':float(np.max(abs(vec-ref))) if emit else np.nan,'l2':float(np.linalg.norm(vec-ref)) if emit else np.nan,'rows':int(comp[f'{method}_{P}_rows'][r]) if comp is not None else -1,'unique':int(comp[f'{method}_{P}_unique'][r]) if comp is not None else -1,'seconds':float(comp[f'{method}_{P}_seconds'][r]) if comp is not None else np.nan})
  print('exported',name,key,len(paths),flush=True)
suffix='_'+os.environ['CELL'] if os.environ.get('CELL') else ''
pd.DataFrame(requests).to_csv(f'artifacts/exports/requests{suffix}.csv.gz',index=False,compression='gzip')
pd.DataFrame(diagnostics).to_csv(f'artifacts/exports/diagnostics{suffix}.csv.gz',index=False,compression='gzip')
pd.DataFrame(policies).to_csv(f'artifacts/exports/policies{suffix}.csv.gz',index=False,compression='gzip')
