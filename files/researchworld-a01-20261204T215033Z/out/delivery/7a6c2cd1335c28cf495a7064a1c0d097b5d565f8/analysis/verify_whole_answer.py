#!/usr/bin/env python3
"""Replay whole-answer frontier witnesses and compare independently run point caps."""
import json,re
import numpy as np,pandas as pd
from audit import load,cardinal,replay,scores,Q,INF
X,ids,_=load('helm');text=open('data/mmlu_card.md').read();counts={k:int(v) for k,v in re.findall(r'- config_name: ([^\n]+)\n(?:(?!- config_name:).)*?  - name: test\n    num_bytes: [^\n]+\n    num_examples: (\d+)',text,re.S)};raw=json.load(open('data/helm.json')); names=[c['run_spec_names'][0].split('subject=')[1].split(',')[0] for c in raw['rows'][0][2:]];N=np.array([counts[s] for s in names]);C=np.rint(np.array([[c['value'] for c in row[2:]] for row in raw['rows']])*N).astype(int);B=scores(X)[2];r=pd.read_csv('results/helm_whole_answer_reversal_class.csv');rec=[]
for _,row in r.iterrows():
 p=int(row['index'])
 for label in ['20','100']:
  for kind in ['mean_less_both_finite','median_less_both_finite','mean_less_one_unreachable','median_less_one_unreachable']:
   num=int(row[f'{kind}_num_{label}']);den=int(row[f'{kind}_den_{label}'])
   if num<0:continue
   u=np.maximum(X[p],np.rint(np.minimum(N,C[p]+N*num//den)/N*Q).astype(int))
   for rule in ['mean','median']:
    k,sub=cardinal(X,p,u,rule);assert k==int(row[f'{kind}_K{rule}_{label}']);assert k==INF or replay(X,p,u,rule,sub,B)
    rec.append((ids[p],p,label,kind,num,den,rule,k,','.join(map(str,sub))))
pd.DataFrame(rec,columns=['id','index','domain','kind','cap_num','cap_den','rule','k','support_indices']).to_csv('results/helm_whole_answer_witnesses.csv',index=False)
point=pd.read_csv('results/helm_em.csv'); inv=pd.read_csv('results/helm_whole_answer_inverse.csv'); checked=0
for _,z in point[point.rule.isin(['mean','median'])].iterrows():
 f=inv[(inv['index']==z['index'])&(inv.rule==z.rule)]; good=f[(f.numerator>=0)&(f.numerator*Q<=z.cap_lattice*f.denominator)]; k=int(good.budget.min()) if len(good) else INF;assert k==z.k,(z['index'],z.cap_lattice,z.rule,k,z.k);checked+=1
print('witnesses replayed',len(rec),'pointwise cases verified',checked)
