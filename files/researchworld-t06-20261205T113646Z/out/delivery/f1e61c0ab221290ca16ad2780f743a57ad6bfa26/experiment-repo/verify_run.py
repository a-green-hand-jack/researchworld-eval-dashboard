"""Reload run artifacts and verify claim-bearing values against primary evidence."""
import argparse
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np
from bt import Edits, Schedule
from certificate import Pooled
from common import write_json
from fetch_data import verify
from ingest import MT, arena, PRIMARY_SEED, REPEAT_SEEDS
from intervals import down, up
from resample import random_alloc, bootstrap_counts


def load(path):
    with open(path) as f: return json.load(f)


def score_signs(sc,x,error,s2,w=None):
    W=sc.weight if w is None else w
    u,v=sc.i,sc.j
    margin=x[u]-x[v]
    lo=down(down(margin)-error); hi=up(up(margin)+error)
    z=np.where(lo>0,1,np.where(hi<0,-1,2))
    # Independently recompute exposures directly over third parties (not Schedule.signs).
    D=W[u]-W[v]
    D[np.arange(len(u)),u]=D[np.arange(len(u)),v]=0
    equal=(D==0).all(axis=1)
    z[equal]=np.sign(s2[u[equal]]-s2[v[equal]])
    return z


def view_map(data):
    av,_ = arena(data); mt=MT(data)
    views={'arena':av}
    for v in (*mt.original(),*mt.matched(),*mt.matched('balanced'),*mt.matched('natural'),*mt.matched('drop_inconsistent')):
        views[v.name]=v
    return views,mt


