"""Independent recipient audit; no imports of study code. Usage: PAPER CACHE OUTPUT."""
from collections import Counter
import csv
from decimal import Decimal
from fractions import Fraction
from itertools import combinations, product
import json
from math import comb, log, sqrt
from pathlib import Path
import sys

import numpy as np
import pyarrow.parquet as pq
from scipy.stats import rankdata

PAPER, CACHE, OUT = map(Path, sys.argv[1:]); OUT.mkdir(parents=True, exist_ok=True)
CAPS = (0, 1, 2, 5, 10, 20, 40, 100)
LIMITED = (1, 2, 5, 10, 20)
RULES = ('mean', 'median', 'borda')
S = 10**12
FAMILIES = ('IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO')


def inputs(board, deletion=None):
    if board == 'ollv2':
        rows = pq.read_table(CACHE/'oll.parquet').to_pylist()
        assert len(rows) == 4576 and sum(r['Flagged'] for r in rows) == 1
        rows = [(r['eval_name'], [Fraction(r[t])/100 for t in FAMILIES if t != deletion],
                 Fraction(r['Average ⬆️'])/100) for r in rows if not r['Flagged']]
    else:
        t = json.loads((CACHE/'helm.json').read_text(), parse_float=Decimal)
        assert len(t['header']) == 59
        rows = [(r[0]['value'], [Fraction(c['value']) for c in r[2:]], Fraction(r[1]['value'])) for r in t['rows']]
    rows.sort(key=lambda r: r[0]); ids = [r[0] for r in rows]
    assert len(set(ids)) == len(ids) == {'helm113':79, 'ollv2':4575}[board]
    assert all(0 <= e <= 1 for _,v,_ in rows for e in v)
    if deletion is None:
        assert max(abs(sum(v)/len(v)-a) for _,v,a in rows) < Fraction(1,10**14)
    return ids, np.array([[round(e*S) for e in r[1]] for r in rows], dtype=np.int64)


