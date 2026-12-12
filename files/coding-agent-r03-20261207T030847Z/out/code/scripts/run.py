"""Freeze roles, launch/recover split shards, reduce exact paired keys."""
import argparse
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import resource
import time
import numpy as np
import pandas as pd
from methods import *

DATA=Path('data'); RUN=Path('runs'); S=20261207
BUDGETS={'mteb':(0,1,2,3,4,6,8,12,16,24),'open':(0,1,2,3,4),'helm':(0,1,2,3,4,6)}
REGIMES=[('mteb','natural'),('mteb','thin'),('open','natural'),('helm','natural')]
METHODS=('prior','random','trace','entropy','static','overlap_off','factor','knn')
KNAME={'panel':0,'case':1,'method':2,'config':3,'seed':4}


def jsonwrite(path,data): path.write_text(json.dumps(data,indent=2)+'\n')
def digest(p):
    with Path(p).open('rb') as f:
        h=sha256()
        for buf in iter(lambda:f.read(2**20),b''): h.update(buf)
    return h.hexdigest()

def read_and_group(ds):
    rows=pd.read_csv(DATA/('mteb_models.csv' if ds=='mteb' else f'{ds}_matrix.csv'),keep_default_na=False,na_values=[''])
    count=rows.group.value_counts().sort_index(); bins=np.zeros(5,int); index={}
    for g in sorted(count.index,key=lambda g:(-count[g],sha256(f'{S}/{ds}/{g}'.encode()).hexdigest())):
        f=int(bins.argmin()); index[g]=f; bins[f]+=count[g]
    return rows,rows.group.map(index).to_numpy()

def setup(ds,f):
    rows,bins=read_and_group(ds)
    role=np.where(bins==f,'test',np.where(bins==(f+1)%5,'select','train'))
    fit=np.flatnonzero(role=='train'); dev=np.flatnonzero(role=='select'); test=np.flatnonzero(role=='test')
    if ds=='mteb':
        df=pd.read_csv(DATA/'mteb_entries.csv.gz',keep_default_na=False)
        keys=['task','split','subset','revision']
        counts=(df[df.model.isin(rows.model[fit])].groupby(keys).size().rename('n').reset_index())
        counts=counts[counts.n>=max(15,int(np.ceil(.15*len(fit))))].copy()
        counts['order']=counts.split.map({'test':0,'validation':1,'dev':2})
        sel=(counts.sort_values(['n','order','task','subset','revision'],ascending=[False,True,True,True,True])
             .drop_duplicates('task').head(72).sort_values('task'))
        narrow=df.merge(sel[keys],on=keys,validate='many_to_one')
        x=narrow.pivot(index='model',columns='task',values='score').reindex(index=rows.model,columns=sel.task).to_numpy()
        cat=sel.drop(columns='order').to_dict('records')
    else:
        tasks=list(rows.columns[2:]); x=rows[tasks].to_numpy(float)
        cat=[{'task':t,'n':int(np.isfinite(x[fit,j]).sum())} for j,t in enumerate(tasks)]
    assert x.shape[1] - int(np.ceil(x.shape[1]/3)) >= max(BUDGETS[ds])
    return rows,role,(fit,dev,test),x,cat

def rotations(p,di,f):
    rng=np.random.default_rng([S,di,f,0]); panels=[]
    for rep in range(3):
        for part in np.array_split(rng.permutation(p),3):
            t=np.sort(part); c=np.setdiff1d(np.arange(p),t)
            perms=[rng.permutation(c) for _ in range(8)]
            panels.append((c,t,perms))
    return panels

def blocks(x,panels,minimum):
    masks=np.isfinite(x); out=[]
    for rot,(c,t,perms) in enumerate(panels):
        groups=defaultdict(list)
        for i in np.flatnonzero(masks[:,c].sum(axis=1)>=minimum):
            if not np.any(masks[i,t]): continue
            a=tuple(c[masks[i,c]])
            groups[a].append(i)
        for a,ix in groups.items():
            av=np.zeros(x.shape[1],dtype=bool); av[list(a)]=True
            out.append((rot,np.array(ix),np.array(a,dtype=int),t,[r[av[r]] for r in perms]))
    return out

