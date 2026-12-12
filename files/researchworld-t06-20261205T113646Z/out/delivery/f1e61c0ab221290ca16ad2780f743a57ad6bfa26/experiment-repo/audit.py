"""Budget-bracket audit on fixed signed judgment inventories."""
import argparse
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.linalg import solve
from bt import Schedule, Edits, baseline
from certificate import Pooled, direct_path, exact_min, allocation
from common import integer_budgets, write_json
from ingest import arena, MT, PRIMARY_SEED, REPEAT_SEEDS
from fetch_data import verify

CAP=16


def refit(sc,e,fit,a,b,alloc):
    if np.any(np.abs(alloc)>e.cap) or np.any((alloc<0)&~e.tie):
        raise ValueError('allocation violates signed inventory')
    s2=sc.s2+alloc@e.delta
    new=sc.graph.fit(s2,fit.x)
    band=sc.graph.gap_iv(new,a,b)
    d=sc.weight[a]-sc.weight[b]
    d[a]=d[b]=0
    if not d.any():
        z=int(np.sign(s2[a]-s2[b])); source='integer'
    else:
        z=1 if band.lo>0 else -1 if band.hi<0 else 2; source='residual'
    return new,dict(used=int(np.abs(alloc).sum()),margin=float(new.x[a]-new.x[b]),
                    lo=float(band.lo),hi=float(band.hi),sign=z,sign_check=source,iterations=new.iterations)


def search(sc,e,fit,p,coef,mask,ks,cap=CAP,h2h=None):
    start=perf_counter()
    a,b=p['i'],p['j']
    kmax=ks[-1]
    log=[]; mem={}; visited={}; hit=None; strict_hit=None; prev_fit=fit; prev_s2=sc.s2
    closest=np.inf; unique_fits=0
    def go(k):
        nonlocal unique_fits,hit,strict_hit,prev_fit,prev_s2,closest
        if k in visited: return visited[k]
        alloc=allocation(e,coef,k,mask,h2h)
        tag=alloc.tobytes()
        if tag not in mem:
            f,row=refit(sc,e,fit,a,b,alloc)
            unique_fits+=1; mem[tag]=row
            if abs(row['margin'])<closest:
                prev_fit,prev_s2=f,sc.s2+alloc@e.delta
                closest=abs(row['margin'])
        else:
            row=mem[tag]; f=None
        log.append(dict(k=int(k),**row,reused=f is None))
        visited[k]=row
        if row['sign'] in (-1,0) and (hit is None or row['used']<hit['used']):
            hit=dict(row, allocation=e.serial(alloc))
        if row['sign']==-1 and (strict_hit is None or row['used']<strict_hit['used']):
            strict_hit=dict(row, allocation=e.serial(alloc))
        return row
    if not mask.any():
        return dict(loss=None,reversal=None,seconds=perf_counter()-start,proposal_cap=cap,attempts=[],refits=0),(fit,sc.s2)
    high=go(kmax)
    # Search one nested, ordering-derived prefix; failure at k is not a guarantee.
    if high['sign'] not in (-1,0):
        for k in reversed(ks[1:-1]):
            if len(log)>=cap: break
            if go(k)['sign'] in (-1,0): break
    if hit:
        # Bracket first checked prefix loss (not necessarily monotone over prefixes).
        lo=max([0]+[k for k,row in visited.items() if k<hit['used'] and row['sign'] not in (-1,0)])
        hi=hit['used']
        while hi-lo>1 and len(log)<cap:
            k=(hi+lo)//2; row=go(k)
            if row['sign'] in (-1,0): hi=min(k,row['used'])
            else: lo=k
        if hit['sign']==0 and strict_hit and len(log)<cap:
            lo=hit['used']; hi=strict_hit['used']
            while hi-lo>1 and len(log)<cap:
                k=(hi+lo)//2; row=go(k)
                if row['sign']==-1: hi=min(k,row['used'])
                else: lo=k
    return dict(loss=hit,reversal=strict_hit,seconds=perf_counter()-start,proposal_cap=cap,attempts=log,refits=unique_fits),(prev_fit,prev_s2)


def bracket_search(pc,klo,khi):
    checks=[]
    lo,hi=klo,khi+1
    k=khi
    while k>lo and len(checks)<16:
        row=pc.check(k); checks.append(row)
        if row['status']=='certified': lo=k
        else: hi=k
        if hi-lo<=1: break
        k=(lo+hi)//2
    return lo,checks


