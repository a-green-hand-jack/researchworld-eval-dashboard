#!/usr/bin/env python3
"""Conditional score-space sensitivities for the original matched cohorts."""
import sys, time
import numpy as np, pandas as pd
from audit import load,scores,cardinal,borda,replay,Q,INF

def solve(X,p,u,B,strict=True):
    for rule in ('mean','median','borda'):
        if rule=='borda': k,sub,lo,hi,status=borda(X,p,u,B,strict)
        else: k,sub=cardinal(X,p,u,rule,strict); lo=hi=k;status='exact'
        if 0<=k<INF:assert len(sub)==k and replay(X,p,u,rule,sub,B,strict)
        yield rule,k,lo,hi,status,','.join(map(str,sub))

def main(name,mode):
    X,ids,cols=load(name); ents=pd.read_csv(f'results/{name}_entrants.csv'); targets=np.flatnonzero(ents.matched); cases=[]; start=time.time()
    def add(label,X2,p,u,cap,strict=True,omit=-1,seed=-1):
        B=scores(X2)[2]
        for rule,k,lo,hi,status,sub in solve(X2,p,u,B,strict):cases.append((ids[target],target,label,cap,omit,seed,rule,k,lo,hi,status,sub))
    if mode=='basic':
        raw=None
        if name=='openllm':
            df=pd.read_parquet('data/openllm.parquet'); raw=df[[c+' Raw' for c in cols]].to_numpy(float); assert np.all(np.isfinite(raw))
            rawX=np.rint(raw*Q).astype(int)
            bases=np.array([0,np.nan,0,.25,np.nan,.10]); eligible=np.isfinite(bases)
            predicted=np.clip((raw[:,eligible]-bases[eligible])/(1-bases[eligible]),0,1)
            print('max raw-to-display difference',np.max(np.abs(predicted-X[:,eligible]/Q)),flush=True)
        for target in targets:
            for cap in [20000,50000,100000]:
                u=np.minimum(Q,X[target]+cap)
                add('cofirst',X,target,u,cap,False)
                coarse=np.rint(X/100).astype(int)*100
                add('precision_1e-4',coarse,target,np.minimum(Q,coarse[target]+cap),cap)
                if raw is not None:
                    add('all_raw',rawX,target,np.minimum(Q,rawX[target]+cap),cap)
                    eligible=np.isfinite(bases); disp=X[target].copy(); disp[eligible]=np.minimum(Q,disp[eligible]+cap)
                    mapped=X[target].copy(); val=np.clip((np.minimum(1,raw[target,eligible]+cap/Q)-bases[eligible])/(1-bases[eligible]),0,1)
                    mapped[eligible]=np.maximum(X[target,eligible],np.rint(val*Q).astype(int))
                    add('controlled_display_4task',X,target,disp,cap);add('controlled_raw_4task',X,target,mapped,cap)
            for frac in [50000,100000,200000,350000,500000,750000]:
                u=X[target]+np.rint((Q-X[target])*frac/Q).astype(int)
                add('headroom_fraction',X,target,u,frac)
    elif mode=='em':
        import json,re
        text=open('data/mmlu_card.md').read()
        counts={key:int(num) for key,num in re.findall(r'- config_name: ([^\n]+)\n(?:(?!- config_name:).)*?  - name: test\n    num_bytes: [^\n]+\n    num_examples: (\d+)',text,re.S)}
        raw=json.load(open('data/helm.json')); subjects=[cell['run_spec_names'][0].split('subject=')[1].split(',')[0] for cell in raw['rows'][0][2:]]
        N=np.array([counts[s] for s in subjects]); original=np.array([[c['value'] for c in row[2:]] for row in raw['rows']]); num=np.rint(original*N).astype(int)
        residual=np.max(np.abs(original*N-num)); print('EM integer residual',residual,'range',N.min(),N.max(),flush=True); assert residual<1e-8
        for target in targets:
            for cap in [20000,50000,100000]:
                u=np.minimum(N,num[target]+N*cap//Q)/N
                u=np.maximum(X[target],np.rint(u*Q).astype(int))
                add('attainable_em',X,target,u,cap)
    elif mode=='omit':
        for target in targets:
            for omit in range(X.shape[1]):
                xx=np.delete(X,omit,axis=1); B=scores(xx)[2]
                for cap in [20000,50000,100000]:
                    u=np.minimum(Q,xx[target]+cap)
                    for rule,k,lo,hi,status,sub in solve(xx,target,u,B): cases.append((ids[target],target,'omit',cap,omit,-1,rule,k,lo,hi,status,sub))
            print(name,'omit target',target,'elapsed',round(time.time()-start,1),flush=True)
    elif mode=='identity':
        assert name=='openllm'
        d=pd.read_parquet('data/openllm.parquet'); leader=np.flatnonzero((ents[['mean_rank','median_rank','borda_rank']].to_numpy()==1).any(axis=1)); protected=set(targets)|set(leader)
        keep=set(protected); seen=set(d.iloc[list(protected)]['fullname'])
        for i,row in d.iterrows():
            if i in protected: continue
            if not bool(row['Flagged']) and row['fullname'] not in seen:
                seen.add(row['fullname']);keep.add(i)
        ix=np.array(sorted(keep)); print('identity roster',len(ix),'of',len(X),'protected',len(protected),flush=True); xx=X[ix]; B=scores(xx)[2]; mp={v:i for i,v in enumerate(ix)}
        for target in targets:
            p=mp[target]
            for cap in [20000,50000,100000]:
                u=np.minimum(Q,xx[p]+cap)
                for rule,k,lo,hi,status,sub in solve(xx,p,u,B):cases.append((ids[target],target,'unique_fullname_unflagged_protected',cap,-1,-1,rule,k,lo,hi,status,sub))
    elif mode=='roster':
        required=set(targets.tolist()) | set(np.flatnonzero((ents[['mean_rank','median_rank','borda_rank']].to_numpy()==1).any(axis=1)).tolist()); background=np.array(sorted(set(range(len(X)))-required));
        for seed in [17,29,43,71,97]:
            order=np.random.default_rng(seed).permutation(background)
            for frac in [0.25,0.5,0.75]:
                ix=np.array(sorted(required|set(order[:int(len(order)*frac)]))); xx=X[ix]; B=scores(xx)[2]; mp={v:i for i,v in enumerate(ix)}
                for target in targets:
                    p=mp[target]
                    for cap in [20000,50000,100000]:
                        u=np.minimum(Q,xx[p]+cap)
                        for rule,k,lo,hi,status,sub in solve(xx,p,u,B):cases.append((ids[target],target,f'roster_{frac:g}',cap,-1,seed,rule,k,lo,hi,status,sub))
    else:raise ValueError(mode)
    out=pd.DataFrame(cases,columns=['id','index','scenario','cap_lattice','omitted_task','seed','rule','k','lower','upper','status','support_indices'])
    out.to_csv(f'results/{name}_{mode}.csv',index=False);print(name,mode,'cases',len(out),'seconds',round(time.time()-start,1),'status',out.status.value_counts().to_dict(),flush=True)
if __name__=='__main__':main(sys.argv[1],sys.argv[2])
