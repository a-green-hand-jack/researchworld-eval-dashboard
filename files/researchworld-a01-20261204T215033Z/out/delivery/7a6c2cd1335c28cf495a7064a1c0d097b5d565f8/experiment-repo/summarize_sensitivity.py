#!/usr/bin/env python3
import pandas as pd,numpy as np
from audit import INF

def main(name):
 p=pd.read_csv(f'results/{name}_cases.csv'); p=p[['index','cap_lattice','rule','k']].rename(columns={'k':'primary_k'}); out=[]
 modes=['basic','roster','omit']+(['em'] if name=='helm' else [])
 for mode in modes:
  s=pd.read_csv(f'results/{name}_{mode}.csv').merge(p,on=['index','cap_lattice','rule'],how='left')
  # Headroom fractions are not directly comparable to point caps.
  s=s[s.scenario!='headroom_fraction'];
  for (sc,cap,rule),g in s.groupby(['scenario','cap_lattice','rule']):
   out.append({'mode':mode,'scenario':sc,'cap_lattice':cap,'rule':rule,'n':len(g),'changed_k':int((g.k!=g.primary_k).sum()),'new_reachable':int(((g.k>=0)&(g.k<INF)&(g.primary_k==INF)).sum()),'new_unreachable':int(((g.k==INF)&(g.primary_k>=0)&(g.primary_k<INF)).sum()),'unresolved':int((g.k<0).sum())})
 pd.DataFrame(out).to_csv(f'results/{name}_sensitivity_summary.csv',index=False)
 for cap in [20000,50000,100000]:
  q=pd.DataFrame(out); print(name,cap, q[(q.cap_lattice==cap)&q.scenario.isin(['cofirst','precision_1e-4','attainable_em','all_raw','controlled_display_4task','controlled_raw_4task'])][['scenario','rule','n','changed_k','new_reachable','new_unreachable']].to_string(index=False))
 for mode in ['roster','omit']:
  q=pd.DataFrame(out); print(name,mode,q[(q['mode']==mode)&(q.cap_lattice==50000)][['scenario','rule','n','changed_k']].to_string(index=False))
if __name__=='__main__':
 for n in ['helm','openllm']:main(n)