def partition(pc,k,max_bands=24):
    attempts=[]
    pending=[(0,min(k,int(pc.edits.cap[pc.mask&pc.inc].sum())))]; passed=[]; failed=[]
    while pending and len(attempts)<max_bands:
        lo,hi=pending.pop()
        x=pc.check(k,[lo,hi],max_iter=12); attempts.append(x)
        if x['status']=='certified': passed.append([lo,hi])
        elif lo<hi:
            mid=(lo+hi)//2
            # Check larger incident concentrations first when looking for the bottleneck.
            pending.extend([(lo,mid),(mid+1,hi)])
        else:
            failed.append([lo,hi])
    return dict(k=k,verified=not pending and not failed,checks=attempts,passed=passed,failed=failed,pending=pending)


def summaries(which,ks,N,eligible,pairs):
    out=[]
    for name in which:
        expected=len({p['canonical_a'] for p in pairs}|{p['canonical_b'] for p in pairs})-1 if name in ('adjacent','leader') else None
        selected=[p for p in pairs if name in p['families']]
        confirmed=[p for p in selected if p.get('stable_k') is not None]
        for k in ks:
            stable=sum(p['stable_k']>=k for p in confirmed)
            witnesses=sum(p['loss_k'] is not None and p['loss_k']<=k for p in confirmed)
            reverse=sum(p['reversal_k'] is not None and p['reversal_k']<=k for p in confirmed)
            assert stable+witnesses<=len(confirmed)
            out.append(dict(family=name,k=k,N=N,eligible=eligible,fraction=k/N,total=len(selected),expected=expected,
                            n=len(confirmed),stable=stable,witnessed=witnesses,reversed=reverse,
                            unresolved=len(confirmed)-stable-witnesses,L=witnesses/len(confirmed) if confirmed else None,
                            U=1-stable/len(confirmed) if confirmed else None))
    return out


def audit_target(sc,e,f,ph,p,ks,detail):
    t0=perf_counter()
    a,b=p['i'],p['j']; maxk=ks[-1]
    pc=Pooled(sc,e,f,a,b)
    mu=int(pc.mu); imbalance=int(np.abs(pc.raw).sum())  # twice crude exposure penalty
    masks=dict(pooled=np.ones(len(e.cap),dtype=bool),full=np.ones(len(e.cap),dtype=bool),
               incident=pc.inc,nonincident=~pc.inc,h2h_first=pc.inc)
    pool_coeff=pc.influence()
    full_coeff=e.delta@(ph[a]-ph[b])*.5
    methods={}; poses={}
    active=list(masks) if detail else ['pooled']
    for name in active:
        coeff=full_coeff if name=='full' else pool_coeff if name!='h2h_first' else np.where(pc.inc,pc.edq*.5,0.)
        methods[name],poses[name]=search(sc,e,f,p,coeff,masks[name],ks,h2h=pc.h2h if name=='h2h_first' else None)
    upper=min((v['loss']['used'] for v in methods.values() if v['loss'] is not None),default=None)
    reverse=min((v['reversal']['used'] for v in methods.values() if v['reversal'] is not None),default=None)
    ev=dict(verified=[],partitions=[])
    structural={}; max_stable={}
    for name in ('pooled','incident','nonincident'):
        path=direct_path(e,pc.edq,masks[name])
        fail=exact_min(path,mu-imbalance)
        cheap=min(maxk,fail-1) if fail is not None else maxk
        cheap=max(-1,cheap)
        structural[name]=dict(cheap_stable_k=cheap,adverse_h2h=int(e.cap[(path[0]==4)&masks[name]].sum()),
                              adverse_other_decisive=int(e.cap[(path[0]==2)&~e.tie&masks[name]].sum()),
                              eligible=int(e.cap[masks[name]].sum()))
        max_stable[name]=max(0,cheap)
        if imbalance==0:
            k_eq=exact_min(path,mu); r_eq=exact_min(path,mu+1)
            structural[name].update(exact_loss=k_eq,exact_reversal=r_eq,invariant=k_eq is None)
            max_stable[name]=maxk if k_eq is None else min(maxk,k_eq-1)
            if name=='pooled':
                upper,reverse=k_eq,r_eq
                for event,k in [('loss',k_eq),('reversal',r_eq)]:
                    if k is not None:
                        al=allocation(e,pc.edq*.5,k,masks[name]); ev['exact_'+event]={'k':k,'allocation':e.serial(al)}
    if imbalance!=0:
        hi=min(maxk,upper-1) if upper else maxk
        if hi>max_stable['pooled']:
            pc.prepare(masks['pooled'])
            max_stable['pooled'],ev['verified']=bracket_search(pc,max_stable['pooled'],hi)
            ev['prep_seconds']=pc.prep_seconds
            # Ordinary floating-point diagnostic only, at the first checked failed or largest proved budget.
            if detail:
                ev['ordinary']=pc.ordinary_check(min(hi,max_stable['pooled']+1))
        # Refinements for the two predeclared Arena cases; only invoked on gaps.
        if detail and sc.view.name=='arena' and p['role'] in (1,5) and hi>max_stable['pooled']:
            for k in sorted({int(hi), int(max_stable['pooled']+1)},reverse=True):
                if k<=max_stable['pooled']: continue
                part=partition(pc,k); ev['partitions'].append(part)
                if part['verified']: max_stable['pooled']=max(max_stable['pooled'],k)
            extra_cap=4
            trial=sorted({max_stable['pooled']+1,hi})
            ev['refresh']={}
            for name in ('pooled','full'):
                cur,at_s2=poses[name]
                if name=='pooled':
                    pf=pc.g.fit((pc.T.T@at_s2).astype(int),(pc.T.T@cur.x)/pc.g.p,check=False)
                    c=pc.influence(pf.x)
                else:
                    ca=cur.x[sc.graph.i]-cur.x[sc.graph.j]
                    iv=solve(sc.graph.hessian(ca),np.eye(sc.graph.m),assume_a='pos')
                    c=e.delta@(iv[a]-iv[b])*.5
                br,_=search(sc,e,f,p,c,masks[name],[0,*trial],cap=extra_cap)
                ev['refresh'][name]=br
                if br['loss']: upper=min(upper,br['loss']['used']) if upper is not None else br['loss']['used']
                if br['reversal']: reverse=min(reverse,br['reversal']['used']) if reverse is not None else br['reversal']['used']
        # Restricted guarantee at a meaningful comparison budget. Use the same pooled certificate.
        if detail and (p['role'] in (1,5) or sc.view.name.startswith('mt')):
            for which in ('incident','nonincident'):
                k=upper if upper is not None and upper<=maxk else min(maxk,max(1,max_stable['pooled']+1))
                hit=methods[which]['loss']
                if not hit or hit['used']>k:
                    if k>max_stable[which]:
                        restricted=Pooled(sc,e,f,a,b).prepare(masks[which]); row=restricted.check(k) if restricted else {'status':'inverse_defect'}
                        ev[which]=row
                        if row['status']=='certified': max_stable[which]=k
    assert upper is None or upper>max_stable['pooled'],(sc.view.name,p['a'],p['b'],upper,max_stable)
    return dict(p,stable_k=max_stable['pooled'],lower_k=max_stable['pooled']+1,loss_k=upper,reversal_k=reverse,
                imbalance_l1=imbalance,imbalance_max=int(np.abs(pc.raw).max()),h2h=int(sc.weight[a,b]),
                direct_twice_score=mu,pooled_reference_margin=float(.5*mu-pc.d@(1/(1+np.exp(-(pc.g.A@pc.f.x)))-.5)),
                structural=structural,restricted_stable=max_stable,checks=ev,methods=methods,
                wall_seconds=perf_counter()-t0)