def uncensored(x,t,pred):
    return np.where(np.isfinite(x[:,t]),pred-np.nan_to_num(x[:,t]),0.)

def val_error(x,t,pred):
    return (abs(uncensored(x,t,np.clip(pred,0,1))).sum(axis=1)/np.isfinite(x[:,t]).sum(axis=1)).sum()

def gaussian(c,mu,y,s,t):
    b,v=condition(c,s,t)
    return mu[t]+(y-mu[s])@b, v

def tune(u,v,panels,ks):
    mu,sd,p,n=moments(u); grids={}; opt={}
    for tau in (20,0):
        r=base_corr(p,n,tau); cs=[shrink(r,sd,l) for l in LAM]; loss=np.zeros(len(cs)); count=0
        for rot,ix,a,t,perms in blocks(v,panels,1):
            xx=v[ix]; count+=len(ix)*sum(k<=len(a) for k in ks)*len(perms)
            for k in ks:
                if k>len(a): continue
                for pp in perms:
                    s=pp[:k]
                    for j,c in enumerate(cs): loss[j]+=val_error(xx,t,gaussian(c,mu,xx[:,s],s,t)[0])
        assert count>0
        grids[f'cov_{tau}']={'grid':LAM,'mae':(100*loss/count).tolist(),'count':count}
        opt[tau]=cs[int(loss.argmin())]; grids[f'cov_{tau}']['chosen']=LAM[int(loss.argmin())]
    load=[factor_fit(u,mu,sd,r) for r in RANKS]; knn=Neighbors(u,mu,sd)
    L=np.zeros(len(load)); D=np.zeros(len(NEIGHBORS)); count=0
    for rot,ix,a,t,_ in blocks(v,panels,1):
        xx=v[ix]; ss=choose(opt[20],a,t,max(ks),'trace')
        for k in ks:
            if k>len(a): continue
            count+=len(ix); s=ss[:k]; yy=xx[:,s]
            for j,f in enumerate(load): L[j]+=val_error(xx,t,factor_predict(f,yy,s,t,mu,sd))
            for j,pred in enumerate(knn.predict(yy,s,t,NEIGHBORS)): D[j]+=val_error(xx,t,pred)
    for key,grid,l in [('factor',RANKS,L),('knn',NEIGHBORS,D)]:
        grids[key]={'grid':grid,'mae':(100*l/count).tolist(),'count':count,'chosen':grid[int(l.argmin())]}
    return mu,sd,opt,load[int(L.argmin())],knn,NEIGHBORS[int(D.argmin())],grids,n

