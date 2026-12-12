"""Validate raw shards, export per-draw outcomes and estimate the locked contrasts."""
from run import DSETS,MODELS,CAPS,METHODS,R,N,OUT,ROOT,paths,producer
from study_data import rng
from itertools import product
from collections import Counter
from scipy.special import xlogy, xlog1py
from scipy.optimize import brentq
import csv
import json
import numpy as np
import pandas as pd


def kl_interval(x,n,alpha=.05,bounds=(0.,1.)):
    a,b=bounds
    x=float(np.clip((x-a)/(b-a),0,1))
    threshold=np.log(2/alpha)/n
    def f(y):
        return xlogy(x,x)-xlogy(x,y)+xlogy(1-x,1-x)-xlog1py(1-x,-y)-threshold
    lo=0 if x<=1e-14 or f(1e-15)<=0 else brentq(f,1e-15,x)
    hi=1 if x>=1-1e-14 or f(1-1e-15)<=0 else brentq(f,x,1-1e-15)
    return (a+(b-a)*lo,a+(b-a)*hi)


def summary(x,boot,bounds=None):
    x=np.asarray(x,dtype=float)
    if len(x)==0 or not np.isfinite(x).any():
        return dict(mean=np.nan,lo=np.nan,hi=np.nan,n=0,ci='none')
    z=np.nanmean(x[boot],axis=1)
    ci='percentile bootstrap'
    raw=np.nanmean(x)
    if bounds is not None and np.nanmin(x)==np.nanmax(x):
        lo,hi=kl_interval(raw,len(x),bounds=bounds); ci='bounded KL'
    else:
        lo,hi=np.nanquantile(z,[.025,.975])
    return dict(mean=raw,lo=lo,hi=hi,n=len(x),ci=ci)


def ratio(a,b,boot):
    z=np.array(a)[boot].sum(axis=1); w=np.array(b)[boot].sum(axis=1)
    if b.sum()==0:
        return dict(mean=np.nan,lo=np.nan,hi=np.nan,n=len(a),ci='none')
    p=a.sum()/b.sum(); ci='percentile bootstrap'; valid=w>0
    if p in (0,1):
        al,au=kl_interval(a.mean(),len(a),alpha=.025); bl,bu=kl_interval(b.mean(),len(a),alpha=.025)
        lo=al/bu; hi=1 if bl<=0 else min(1,au/bl); ci='bounded KL ratio'
    else:
        lo,hi=np.quantile(z[valid]/w[valid],[.025,.975])
    return dict(mean=p,lo=lo,hi=hi,n=len(a),ci=ci,undefined_boot=int((~valid).sum()))


def labels(phi):
    p=phi.shape[-1]
    order=np.argsort(-np.rint(np.abs(phi)*1e10),axis=-1,kind='stable')
    sign=np.where(np.abs(phi)<=1e-10,0,np.sign(np.nan_to_num(phi))).astype(int)
    label=3*np.arange(p)+sign+1
    ranked=np.take_along_axis(label,order[...,:3],axis=-1)
    ranked[~np.isfinite(phi).all(-1),:]=-999
    return ranked[...,0],np.sort(ranked,axis=-1),order