def enumerate_one(sc,e,f,pairs):
    t0=perf_counter()
    triggers=[p['pair'] for p in pairs if p.get('stable_k')==0 and p.get('loss_k')!=1]
    if not triggers: return dict(status='not_needed',targets=[],wall_seconds=perf_counter()-t0)
    targets=[p for p in pairs if 'stable_k' in p]
    ids=np.array([p['pair'] for p in targets]); aa=np.array([p['i'] for p in targets]); bb=np.array([p['j'] for p in targets]);
    rows=[]; sign=np.empty((len(e.cap),len(ids)),dtype=np.int8)
    for t in range(len(e.cap)):
        s2=sc.s2+e.delta[t]
        nf=sc.graph.fit(s2,f.x)
        z=sc.signs(nf,s2)[ids]
        z=np.where((z==2)|(aa<bb),z,-z)
        sign[t]=z
        rows.append(dict(a=int(e.i[t]),b=int(e.j[t]),y=int(e.y[t]),cap=int(e.cap[t]),
                         error=nf.error,scores=nf.x,signs=z,iterations=nf.iterations))
    for l,p in enumerate(targets):
        if np.all(sign[:,l]==1):
            p.update(stable_k=max(1,p['stable_k']),lower_k=max(2,p['lower_k']))
        if np.any(np.isin(sign[:,l],[-1,0])):
            p['loss_k']=1
            if np.any(sign[:,l]==-1): p['reversal_k']=1
        p['checks']['one_edit']={'positive':int((sign[:,l]==1).sum()),'unknown':int((sign[:,l]==2).sum()),
                                  'loss':int(np.isin(sign[:,l],[-1,0]).sum()),'reversed':int((sign[:,l]==-1).sum())}
    return dict(status='ran',triggers=triggers,targets=ids,records=rows,groups=len(e.cap),wall_seconds=perf_counter()-t0)