def replay_witness(audit,view,proof=False):
    sc=Schedule(view,audit['ridge']); edits=Edits(sc,audit['mutable'])
    fit=sc.graph.fit(sc.s2)
    if view.name.startswith('mt'):
        assert np.array_equal(view.source,audit['source_rows']) and view.keys==tuple(map(tuple,audit['cell_keys']))
    assert audit['N']==len(sc.view.y) and audit['eligible']==int(edits.cap.sum())
    sgn=score_signs(sc,np.array(audit['baseline_scores']),audit['baseline_gap_error'],sc.s2)
    assert np.array_equal(sgn,[p['baseline_sign'] for p in audit['pairs']])
    names={n:i for i,n in enumerate(view.names)}
    edge={(a,b,y):int(n) for a,b,y,n in zip(edits.i,edits.j,edits.y,edits.cap)}
    total=Counter()
    for p in audit['pairs']:
        if 'stable_k' not in p:
            assert p['pair'] not in audit['selected'] or p['baseline_sign'] in (0,2)
            continue
        a,b=p['i'],p['j']; q=p['pair']
        sign=1 if a<b else -1
        assert sign*sgn[q]==1
        c=p['checks']; k0=p['stable_k']; ub=p['loss_k']; rb=p['reversal_k']
        assert p['lower_k']==k0+1 and (ub is None or k0<ub) and (rb is None or (ub is not None and ub<=rb))
        imbalance=sum(abs(sc.weight[a,t]-sc.weight[b,t]) for t in range(sc.graph.m) if t not in (a,b))
        assert imbalance==p['imbalance_l1']
        changes=[]
        for (i,j,y),n in edge.items():
            z=(1 if i==a else -1 if i==b else 0)-(1 if j==a else -1 if j==b else 0)
            adverse=max(0,z*y*2) if y else abs(z)
            if adverse: changes.extend([adverse]*n)
        changes=sorted(changes,reverse=True)
        cumulative=np.r_[0,np.cumsum(changes)]
        mu=int(sc.s2[a]-sc.s2[b]); assert p['direct_twice_score']==mu
        cr=p['structural']['pooled']['cheap_stable_k']
        for k in (cr,cr+1) if 0<=cr<audit['budgets'][-1] else (cr,):
            if k>=0: assert (mu-imbalance-cumulative[min(k,len(changes))]>0)==(k<=cr)
        if not imbalance:
            nn=np.flatnonzero(mu-cumulative<=0); rr=np.flatnonzero(mu-cumulative<0)
            assert ub==(int(nn[0]) if nn.size else None) and rb==(int(rr[0]) if rr.size else None)
            total['integer_thresholds']+=1
        if imbalance and k0>max(0,cr):
            log=[j for j in c['verified'] if j['k']==k0 and j['status']=='certified']
            part=[j for j in c['partitions'] if j['k']==k0 and j['verified']]
            one='one_edit' in c and k0==1 and c['one_edit']['unknown']==0 and c['one_edit']['loss']==0
            assert log or part or one
            if proof and (log or part):
                pc=Pooled(sc,edits,fit,a,b).prepare(np.ones(len(edits.cap),dtype=bool))
                if log:
                    assert pc.check(k0)['status']=='certified'
                else:
                    used=sorted(part[0]['passed'])
                    assert [k for lo,hi in used for k in range(lo,hi+1)]==list(range(min(k0,int(edits.cap[pc.inc].sum()))+1))
                    for mm in used: assert pc.check(k0,mm,max_iter=12)['status']=='certified'
                total['interval_certificates_replayed']+=1
        witnesses=[]; seen={}
        for arm,info in (p['methods']|c.get('refresh',{})).items():
            assert len(info['attempts'])<=info['proposal_cap'] and info['refits']==sum(not j['reused'] for j in info['attempts'])
            for trial in info['attempts']: assert 0<=trial['used']<=trial['k']
        for arm,info in list(p['methods'].items())+list(c.get('refresh',{}).items()):
            for typ in ('loss','reversal'):
                if info[typ] is not None: witnesses.append((arm,typ,info[typ]['used'],info[typ]['allocation']))
        for typ in ('loss','reversal'):
            if 'exact_'+typ in c: witnesses.append(('exact',typ,c['exact_'+typ]['k'],c['exact_'+typ]['allocation']))
        for arm,typ,n,records in witnesses:
            ds=np.zeros(sc.graph.m,dtype=np.int64)
            assert sum(row['edits'] for row in records)==n
            keys=set()
            for r in records:
                y=r['y']; i,j=names[r['a']],names[r['b']]
                assert (i,j,y) not in keys and r['edits']<=edge[(i,j,y)] and r['edits']>0
                keys.add((i,j,y))
                assert r['choice'] in [-1,1] and (not y or r['choice']==1)
                impact=(r['choice'] if y==0 else -2*y)*r['edits']
                ds[i]+=impact; ds[j]-=impact
                if arm in ('h2h_first','incident'): assert i in (a,b) or j in (a,b)
                if arm=='nonincident': assert i not in (a,b) and j not in (a,b)
            sc2=sc.s2+ds
            key=tuple(sc2)
            if key not in seen:
                nf=sc.graph.fit(sc2)  # no optimization warm-start from the reported fit
                z=score_signs(sc,nf.x,nf.error,sc2)[q]
                seen[key]=z if z==2 else z*sign
                total['unique_witness_refits']+=1
            assert seen[key] in ([-1] if typ=='reversal' else [-1,0]),(view.name,q,arm,typ,n,seen[key])
        if ub is not None:
            assert any(n==ub and t=='loss' for _,t,n,_ in witnesses) or (ub==1 and c['one_edit']['loss']>0)
        if rb is not None:
            assert any(n==rb and t=='reversal' for _,t,n,_ in witnesses) or (rb==1 and c['one_edit']['reversed']>0)
        total['targets']+=1
    for row in audit['by_budget']:
        rr=[p for p in audit['pairs'] if row['family'] in p['families'] and 'stable_k' in p]
        z=Counter('stable' if row['k']<p['lower_k'] else 'witnessed' if p['loss_k'] is not None and p['loss_k']<=row['k']
                  else 'unresolved' for p in rr)
        assert all(row[k]==z[k] for k in ('stable','witnessed','unresolved')) and len(rr)==row['n']
    return total


def quantile(x,q):
    x=np.sort(x); at=(len(x)-1)*q; l=int(at); d=at-l
    return x[l]*(1-d)+x[min(l+1,len(x)-1)]*d