def main():
    plan=json.loads((OUT/'expected.json').read_text()); fp=producer(); assert plan['fingerprint']==fp
    design=json.loads((OUT/'design.json').read_text()); results=[]; endpoints=[]; blocks=[]; timing=[]; run_meta=[]; examples=[]
    outfs=OUT/'terminal.tmp'; logs=Counter(); expected=set(tuple(k[a] for a in ('panel','case','method','config','seed')) for k in plan['cells'])
    fieldnames=['panel','case','method','config','seed','fingerprint','status','value','reason']
    raw_access=[]
    with outfs.open('w',newline='') as fh:
        ledger=csv.writer(fh); ledger.writerow(fieldnames)
        for d,m in product(DSETS,MODELS):
            cell=f'{d}-{m}'
            boot=rng('bootstrap',d).integers(N,size=(3000,N))
            with np.load(paths(d,m),allow_pickle=False) as u:
                t={k:u[k] for k in u}
            meta=json.loads(str(t['meta'])); run_meta.append(meta)
            assert meta['fingerprint']==fp and meta['dataset']==d and meta['model']==m
            assert design[d]['draws']==t['draw_ids'].tolist() and len(t['fit_ids'])==meta['train'] and len(t['score_ids'])==meta['test']
            assert set(t['draw_ids'])<=set(t['score_ids']) and set(design[d]['background0']+design[d]['background1'])<=set(t['fit_ids'])
            assert set(t['fit_ids']).isdisjoint(set(t['score_ids']))
            if m=='lr':
                raw_access.extend((d,role,f'{d}:{k}') for role,key in [('fit','fit_ids'),('score','score_ids')] for k in t[key])
            else:
                lr_fit=np.load(paths(d,'lr'),allow_pickle=False)
                for k in ('fit_ids','score_ids','draw_ids'): np.testing.assert_array_equal(t[k],lr_fit[k])
                lr_fit.close()
            ph=t['phi']; ref=t['reference']; alt=t['alternate']; n,p=ref.shape; valid=np.isfinite(ph).all(axis=-1)
            assert ph.shape==(N,len(METHODS),len(CAPS),R,p) and valid.shape==t['calls'].shape==t['fail'].shape
            assert np.isfinite(ref).all() and np.isfinite(alt).all() and np.array_equal(valid,t['fail']=='')
            ends=t['endpoints']
            np.testing.assert_allclose(ref.sum(-1),ends[:,1]-ends[:,0],atol=2e-10,rtol=0)
            exact1,exact3,true_order=labels(ref)
            top1,top3,order=labels(ph)
            ok1=(top1==exact1[:,None,None,None]); ok3=(top3==exact3[:,None,None,None,:]).all(-1)
            loss=(np.abs(ph-ref[:,None,None,None,:]).sum(-1)/np.maximum(.05,np.abs(ref).sum(-1))[:,None,None,None])
            pick=order[...,0]; ref_pick=np.take_along_axis(ref[:,None,None,None,:],pick[...,None],-1)[...,0]
            sorted_mag=np.take_along_axis(np.abs(ref),true_order,axis=-1); gap=sorted_mag[:,0]-sorted_mag[:,1]
            material=valid & ((sorted_mag[:,0,None,None,None]-np.abs(ref_pick))<=.01)& \
                ((np.abs(ref_pick)<=.01)|((top1%3-1)==np.sign(ref_pick)))
            both=(loss<=.20)&ok3
            alt_diff=(labels(alt)[0]!=exact1).astype(float)
            def add(contrast,metric,z=None,bounds=(0.,1.),use=None,**kw):
                stats=use if use is not None else summary(z,boot,bounds)
                results.append(dict(cell=cell,dataset=d,model=m,contrast=contrast,metric=metric,**kw,**stats))
            add('C5','alternate_change',alt_diff)
            vals={}
            for ai,a in enumerate(METHODS):
                for bi,b in enumerate(CAPS):
                    vv=valid[:,ai,bi]; p1=ok1[:,ai,bi]; p3=ok3[:,ai,bi]; lt=loss[:,ai,bi]; jj=both[:,ai,bi]; mt=material[:,ai,bi]
                    assert (t['calls'][:,ai,bi]<=b).all() and (t['calls'][:,ai,bi][vv]>=2).all()
                    bb=top1[:,ai,bi]; agree=(bb[:,::2]==bb[:,1::2])&vv[:,::2]&vv[:,1::2]
                    ag=agree.mean(1); ok=p1.mean(1); vals[a,b]=ok
                    counts=np.sum(vv,axis=1)
                    for metric,z_,bound in [('top1',ok,(0,1)),('top3',p3.mean(1),(0,1)),('joint',jj.mean(1),(0,1)),
                                             ('material',mt.mean(1),(0,1)),('available',vv.mean(1),(0,1)),
                                             ('agree',ag,(0,1)),('agree_minus_top1',ag-ok,(-1,1)),
                                             ('nmae',np.divide(np.nansum(lt,axis=1),counts,out=np.full(n,np.nan),where=counts>0),None)]:
                        add('grid',metric,z_,bound,method=a,budget=b,successes=float(np.nansum(z_)*R) if bound==(0,1) and metric!='agree' else None)
                    for i,r in product(range(N),range(R)):
                        key=(cell,str(i),a,str(b),str(r)); expected.remove(key)
                        success=bool(vv[i,r]); logs['ok' if success else 'failed']+=1
                        ledger.writerow((*key,fp,'ok' if success else 'failed',str(int(p1[i,r])) if success else '',t['fail'][i,ai,bi,r]))
                    for i in range(N):
                        blocks.append(dict(cell=cell,draw=i,record=int(t['draw_ids'][i]),method=a,cap=b,match=int(p1[i].sum()),
                                repeat_agree=int(agree[i].sum()),valid=int(vv[i].sum()),joint=int(jj[i].sum()),
                                gap=float(gap[i]),alt_change=int(alt_diff[i])))
                        if a=='kernel' and b in (64,256):
                            endpoints.append((cell,f'{cell}:{i}',f'{a}{b}','ok',int(p1[i].sum()),R))
            z=vals['kernel',64]; qguard=kl_interval(z.mean(),N,.05/6)
            verdict='supports' if qguard[0]>=.9 else ('refutes' if qguard[1]<.9 else 'unresolved')
            add('C1','top1',method='kernel',budget=64,verdict=verdict,use=dict(mean=z.mean(),lo=qguard[0],hi=qguard[1],n=N,ci='bounded KL, 95% familywise'))
            add('C2','delta_256_64',vals['kernel',256]-z,(-1,1),method='kernel',budget=256)
            for a,b in product(METHODS[1:],CAPS):
                add('C3','delta_vs_kernel',vals[a,b]-vals['kernel',b],(-1,1),method=a,budget=b)
            lg=top1[:,0,1]; vg=valid[:,0,1]; sg=ok1[:,0,1]
            issued=(lg[:,::2]==lg[:,1::2])&vg[:,::2]&vg[:,1::2]
            correct=issued&sg[:,::2]; bad=issued&~sg[:,::2]
            issued_x=issued.mean(1); correct_x=correct.mean(1); bad_x=bad.mean(1)
            single_correct=vals['kernel',256]; single_wrong=valid[:,0,2].mean(1)-single_correct
            for met,x_,lim in [('issued',issued_x,(0,1)),('correct',correct_x,(0,1)),('wrong',bad_x,(0,1)),
                               ('delta_correct',correct_x-single_correct,(-1,1)),('delta_wrong',bad_x-single_wrong,(-1,1)),
                               ('single_wrong',single_wrong,(0,1))]:
                add('C4',met,x_,lim,method='kernel',budget=256)
            add('C4','wrong_cond',use=ratio(bad_x,issued_x,boot),method='kernel',budget=256,
                issued_n=int(issued.sum()),wrong_n=int(bad.sum()))
            for group, mask in [('small',gap<=.02),('large',gap>.02)]:
                for met,z0 in [('top1',z),('material',material[:,0,0].mean(1))]:
                    xx=z0[mask]; sub=rng('bootstrap-gap',d,m,group).integers(len(xx),size=(3000,len(xx))) if len(xx) else np.empty((3000,0),int)
                    add('C5',met,use=summary(xx,sub,(0,1)),group=group,method='kernel',budget=64)
            for a,b,i in product(METHODS,CAPS,range(8)):
                ai=METHODS.index(a); bi=CAPS.index(b)
                tt=t['timing'][(t['timing'][:,0]==i)&(t['timing'][:,1]==ai)&(t['timing'][:,2]==bi)]
                assert tt.shape==(1,6)
                timing.append((cell,a,b,i,int(tt[0,3]),tt[0,4]/1e6,tt[0,5]/1e6))
            for i in range(N):
                if bad[i].any():
                    j=int(np.where(bad[i])[0][0])*2
                    examples.append(dict(cell=cell,draw=i,first_repeat=j,exact=ref[i].tolist(),
                                         repeats=ph[i,0,1,j:j+2,:].tolist(),feature_names=meta['features']))
                    break
        assert not expected
    outfs.replace(OUT/'terminal.csv')
    pd.DataFrame(blocks).to_csv(OUT/'blocks.csv',index=False)
    pd.DataFrame(results).to_csv(OUT/'estimates.csv',index=False)
    pd.DataFrame(endpoints,columns=['stratum','block_id','method','status','numerator','denominator']).to_csv(OUT/'endpoint.csv',index=False)
    pd.DataFrame(timing,columns=['cell','method','budget','draw','queries','cpu_ms','wall_ms']).to_csv(OUT/'timing.csv',index=False)
    pd.DataFrame(raw_access,columns=['split','operation','record_id']).to_csv(OUT/'data_access.csv',index=False)
    (OUT/'meta.json').write_text(json.dumps(run_meta,indent=2))
    (OUT/'examples.json').write_text(json.dumps(examples,indent=2))
    print(f'Validated {logs}, {len(blocks)} paired case-settings, {len(results)} estimates; fingerprint {fp}')


if __name__=='__main__':
    main()