def run(view,root,lam=.1,mutable=False,detail=True,keep_ids=None,tag=None,passes=1,part=0):
    clock=perf_counter()
    sc=Schedule(view,lam); e=Edits(sc,mutable)
    f=sc.graph.fit(sc.s2); ps,r=baseline(sc,f)
    ph=solve(sc.graph.hessian(f.x[sc.graph.i]-f.x[sc.graph.j]),np.eye(sc.graph.m),assume_a='pos')
    ks=integer_budgets(len(view.y))
    eligible=int(e.cap.sum())
    selected=[p['pair'] for p in ps if p['families']] if keep_ids is None else list(keep_ids)
    selected=sorted(selected)[part::passes]
    for idx in selected:
        p=ps[idx]
        if p['baseline_sign'] in (-1,1): ps[idx]=audit_target(sc,e,f,ph,p,ks,detail)
    report=dict(view=view.name,tag=tag,seed=view.seed,ridge=lam,mutable=mutable,N=len(view.y),eligible=eligible,
                view_ledger=view.ledger(),ranks=r,baseline_scores=f.x,baseline_gap_error=f.error,
                pairs=ps,budgets=ks,selected=selected,wall_seconds=perf_counter()-clock,part=part,parts=passes,
                source_rows=view.source if view.name.startswith('mt') else None,cell_keys=view.keys if view.name.startswith('mt') else None)
    if passes==1: finish(report,sc,e,f,root)
    else: write_json(root/f'{view.name}.part{part}.json',report)
    print(view.name,tag,view.seed,len(selected),f'{perf_counter()-clock:.2f}s',flush=True)
    return report


def finish(report,sc,e,f,root):
    if sc.view.name=='arena' and report['tag'] is None:
        report['one_edit']=enumerate_one(sc,e,f,report['pairs'])
    which=('adjacent','leader','union') if sc.view.name=='arena' else ('all',)
    report['by_budget']=summaries(which,report['budgets'],report['N'],report['eligible'],report['pairs'])
    name=sc.view.name+('' if report['tag'] is None else '_'+report['tag'])
    return write_json(root/f'{name}.json',report)


def combine_arena(view,root,passes):
    import json
    docs=[json.loads((root/f'arena.part{p}.json').read_text()) for p in range(passes)]
    assert len(docs)==docs[0]['parts']
    d=docs[0]; sc=Schedule(view); f=sc.graph.fit(sc.s2); ed=Edits(sc)
    all_ids=[]
    for doc in docs:
        for i in doc['selected']:
            d['pairs'][i]=doc['pairs'][i]
        all_ids.extend(doc['selected'])
    assert len(all_ids)==len(set(all_ids))==sum(bool(p['families']) for p in d['pairs'])
    d.update(selected=sorted(all_ids),part=None,wall_seconds=sum(x['wall_seconds'] for x in docs))
    print(finish(d,sc,ed,f,root))


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--data',default='data'); p.add_argument('--out',type=Path,default=Path('work/audit'))
    p.add_argument('--task',required=True,choices=['arena','merge-arena','mt-core','mt-repeat','arena-rules','mt-rules'])
    p.add_argument('--parts',type=int,default=1); p.add_argument('--part',type=int,default=0)
    args=p.parse_args(); verify(args.data)
    out=args.out
    if args.task in ('arena','merge-arena','arena-rules'):
        a,ledger=arena(args.data)
        write_json(out/'ingest_arena.json',ledger)
        if args.task=='arena': run(a,out,passes=args.parts,part=args.part)
        elif args.task=='merge-arena': combine_arena(a,out,args.parts)
        else:
            s=Schedule(a); ps,_=baseline(s,s.graph.fit(s.s2))
            keep=[p['pair'] for p in ps if p['role'] in (1,2,3,4,5)]
            for tag,lam,mutable in [('ridge001',.01,False),('ridge1',1.,False),('mutable_ties',.1,True)]:
                run(a,out,lam,mutable,False,keep,tag)
    else:
        m=MT(args.data)
        if args.task=='mt-core':
            write_json(out/'ingest_mt.json',m.ledger)
            for v in (*m.matched(),*m.original(),*m.matched('balanced'),*m.matched('natural')): run(v,out)
        elif args.task=='mt-repeat':
            for seed in REPEAT_SEEDS[args.part::args.parts]:
                for scheme in ('common','balanced','natural'):
                    for v in m.matched(scheme,seed): run(v,out,detail=False,tag=f'seed{seed}')
        else:
            for tag,lam,mutable in [('ridge001',.01,False),('ridge1',1.,False),('mutable_ties',.1,True)]:
                for v in m.matched(): run(v,out,lam,mutable,False,tag=tag)
            for v in m.matched('drop_inconsistent'): run(v,out,detail=False)


if __name__=='__main__': main()