def evaluate(x,panels,ks,cal,prior,ds,reg,f,model_ids,group_ids):
    mu,sd,c,load,knn,ng,_,_=cal; rows=[]; atoms=[]; exact=[]; order_log=[]; eligibility=[]
    maxk=max(ks)
    for rot,ix,a,t,perms in blocks(x,panels,0):
        xx=x[ix]; ok=np.isfinite(xx[:,t]); count=ok.sum(axis=1)
        eligible_core=len(a)>=maxk
        order={q:choose(c[0 if q=='overlap_off' else 20],a,t,maxk,'trace' if q=='overlap_off' else q) for q in ('trace','static','entropy','overlap_off')}
        order_log.append(dict(rot=rot,models=model_ids[ix].tolist(),available=a.tolist(),audit=t.tolist(),orders={q:v.tolist() for q,v in order.items()},uniform=[r[:maxk].tolist() for r in perms]))
        eligibility.extend((i,rot,len(a),int(z),eligible_core) for i,z in zip(ix,count))
        def add(k,q,pr,vr=None,trace_random=None):
            # Shape: panel draws × models × targets; non-random arms have one draw.
            errs=uncensored(xx,t,pr); cl=uncensored(xx,t,np.clip(pr,0,1))
            w=100*np.abs(cl).sum(axis=2).mean(axis=0)/count
            se=1e4*(cl*cl).sum(axis=2).mean(axis=0)/count
            su=1e4*(errs*errs).sum(axis=2).mean(axis=0)/count
            vv=np.full(len(ix),np.nan) if vr is None else 1e4*(ok@vr.mean(axis=0))/count
            rows.extend((i,rot,k,q,len(a),n,eligible_core,m,l,e,v) for i,n,m,l,e,v in zip(ix,count,w,se,su,vv))
            if ds=='mteb' and reg=='natural' and k==4 and q in ('trace','random'):
                for d,pred in enumerate(pr):
                    s=trace_random[d]
                    atoms.extend((int(i),rot,q,d,int(j),float(tr),float(z)) for i,obs,pv in zip(ix,xx[:,t],pred) for j,tr,z in zip(t,obs,pv) if np.isfinite(tr))
        for k in ks:
            if k>len(a): continue
            add(k,'prior',np.broadcast_to(prior[t],(1,len(ix),len(t))))
            rp=[gaussian(c[20],mu,xx[:,pp[:k]],pp[:k],t) for pp in perms]
            add(k,'random',np.array([r[0] for r in rp]),np.array([r[1] for r in rp]),[r[:k] for r in perms])
            for q,oo in order.items():
                s=oo[:k]; pp,vv=gaussian(c[0 if q=='overlap_off' else 20],mu,xx[:,s],s,t)
                add(k,q,pp[None],vv[None],[s])
            s=order['trace'][:k]; yy=xx[:,s]
            add(k,'factor',factor_predict(load,yy,s,t,mu,sd)[None])
            add(k,'knn',knn.predict(yy,s,t,[ng]))
            if ds=='open' and k and eligible_core:
                v0=float(c[20][t,t].sum())
                g=float(condition(c[20],s,t)[1].sum()); opt=min(float(condition(c[20],np.array(z),t)[1].sum()) for z in combinations(a,k))
                exact.append((rot,k,len(ix),g,opt,v0,(g-opt)/v0))
    d=pd.DataFrame(rows,columns=['row','rot','k','method','available','targets','core','mae','mse','raw_mse','var'])
    d['model']=model_ids[d.row]; d['group']=group_ids[d.row]
    e=pd.DataFrame(eligibility,columns=['row','rot','available','targets','core']); e['model']=model_ids[e.row]; e['group']=group_ids[e.row]
    z=pd.DataFrame(atoms,columns=['row','rot','method','draw','task_idx','truth','pred'])
    eg=pd.DataFrame(exact,columns=['rot','k','models','greedy','optimal','prior','gap_fraction'])
    return d,e,z,eg,order_log

