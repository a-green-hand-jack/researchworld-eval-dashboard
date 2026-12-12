#!/usr/bin/env python3
"""Exact rational whole-answer cap breakpoint inverse for HELM matched cohort."""
import json,re
from fractions import Fraction
import numpy as np,pandas as pd
from audit import load,cardinal,Q,INF

def main():
 X,ids,_=load('helm'); targets=np.flatnonzero(pd.read_csv('results/helm_entrants.csv').matched)
 text=open('data/mmlu_card.md').read(); counts={k:int(v) for k,v in re.findall(r'- config_name: ([^\n]+)\n(?:(?!- config_name:).)*?  - name: test\n    num_bytes: [^\n]+\n    num_examples: (\d+)',text,re.S)}
 raw=json.load(open('data/helm.json')); names=[c['run_spec_names'][0].split('subject=')[1].split(',')[0] for c in raw['rows'][0][2:]]; N=np.array([counts[s] for s in names]); source=np.array([[c['value'] for c in row[2:]] for row in raw['rows']]); C=np.rint(source*N).astype(int);assert np.max(abs(source*N-C))<1e-8
 breaks=sorted({Fraction(q,int(n)) for n in N for q in range(n+1)}); bound20=max(i for i,f in enumerate(breaks) if f<=Fraction(1,5)); rec=[]; summaries=[]
 print('breakpoints',len(breaks),'20-index',bound20,flush=True)
 for p in targets:
  cache={}
  def budget(i,rule):
   key=(i,rule)
   if key not in cache:
    z=breaks[i]; counts1=np.minimum(N,C[p]+N*z.numerator//z.denominator);u=np.maximum(X[p],np.rint(counts1/N*Q).astype(int)); cache[key]=cardinal(X,p,u,rule)[0]
   return cache[key]
  arr=[]
  for rule in ('mean','median'):
   out=[]
   for k in range(len(N)+1):
    if budget(len(breaks)-1,rule)>k:out.append(len(breaks));continue
    lo=0;hi=len(breaks)-1
    while lo<hi:
     mid=(lo+hi)//2
     if budget(mid,rule)<=k:hi=mid
     else:lo=mid+1
    out.append(lo)
   arr.append(np.array(out))
  a,b=arr
  for k,(i,j) in enumerate(zip(a,b)):
   for rule,t in [('mean',i),('median',j)]:
    z=breaks[t] if t<len(breaks) else None
    rec.append((ids[p],p,k,rule,int(t),z.numerator if z is not None else -1,z.denominator if z is not None else -1))
  row={'id':ids[p],'index':p}
  for bound,label in [(bound20,'20'),(len(breaks)-1,'100')]:
   candidates=sorted(set([0,bound]+[int(v) for v in np.r_[a,b] if v<=bound])); seen={}
   for i in candidates:
    ia=np.flatnonzero(a<=i);ib=np.flatnonzero(b<=i); ka=int(ia[0]) if len(ia) else INF;kb=int(ib[0]) if len(ib) else INF
    if ka==kb: continue
    key=('mean_less' if ka<kb else 'median_less')+('_both_finite' if ka<INF and kb<INF else '_one_unreachable')
    seen.setdefault(key,(breaks[i].numerator,breaks[i].denominator,ka,kb))
   for key in ['mean_less_both_finite','median_less_both_finite','mean_less_one_unreachable','median_less_one_unreachable']:
    for col,val in zip(['num','den','Kmean','Kmedian'],seen.get(key,(-1,-1,-1,-1))):row[f'{key}_{col}_{label}']=val
   row[f'any_reversal_{label}']=any(k.startswith('mean_less') for k in seen) and any(k.startswith('median_less') for k in seen)
   row[f'both_finite_reversal_{label}']='mean_less_both_finite' in seen and 'median_less_both_finite' in seen
  summaries.append(row)
 pd.DataFrame(rec,columns=['id','index','budget','rule','break_index','numerator','denominator']).to_csv('results/helm_whole_answer_inverse.csv',index=False)
 r=pd.DataFrame(summaries);r.to_csv('results/helm_whole_answer_reversal_class.csv',index=False);print('reversals',r[['any_reversal_20','both_finite_reversal_20','any_reversal_100','both_finite_reversal_100']].sum().to_dict(),flush=True)
if __name__=='__main__':main()