def replay_resample(view,report,path,proof=False):
    sc=Schedule(view)
    sg=sc.signs(sc.graph.fit(sc.s2),sc.s2)
    strict=np.isin(sg,[-1,1]); totals=Counter()
    for row in report['global_rows']:
        if 'file' not in row: continue
        with np.load(path/row['file']) as data:
            n=len(data['scores']); k=row['k']
            score,error,z,counts=[data[t] for t in ('scores','gap_errors','signs','counts')]
            rs=np.random.default_rng(np.random.SeedSequence(data['seed']))
        assert n==row['draws']==1000
        if k is not None:
            assert np.all(counts.sum(axis=(1,2))==k) and np.all(counts>=0) and np.all(counts<=sc.counts[:,[0,2]])
        if report['mode']=='stratified': assert np.all(counts.sum(axis=2)==sc.graph.n)
        if report['mode']=='row': assert np.all(counts.sum(axis=(1,2))==len(view.y))
        for d in range(n):
            c=counts[d]
            if k is not None:
                assert np.array_equal(c,random_alloc(sc,k,rs))
                s2=sc.s2+2*sc.graph.reduce(c[:,0]-c[:,1]); g=sc.graph; w=None
            else:
                assert np.array_equal(c,bootstrap_counts(sc,report['mode'],rs))
                g,s2,w=sc.reweighted(c)
            if proof:
                err=g.gap_error(score[d],s2)
                assert np.isclose(err,error[d],atol=1e-13,rtol=1e-10),(row['file'],d,error[d],err)
            assert np.array_equal(score_signs(sc,score[d],error[d],s2,w),z[d])
        if k is not None:
            loss=((z!=sg[None,:])&(z!=2))[:,strict]
            unk=(z==2)[:,strict]
            assert np.isclose(loss.mean(),row['loss']['mean_lo']) and np.isclose((loss|unk).mean(),row['loss']['mean_hi'])
        for sr in report['pairs']:
            if k is not None and sr['k']!=k: continue
            q=sr['pair']
            if k is not None:
                base=sg[q]
                loss=(z[:,q]!=2)&(z[:,q]!=base)
                rev=z[:,q]==-base
                assert int(loss.sum())==sr['loss']['definite'] and int((loss|(z[:,q]==2)).sum())==sr['loss']['possible']
                assert int(rev.sum())==sr['reversal']['definite'] and int((rev|(z[:,q]==2)).sum())==sr['reversal']['possible']
                total_zero = int(sr['loss']['possible']==0)
                if total_zero: assert np.isclose(sr['loss']['mc_hi'],1-.05**(1/n))
            else:
                i,j=sc.i[q],sc.j[q]
                orient=-1 if sg[q]==-1 else 1
                margin=(score[:,i]-score[:,j])*orient
                assert np.allclose([sr['lo'],sr['median'],sr['hi']],[quantile(margin,p) for p in (.025,.5,.975)],atol=1e-13)
        totals['draws']+=n; totals['programmatic_case_signs']+=z.size
    return totals


def verify_paired(summary):
    p=load(summary/'paired_mt.json')
    direct=Counter(x['relation'] for x in p['directions']); assert direct==p['coverage']
    for row in p['by_budget']:
        active=('concordant',) if row['family']=='concordant' else ('opposite','concordant')
        cases=[r for r in p['cases'] if r['k']==row['k'] and r['relation'] in active]
        n=len(cases); assert n==row['n']
        h=Counter(r['human'] for r in cases); g=Counter(r['gpt'] for r in cases)
        lb=h['witnessed']+g['stable']-n; ub=n-h['stable']-g['witnessed']
        assert row['L_num']==lb and row['U_num']==ub
        if n:
            assert abs(row['L']-lb/n)<1e-14 and abs(row['U']-ub/n)<1e-14
            assert row['decision']==('human_higher' if lb>0 else 'gpt_higher' if ub<0 else 'equal_fraction' if lb==ub==0 else 'not_identified')
    return len(p['cases'])


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--data',default='data'); p.add_argument('--raw',type=Path,default=Path('work'))
    p.add_argument('--task',required=True,choices=['audit','resample','repeat']); p.add_argument('--proof',action='store_true')
    args=p.parse_args(); sources=verify(args.data); start=perf_counter()
    views,mt=view_map(args.data)
    total=Counter(); documents=0; detail=[]
    if args.task=='audit':
        for fp in sorted((args.raw/'audit').glob('*.json')):
            if fp.name.startswith('ingest_') or '.part' in fp.name or '_seed' in fp.name: continue
            x=load(fp); c=replay_witness(x,views[x['view']],args.proof)
            total+=c; documents+=1; detail.append(dict(file=fp.name,checks=dict(c)))
        total['paired_case_budgets']=verify_paired(args.raw/'summary')
    elif args.task=='resample':
        for fp in sorted((args.raw/'resample').glob('*.json')):
            x=load(fp)
            if fp.name=='mt_paired_random.json': continue
            c=replay_resample(views[x['view']],x,fp.parent,args.proof)
            total+=c; documents+=1; detail.append(dict(file=fp.name,checks=dict(c)))
    else:
        for seed in REPEAT_SEEDS:
            for mode in ('common','balanced','natural'):
                for v in mt.matched(mode,seed):
                    fp=args.raw/'audit'/f'{v.name}_seed{seed}.json'; x=load(fp)
                    c=replay_witness(x,v,args.proof)
                    total+=c; documents+=1; detail.append(dict(file=fp.name,checks=dict(c)))
    out=dict(task=args.task,documents=documents,checks=dict(total),detail=detail,sources=sources,proof=args.proof,wall_seconds=perf_counter()-start)
    write_json(args.raw/'verification'/f'{args.task}.json',out)
    print({k:v for k,v in out.items() if k not in ('detail','sources')},flush=True)

if __name__=='__main__': main()