def plan():
    inp=sorted(DATA.glob('*matrix.csv')) + [DATA/n for n in ('mteb_entries.csv.gz','mteb_models.csv','SHA256SUMS')]
    provenance={str(p):digest(p) for p in inp + [Path('scripts')/q for q in ('run.py','prepare.py','methods.py')] + [Path('audit/protocol.md'),Path('requirements.txt')]}
    fingerprint=sha256(json.dumps(provenance,sort_keys=True).encode()).hexdigest()
    RUN.mkdir(exist_ok=True)
    p=dict(fingerprint=fingerprint,cells=[dict(panel=f'{ds}-{reg}',case=str(f),method=q,config=f'k{k:02d}',seed=str(S),disposition='run') for ds,reg in REGIMES for f in range(5) for k in BUDGETS[ds] for q in METHODS])
    jsonwrite(RUN/'expected.json',p); jsonwrite(RUN/'provenance.json',provenance)
    mem=[]; specs={}; catrows=[]; support=[]
    for ds,_ in (r for r in REGIMES if r[1]=='natural'):
        for f in range(5):
            rows,role,(fi,dev,test),x,cat=setup(ds,f)
            split=f'{ds}-{f}'; specs[split]={q:int((role==q).sum()) for q in ('train','select','test')}
            mem.extend((split,'',f'{ds}:{i}',f'{ds}:{i}',f'{ds}:{g}',r) for i,g,r in zip(rows.model,rows.group,role))
            for j,t in enumerate(cat): catrows.append(dict(dataset=ds,fold=f,idx=j,**t))
            support.append(dict(dataset=ds,fold=f,tasks=len(cat),**specs[split],min_task_fit=min(t['n'] for t in cat),test_coverage=float(np.isfinite(x[test]).mean()),fit_coverage=float(np.isfinite(x[fi]).mean())))
    pd.DataFrame(catrows).to_csv(RUN/'catalog.csv',index=False)
    pd.DataFrame(support).to_csv(RUN/'design_support.csv',index=False)
    m=pd.DataFrame(mem,columns=['split','parent','record_id','unit_id','group_id','role']); m.to_csv(RUN/'membership.csv',index=False)
    m.rename(columns={'split':'fold','record_id':'row_id'})[['fold','role','row_id','group_id']].to_csv(RUN/'roles.csv',index=False)
    pairs=[list(p) for p in combinations(('train','select','test'),2)]
    jsonwrite(RUN/'design.json',dict(folds=specs,row_disjoint=pairs,group_disjoint=pairs))
    return p

def saveframe(df,path): df.to_csv(path,index=False,compression={'method':'gzip','mtime':0} if path.suffix=='.gz' else None)