def med2(x):
    d = x.shape[-1]; sort = np.sort(x, axis=-1)
    return sort[..., (d-1)//2] + sort[...,d//2]


def points(x):
    return (2*rankdata(x, axis=0)-2).astype('int64').sum(axis=1)


def baselines(x):
    v = np.stack((x.sum(axis=1), med2(x), points(x)), axis=1)
    leader = np.sort(v,axis=0)[-2:]; H = np.where(v == leader[1], leader[0], leader[1]);
    rank = np.stack([rankdata(-v[:,j],method='min') for j in range(3)],axis=1).astype(int)
    return v,H,rank,v>H


def maximal_cardinal(x,u):
    n,d = x.shape
    if d <= 6:  # Directly evaluate every saturated vector.
        mask = np.array(list(product((False,True),repeat=d)))
        z = np.where(mask[None,:,:],u[:,None,:],x[:,None,:]); sizes = mask.sum(axis=1)
        v = np.stack((z.sum(axis=-1),med2(z)),axis=-1)
        return np.stack([v[:,sizes<=k].max(axis=1) for k in range(d+1)],axis=1)
    assert d % 2
    best = np.zeros((n,d+1,2),dtype=np.int64)
    best[:, :, 0] = x.sum(axis=1)[:,None]+np.pad(np.sort(u-x,axis=1)[:,::-1].cumsum(axis=1),((0,0),(1,0)))
    for i in range(n):
        for q in np.unique(np.r_[x[i],u[i]]):
            p=max(0,d//2+1-int(np.sum(x[i]>=q)))
            if (u[i]>=q).sum() >= d//2+1:
                best[i,p:,1] = 2*q  # ascending thresholds: replace with best feasible
    return best


def calc(board, deletion=None):
    ids,x = inputs(board,deletion); n,d=x.shape
    v,H,rank,sole = baselines(x)
    U = {c:np.minimum(S,x+c*(S//100)) for c in CAPS}
    maxima = {c:maximal_cardinal(x,U[c]) for c in CAPS}
    return ids,x,v,H,rank,sole,U,maxima


def counts(pred):
    return tuple(int((pred[:,1]*1+pred[:,0]*2==k).sum()) for k in (1,2,3,0))


def table(board,name,scenario='primary'):
    return pq.read_table(PAPER/f'analysis/results/{scenario}/{board}/{name}.parquet').to_pylist()


def dist_for_helm(x,u,H,k):
    vals=[]
    for r,up,g in zip(x,u,H):
        p=max(0,len(r)//2+1-np.sum(2*r>g)); a=np.sum((2*r<=g)&(2*up>g))
        vals.append(sum(comb(a,j)*comb(len(r)-a,k-j) for j in range(max(p,k-len(r)+a),min(a,k)+1)))
    return Fraction(sum(vals),comb(x.shape[1],k)*len(x))


out={}; decisions=[]; expect=[]; score=[]
for board in ('helm113','ollv2'):
    ids,x,v,H,rank,sole,U,maxima=calc(board); n,d=x.shape
    positions={t:i for i,t in enumerate(ids)}
    common=~sole[:,:2].any(axis=1); all_three=~sole.any(axis=1)
    ks=(1,6,15,29) if d == 57 else (1,2,3)
    top=common & (rank[:,0] <= np.sort(rank[common,0])[(sum(common)+9)//10-1]);
    target=table(board,'targets'); assert len({r['target'] for r in target}) == len(target) == n
    for r in target:
        i=positions[r['target']]
        assert [r['cardinal_pair'],r['joint_three_rule'],r['native_mean_top_decile']]==[common[i],all_three[i],top[i]]
        assert [r[f'{a}_rival'] for a in RULES] == list(H[i])
    tuples={}; rows=table(board,'cases')
    for r in rows:
        key=(r['target'],r['dose'],r['rule']); assert key not in tuples; tuples[key]=r
    assert set(tuples)==set(product(ids,CAPS,RULES))
    # Check every cardinal burden, on the full scoring roster.
    K={}
    for c,A in maxima.items():
        for j,rule in enumerate(RULES[:2]):
            avail=A[:,:,j]>H[:,j,None]
            kk=np.where(avail.any(axis=1),avail.argmax(axis=1),d+1)
            assert [tuples[t,c,rule]['k'] for t in ids] == [None if q==d+1 else q for q in kk]
            K[c,rule]=kk
    # Validate every HELM Borda witness and all-rival lower bound; OLL check a
    # deterministic sample of targets (stride 101, plus last/sole-rule leaders).
    checked=0
    B=v[:,2]; idx=set(range(0,n,101)) | {n-1} | set(np.flatnonzero(sole.any(axis=1)))
    for i in (range(n) if board=='helm113' else sorted(idx)):
        others = np.arange(n)!=i; rivals=x[others]
        old=(x[i]>rivals).astype('int64') + (x[i]>=rivals)
        for c,u in U.items():
            new=(u[i]>rivals).astype('int64') + (u[i]>=rivals)
            dif=new-old; base=B[i]-B[others]; coef=dif.sum(axis=0)+dif
            row=tuples[ids[i],c,'borda']; k=row['k']
            active=[j for j in range(d) if row['support_mask'] & (1<<j)]
            y=x.copy(); y[i,active]=u[i,active]
            b=points(y); margin=int(b[i]-b[others].max());
            assert margin==row['margin']==int((base+coef[:,active].sum(axis=1)).min())
            if k is None:
                assert margin<=0 and (base+coef.sum(axis=1)).min()==margin
            else:
                assert margin>0 and len(active)==k and np.all(y[i,active]>x[i,active])
                if k:
                    assert (base+np.sort(coef,axis=1)[:,::-1][:,:k-1].sum(axis=1)).min()<=0
            checked+=1
    o=out[board]={}; o['certified_cardinal_keys']=len(ids)*len(CAPS)*2; o['borda_independently_checked_target_caps']=checked
    o['n_pair']=int(sum(common)); o['n_three']=int(sum(all_three)); o['cells']={}; o['crossed']=dict(); o['full_support']={}
    plus=np.zeros(n,bool); minus=plus.copy(); crossed={}
    for c in CAPS:
        A=maxima[c]; reach=A>H[:,None,:2]
        o['full_support'][c]=[int(sum(reach[all_three,-1,j])) for j in range(2)]+[sum(tuples[t,c,'borda']['k'] is not None for t,eligible in zip(ids,all_three) if eligible)]
        for k in (ks if c in LIMITED else ()):
            pred=reach[:,k]; o['cells'][f'{c}:{k}']=counts(pred[common]);
            med=pred[:,1] & ~pred[:,0]; mean=pred[:,0] & ~pred[:,1]; plus|=med; minus|=mean
            gaps=(H[:,:2]-v[:,:2])*[2,d]; gain=(A[:,k]-v[:,:2])*[2,d]
            for i in np.flatnonzero(common & (med|mean)):
                mw=bool(gain[i,0]>gaps[i,1]); hw=bool(gain[i,1]>gaps[i,0]); direction='median_only' if med[i] else 'mean_only'
                label = ('both_crossed_win' if hw else 'both_crossed_lose') if mw==hw else ('gain_preserves' if mw == bool(mean[i]) else 'gap_suffices')
                crossed[ids[i],c,k]=(direction,label,*gaps[i],*gain[i],mw,hw)
            cell=f'{board}:{c}:{k}'; expect.append(dict(cell=cell,methods=list(RULES[:2]),cases=[ids[i] for i in np.flatnonzero(common)]))
            for j,rule in enumerate(RULES[:2]):
                m=A[:,k,j]-H[:,j]; truth=m[common]>0; C=int(sum(truth)); N=int(sum(common))
                score.extend(dict(cell=cell,method=rule,metric=metric,numerator=num,denominator=den)
                             for metric,num,den in [('joint_false',0,N),('null_rejection',0,N-C),('false_given_reject',0,C),('sensitivity',C,C)])
                decisions.extend((ids[i],cell,rule,int(m[i]),int(K[c,rule][i]<=k)) for i in np.flatnonzero(common))
    archived={(r['target'],r['dose'],r['breadth']):(r['actual'],r['pattern'],r['mean_gap'],r['median_gap'],r['mean_gain'],r['median_gain'],r['mean_wins_median_gap'],r['median_wins_mean_gap']) for r in table(board,'crossed_gap')}
    assert archived == crossed
    cats=('gain_preserves','gap_suffices','both_crossed_win','both_crossed_lose')
    for direction in ('median_only','mean_only'):
        o['crossed'][direction]=[[sum(r[0:2]==(direction,c) for r in crossed.values()),len({key[0] for key,r in crossed.items() if r[0:2]==(direction,c)})] for c in cats]
    o['union']=[int(sum(s & common)) for s in [plus,minus,plus & minus]]
    o['near_union']=[int(sum(top)),*[int(sum(s & top)) for s in [plus,minus]]]
    for c in (10,20):
        a,b=K[c,'mean'],K[c,'median']; good=common & (a<=d)&(b<=d)
        o[f'magnitude_c{c}']=[int(good.sum()),float(np.median(b[good]-a[good]))]
    c=10;k=(d+3)//4
    o['oracle_at_anchor_three']=[sum(tuples[t,c,r]['k'] is not None and tuples[t,c,r]['k']<=k for t,eligible in zip(ids,all_three) if eligible) for r in RULES]
    ctrl=table(board,'draws','control'); rr=[r for r in ctrl if r['dose']==c and r['breadth']==k];
    z=np.array([[(r['support_mask']>>j)&1 for j in range(d)] for r in rr]); assert np.all(z.sum(axis=1)==k)
    draws=np.array([[r[f'joint_three_rule_{name}_wins'] for name in RULES] for r in rr]);
    meanlevel=Fraction(int(draws[:,0].sum()),len(rr)*int(sum(all_three)))
    assert (draws[:,0]==o['oracle_at_anchor_three'][0]).all()
    g=v[all_three,0]+np.sort(U[c][all_three]-x[all_three],axis=1)[:,:k].sum(axis=1)>H[all_three,0]
    assert int(g.sum()) == o['oracle_at_anchor_three'][0]
    if d==57:
        ml=dist_for_helm(x[all_three],U[c][all_three],H[all_three,1],k)
        a=int(sum(all_three)); se=float(draws[:,2].std(ddof=1)/sqrt(len(rr))/a)*100
        # Reconstruct the range certificate: min of each rival margin over all size-k supports.
        B=v[:,2]; possible=[]
        for i,t in enumerate(ids):
            r=tuples[t,c,'borda'];
            if not all_three[i] or r['k'] is None or r['k']>k: continue
            rivals=x[np.arange(n)!=i]; old=(x[i]>rivals).astype(int)+(x[i]>=rivals)
            dif=(U[c][i]>rivals).astype(int)+(U[c][i]>=rivals)-old
            diff=B[i]-B[np.arange(n)!=i]
            minmargin=(diff+np.sort(dif.sum(axis=0)+dif,axis=1)[:,:k].sum(axis=1)).min()
            if minmargin<=0: possible.append(t)
        o['borda_anchor_mc_pp']=[se,100*len(possible)/a*sqrt(log(40)/(2*len(rr)))];
    else:
        assert {tuple(z0) for z0 in z}=={tuple(int(j in s) for j in range(d)) for s in combinations(range(d),k)}
        vec=np.where(z[None,:,:],U[c][all_three,None,:],x[all_three,None,:]);
        mwin=med2(vec)>H[all_three,1,None]; assert np.array_equal(mwin.sum(axis=0),draws[:,1])
        ml=Fraction(int(mwin.sum()),mwin.size)
    o['uniform_at_anchor_percent']=[float(meanlevel*100),float(ml*100),float(100*draws[:,2].mean()/sum(all_three))]
    if d==6:
        c=20; A=maxima[c]; reach=A>H[:,None,:2]; small=reach[common,3]; large=reach[common,6];
        o['at20_k3']=counts(small); o['at20_k6']=counts(large)
        o['transition']=[[int(((small[:,0]*2+small[:,1]==i)&(large[:,0]*2+large[:,1]==j)).sum()) for j in range(4)] for i in range(4)]
        gaps=(H[common,:2]-v[common,:2])*[2,d]; gain=(A[common,6]-v[common,:2])*[2,d];
        cross=gain>gaps[:,::-1]; discord=large[:,0]^large[:,1]
        assert np.array_equal(cross[discord],large[discord,::-1]);
        o['gains_full_cap']=(gain==c*(S//100)*2*d).sum(axis=0).tolist()
        ids2,_,_,H2,_,s2,_,A2=calc(board,'MMLU-PRO'); assert ids==ids2
        overlap=common & ~s2[:,:2].any(axis=1)
        o['drop_mmlu_pro_c20_k3']=[int(sum(overlap)),counts(reach[overlap,3]),counts(A2[c][overlap,3]>H2[overlap,:2])]

(OUT/'recomputed.json').write_text(json.dumps(out,indent=2)+'\n');
(OUT/'decision-spec.json').write_text(json.dumps(dict(expected=expect,counts=score))+'\n')
with (OUT/'decisions.csv').open('w') as f:
    w=csv.writer(f); w.writerow(['cell','method','case_id','contrast','reject']); w.writerows((c,m,i,x,r) for i,c,m,x,r in decisions)