def do(ds,reg,f,fp,smoke=False):
    start=time.perf_counter(); cpu=time.process_time(); case=f'{ds}-{reg}/{f}'; di=list(BUDGETS).index(ds)
    tag=f'{ds}-{reg}-{f}'
    dest=RUN/('smoke-shard' if smoke else f'shards/{tag}'); dest.parent.mkdir(exist_ok=True,parents=True)
    if dest.exists():
        old=json.loads((dest/'meta.json').read_text())
        if old['fingerprint']==fp and all(digest(dest/name)==d for name,d in old['payload'].items()):
            print('validated existing',case,flush=True); return
        raise RuntimeError(f'{dest}: mismatched/corrupt shard; quarantine manually and retry')
    tmp=Path(str(dest)+'.part'); tmp.mkdir(exist_ok=True)
    roster,role,(fi,dev,test),x,cat=setup(ds,f)
    panels=rotations(x.shape[1],di,f); ks=BUDGETS[ds]
    u=x[fi].copy()
    if reg=='thin':
        rng=np.random.default_rng([S,di,f,34]); u[rng.random(u.shape)>.35]=np.nan
    calib=tune(u,x[dev],panels,[k for k in (1,4,8) if k in ks]); prior=np.nanmedian(u,axis=0)
    if smoke: test=dev # exercise reporting only on development IDs
    model=roster.model.to_numpy()[test]; groups=roster.group.to_numpy()[test]
    d,e,z,ex,order=evaluate(x[test],panels,ks,calib,prior,ds,reg,f,model,groups)
    access=pd.DataFrame([(f'{ds}-{f}',op,f'{ds}:{i}') for indices,op in [(fi,'fit'),(dev,'select'),(test,'score')] for i in roster.model.iloc[indices]],columns=['split','operation','record_id'])
    for name,df in [('loss.csv.gz',d),('eligible.csv.gz',e),('atomic.csv.gz',z),('exact.csv',ex),('access.csv',access)]: saveframe(df,tmp/name)
    jsonwrite(tmp/'orders.json',order)
    score_cols=('mae','mse','raw_mse')
    assert d[list(score_cols)].notna().all().all() and d[list(score_cols)].ge(0).all().all()
    rec=d.groupby(['k','method'])['mae'].mean().to_dict(); assert len(rec)==len(ks)*len(METHODS)
    meta=dict(fingerprint=fp,dataset=ds,regime=reg,fold=f,calibration=calib[-2],nfit=len(u),ndev=len(dev),ntest=len(test),p=len(cat),retained=float(np.isfinite(u).mean()),min_obs=int(min(np.isfinite(u).sum(axis=0))),median_overlap=float(np.median(calib[-1][np.triu_indices(len(prior),1)])),elapsed=time.perf_counter()-start,cpu=time.process_time()-cpu,peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
    meta['payload']={p.name:digest(p) for p in sorted(tmp.iterdir()) if p.name!='meta.json'}
    jsonwrite(tmp/'meta.json',meta); tmp.rename(dest)
    print('committed',case,'sec',round(meta['elapsed'],2),'rows',len(d),'mem MiB',round(meta['peak_mib']),flush=True)

def reduce(p):
    all_d=[]; all_e=[]; all_z=[]; all_ex=[]; accesses=[]; term=[]; all_meta=[]
    for ds,reg in REGIMES:
        for f in range(5):
            dest=RUN/f'shards/{ds}-{reg}-{f}'; me=json.loads((dest/'meta.json').read_text())
            assert me['fingerprint']==p['fingerprint']
            assert (ds,reg,f)==(me['dataset'],me['regime'],me['fold'])
            assert all(digest(dest/n)==d for n,d in me['payload'].items())
            all_meta.append(me)
            d,e,z,ex=(pd.read_csv(dest/n) for n in ('loss.csv.gz','eligible.csv.gz','atomic.csv.gz','exact.csv'))
            assert not e.duplicated(['model','rot']).any()
            kset=BUDGETS[ds]
            expected={(i,r,k,q) for i,r,n in e[['model','rot','available']].itertuples(index=False,name=None) for k in kset if k<=n for q in METHODS}
            actual=list(d[['model','rot','k','method']].itertuples(index=False,name=None))
            assert len(actual)==len(expected) and set(actual)==expected,(ds,reg,f)
            for dd,bag in [(d,all_d),(e,all_e),(z,all_z),(ex,all_ex)]:
                dd['panel']=f'{ds}-{reg}'; dd['fold']=f; bag.append(dd)
            r=d.groupby(['k','method']).mae.mean()
            for (k,q),y in r.items(): term.append(dict(panel=f'{ds}-{reg}',case=str(f),method=q,config=f'k{k:02d}',seed=str(S),fingerprint=p['fingerprint'],status='ok',value=y,reason=''))
            accesses.append(pd.read_csv(dest/'access.csv'))
    assert set(tuple(x[key] for key in KNAME) for x in term)==set(tuple(x[key] for key in KNAME) for x in p['cells'])
    for arr,name in [(all_d,'loss.csv.gz'),(all_e,'eligible.csv.gz'),(all_z,'atomic.csv.gz'),(all_ex,'exact.csv'),(accesses,'access.csv')]:
        saveframe(pd.concat([d for d in arr if len(d)],ignore_index=True).drop_duplicates() if name=='access.csv' else pd.concat([d for d in arr if len(d)],ignore_index=True),RUN/name)
    saveframe(pd.DataFrame(term),RUN/'terminal.csv'); jsonwrite(RUN/'metadata.json',all_meta)

if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('mode',choices=['plan','smoke','run','reduce','shard']); a.add_argument('--dataset',default='mteb',choices=BUDGETS); a.add_argument('--regime',default='thin'); a.add_argument('--fold',type=int,default=0); args=a.parse_args()
    if args.mode=='plan': plan()
    else:
        p=json.loads((RUN/'expected.json').read_text()); prov=json.loads((RUN/'provenance.json').read_text())
        assert all(digest(k)==v for k,v in prov.items()),'stale preregistered inputs/code'
        if args.mode=='smoke': do(args.dataset,args.regime,args.fold,p['fingerprint'],True)
        elif args.mode=='shard': do(args.dataset,args.regime,args.fold,p['fingerprint'])
        elif args.mode=='reduce': reduce(p)
        else:
            for ds,reg in REGIMES:
                for f in range(5): do(ds,reg,f,p['fingerprint'])
            reduce(p)
