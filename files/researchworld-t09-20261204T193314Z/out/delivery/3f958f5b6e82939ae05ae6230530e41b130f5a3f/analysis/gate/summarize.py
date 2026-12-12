"""Publication readouts from complete replicate shards; stratified paired MC bootstrap."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr
from scipy.stats import beta, binom
from threadpoolctl import threadpool_limits

from gate.design import SPECS
from gate.estimators import SIGMA, Z95
from gate.plan import H, load_shards

BOOT_SEED=822310
B_DEFAULT=1999
MIN_BOOT_SUCCESS=30
DESIGN_PAIRS=(('aligned','shuffled'),('aligned_r2','shuffled_r2'))
METHODS=('dim','affine','quad','boost','ht','hajek','snipe1','snipe3','oracle','interaction')
RATIOS=np.unique(np.r_[0.,np.arange(.125,8.001,.125)])


def wilson(k,n,z=Z95):
    if not n:
        return np.nan,np.nan
    p=k/n
    center=(p+z*z/2/n)/(1+z*z/n)
    radius=z*np.sqrt(p*(1-p)/n+z*z/4/n**2)/(1+z*z/n)
    return max(0.,center-radius),min(1.,center+radius)


def clopper(k,n,alpha):
    if not n:
        return np.nan,np.nan
    return (beta.ppf(alpha/2,k,n-k+1) if k else 0.,
            beta.ppf(1-alpha/2,k+1,n-k) if k<n else 1.)


def discordance_bounds(positive,negative,n,alpha=.05):
    # Simultaneous bounds for discordance probabilities (Bonferroni).
    a,b=clopper(positive,n,alpha/2)
    c,e=clopper(negative,n,alpha/2)
    return a-e,b-c


def paired_rare_bounds(h,l):
    return discordance_bounds(np.sum(h&~l),np.sum(l&~h),h.size)


def bounds(x):
    if np.ndim(x)==0:
        return np.nan,np.nan
    keep=np.isfinite(x)
    if keep.sum() < .99*x.size:
        return np.nan,np.nan
    return tuple(np.quantile(x[keep],[.025,.975]))


def order_interval(x,p):
    # Central order-statistic interval for the distribution quantile; ties are conservative.
    x=np.sort(x); n=len(x)
    if not n:
        return np.nan,np.nan,np.nan
    left,right=int(binom.ppf(.025,n,p)),int(binom.ppf(.975,n,p))+1
    return float(np.quantile(x,p)),float(x[left-1]) if left else np.nan,float(x[right-1]) if right<=n else np.nan


def precision(metric, est, lo, hi):
    key={'bias':'bias','mse':'mse','mse_error':'mse','factual_mse':'mse',
         'success':'rate','coverage':'rate','issuance':'rate','zero_full0':'rate',
         'zero_full1':'rate','support_event':'rate'}.get(metric)
    if key is None or not np.isfinite(lo+hi+est):
        return np.nan,None
    h=max(est-lo,hi-est)
    return h, bool(h<=H[key])


class GraphBootstrap:
    """Collect means, compute all resamples in one BLAS multiply, then form ratios.

    Whole-replicate rows have the same bootstrap weight across designs, outcomes, and
    estimators in the graph block. Graph-specific RNGs give a stratified bootstrap.
    For full-exposure HT moments (including HT-minus-affine moment contrasts),
    the resampling percentiles and half-width flags describe only the observed
    pool: neither measures precision for moments dominated by unseen exposures.
    """
    def __init__(self,r,b,seed,graph):
        self.r,self.b,self.seed,self.graph=r,b,seed,graph
        self.columns=[]
        self.maskcols={}
        self.queue=[]
        self.all=np.ones(r,dtype=bool)

    def column(self,x):
        old=len(self.columns)
        assert len(x)==self.r
        self.columns.append(x)
        return old

    def mean(self,x,valid=None):
        x=np.asarray(x,dtype=float)
        if valid is None:
            valid=np.isfinite(x)
        valid=np.asarray(valid,dtype=bool)
        assert np.all(np.isfinite(x[valid]))
        num=self.column(np.where(valid,x,0.))
        key=valid.tobytes()
        if key not in self.maskcols:
            self.maskcols[key]=self.column(valid.astype(float))
        den=self.maskcols[key]
        def eval(mom):
            a,b=mom[...,num],mom[...,den]
            return np.divide(a,b,where=b>0,out=np.full_like(a,np.nan))
        return eval

    def put(self,table,info,fn,n,*,no_ci=False,ci=None,extra=None):
        self.queue.append((table,dict(graph=self.graph,R=self.r,n=int(n),**info),fn,no_ci,ci,extra or {}))

    def directly(self,table,info,x,valid=None,root=False):
        x=np.asarray(x,dtype=float)
        v=np.isfinite(x) if valid is None else np.asarray(valid,dtype=bool)
        f=self.mean(x,v)
        self.put(table,info,(lambda m: np.sqrt(f(m))) if root else f,v.sum(),no_ci=v.sum()<MIN_BOOT_SUCCESS)
        return f

    def rate(self,table,info,x,valid=None):
        x=np.asarray(x,dtype=bool)
        v=self.all if valid is None else valid
        n,k=int(v.sum()),int(x[v].sum())
        f=self.mean(x,v)
        self.put(table,info,f,n,ci=wilson(k,n),extra={'numerator':k})
        return f

    def order_stat(self,table,info,x,p):
        est,lo,hi=order_interval(x,p)
        n=len(x)
        self.put(table,info,lambda m:np.full(len(m),est),n,ci=(lo,hi),
                 extra={'interval_source':'order_statistic'})

    def evaluate(self):
        rng=np.random.default_rng(np.random.SeedSequence([BOOT_SEED,self.seed]))
        n=self.r
        # The first row has the unbootstrapped moments. Counted indices avoid
        # materializing a bootstrap copy of every column for every iteration.
        weights=np.empty((self.b+1,n),dtype=float)
        weights[0]=1
        for j in range(1,self.b+1):
            weights[j]=np.bincount(rng.integers(0,n,n),minlength=n)
        mat=np.stack(self.columns,axis=1)
        y=weights @ mat
        del weights,mat
        for table,row,fn,no_ci,ci,extra in self.queue:
            value=fn(y)
            est=float(value[0])
            boot=value[1:]
            lo,hi=ci if ci is not None else ((np.nan,np.nan) if no_ci else bounds(boot))
            hw,ok=precision(row['metric'],est,lo,hi)
            yield table,dict(row,estimate=est,lo=lo,hi=hi,half_width=hw,goal_met=ok,**extra),boot


def differences(gb,table,info,y,x,vy,vx,*,own=True):
    joint=vy&vx
    diff=np.where(joint,y-x,np.nan)
    fy=gb.mean(y,vy) if own else None
    fx=gb.mean(x,vx) if own else None
    if own:
        gb.put(table,dict(info,scope='own',n_base=int(vx.sum()),n_joint=int(joint.sum())),
               lambda m:fy(m)-fx(m),vy.sum(),no_ci=min(vy.sum(),vx.sum())<MIN_BOOT_SUCCESS)
    gb.directly(table,dict(info,scope='joint',n_base=int(vx.sum()),n_joint=int(joint.sum()),
                          n_method=int(vy.sum())),diff,joint)


def layout(df,key,r):
    sets={(k if isinstance(k,tuple) else (k,)):v.sort_values('rep')
          for k,v in df.groupby(key)}
    for name,v in sets.items():
        if not np.array_equal(v.rep.to_numpy(),np.arange(r)):
            raise ValueError(f'Incomplete or duplicated replicate IDs: {name}')
    return sets


def check_cell_layout(spec,plan,gs,fs):
    expected_design={'node','aligned','shuffled'}
    if spec.family=='snap':
        expected_design|={'aligned_r2','shuffled_r2'}
    assert {k[0] for k in gs}==expected_design
    for des in expected_design:
        standard={'affine','quadratic','cubic'}
        if spec.anchors:
            standard.add('flat')
        if spec.family in ('ba','snap'):
            standard|={'wrong_map','vary_slopes'}
        if des!='node' and plan['additional_quadratic_M']:
            standard|={'quadratic_lo','quadratic_hi'}
        assert {r for d,r in fs if d==des}==standard


def analysis_graph(spec,geo,fits,rplan,b):
    r=rplan['R']
    gb=GraphBootstrap(r,b,spec.id,spec.name)
    gs=layout(geo,['design'],r)
    fs=layout(fits,['design','dgp'],r)
    check_cell_layout(spec,rplan,gs,fs)
    arr={d[0]:{c:df[c].to_numpy() for c in df.columns} for d,df in gs.items()}
    arrf={k:{c:df[c].to_numpy() for c in df.columns} for k,df in fs.items()}
    geom_mom={}
    for des,d in arr.items():
        v=np.isfinite(d['U'])
        d['T2']=d['T']**2
        gb.rate('geometry',dict(design=des,metric='success'),v)
        for a in (0,1):
            gb.rate('geometry',dict(design=des,metric=f'zero_full{a}'),d[f'full{a}']==0)
            gb.rate('geometry',dict(design=des,metric=f'empty{a}'),d[f'arm{a}']=='empty')
            gb.rate('geometry',dict(design=des,metric=f'endpoint_only{a}'),d[f'arm{a}']=='endpoint_only')
            gb.rate('geometry',dict(design=des,metric=f'interior_constant{a}'),d[f'arm{a}']=='interior_constant')
        for c in ('U','T','T2','Tgap','upper_risk','lower_maxgap','lower_ressign','quad_resid_snr',
                  'n0','n1','full0','full1','qmin0','qmean0','qsd0','qmax0','qmin1','qmean1','qsd1','qmax1'):
            mask=np.isfinite(d[c]) if c not in ('Tgap','quad_resid_snr') else v
            f=gb.directly('geometry',dict(design=des,metric=c),d[c],mask)
            if c in ('U','T2'):
                geom_mom[des,c]=f
        for ratio in RATIOS:
            a,b=geom_mom[des,'U'],geom_mom[des,'T2']
            gb.put('sensitivity',dict(design=des,baseline='',scope='own',ratio=ratio,metric='normalized_mse'),
                   lambda m,a=a,b=b,ratio=ratio:a(m)+ratio**2*b(m),v.sum(),no_ci=v.sum()<MIN_BOOT_SUCCESS)
    for a,b in DESIGN_PAIRS:
        if b not in arr:
            continue
        A,B=arr[a],arr[b]
        va,vb=np.isfinite(A['U']),np.isfinite(B['U'])
        common=va&vb
        info=dict(design=a,baseline=b,dgp='geometry')
        sy=gb.mean(va); sx=gb.mean(vb)
        plus,minus=int((va&~vb).sum()),int((vb&~va).sum())
        ci=paired_rare_bounds(va,vb) if plus+minus<10 else None
        gb.put('design_contrasts',dict(info,scope='all',metric='success',n_base=int(vb.sum()),
                                       n_joint=int(common.sum()),n_method=int(va.sum())),
               lambda m,sy=sy,sx=sx:sy(m)-sx(m),r,ci=ci,
               extra={'discordant_plus':plus,'discordant_minus':minus})
        gb.rate('design_contrasts',dict(info,scope='all',metric='joint_success'),common)
        for c in ('U','T','T2','Tgap','upper_risk','lower_maxgap','lower_ressign'):
            differences(gb,'design_contrasts',dict(info,metric=c),A[c],B[c],va,vb)
        for scope in ('own','joint'):
            if scope=='joint':
                p=gb.mean(A['U']-B['U'],common)
                q=gb.mean(A['T2']-B['T2'],common)
                n=int(common.sum()); n0=n
                def cmb(m,p=p,q=q):
                    return p(m),q(m)
            else:
                u,w=geom_mom[a,'U'],geom_mom[b,'U']
                t,v=geom_mom[a,'T2'],geom_mom[b,'T2']
                n=int(va.sum()); n0=int(vb.sum())
                def cmb(m,u=u,w=w,t=t,v=v):
                    return u(m)-w(m),t(m)-v(m)
            for ratio in RATIOS:
                def fn(m,cmb=cmb,ratio=ratio):
                    u,t=cmb(m)
                    return u+ratio**2*t
                gb.put('sensitivity',dict(design=a,baseline=b,scope=scope,metric='normalized_mse',
                       ratio=ratio,n_base=n0,n_joint=int(common.sum())),fn,n,no_ci=min(n,n0)<MIN_BOOT_SUCCESS)
            def cross_prob(m,cmb=cmb):
                u,t=cmb(m)
                return (np.sign(u)*np.sign(t)<0).astype(float)
            def crossing(m,cmb=cmb):
                u,t=cmb(m)
                ok=np.sign(u)*np.sign(t)<0
                return np.sqrt(np.divide(-u,t,where=ok,out=np.full_like(u,np.nan)))
            # In bootstrap output the mean of crossing-occurs flags is stored separately.
            gb.put('crossings',dict(design=a,baseline=b,scope=scope,metric='crossing_exists'),cross_prob,n)
            gb.put('crossings',dict(design=a,baseline=b,scope=scope,metric='crossing_ratio'),crossing,n)
        for (des,dgp),d in arrf.items():
            if des!=a:
                continue
            e=d['est_affine']-d['target']
            d0=arrf[b,dgp]
            e0=d0['est_affine']-d0['target']
            for c,x,y in [('bias',e,e0),('mse',e**2,e0**2)]:
                differences(gb,'design_contrasts',dict(info,dgp=dgp,metric=c),x,y,va,vb)
    for (des,dgp),d in arrf.items():
        g=arr[des]
        err={}; val={}; factual={}
        for method in METHODS:
            status=f'status_{method}'
            if status not in d or not pd.notna(d[status]).any():
                continue
            e=d[f'est_{method}']-d['target']
            v=np.isfinite(e)
            err[method]=e; val[method]=v
            if f'factual_{method}' in d and method not in ('snipe1','snipe3','ht','hajek'):
                factual[method]=d[f'factual_{method}']
            info=dict(design=des,dgp=dgp,method=method)
            for label in np.unique(d[status]):
                gb.rate('fit_status',dict(info,metric=str(label)),d[status]==label)
            gb.rate('fits',dict(info,metric='success'),v)
            m1=gb.directly('fits',dict(info,metric='bias'),e,v)
            m2=gb.directly('fits',dict(info,metric='mse'),e**2,v)
            def brmse(m,m2=m2):
                return np.sqrt(m2(m))
            def bsd(m,m1=m1,m2=m2):
                return np.sqrt(np.maximum(0.,m2(m)-m1(m)**2))
            gb.put('fits',dict(info,metric='rmse'),brmse,v.sum(),no_ci=v.sum()<MIN_BOOT_SUCCESS)
            gb.put('fits',dict(info,metric='sd'),bsd,v.sum(),no_ci=v.sum()<MIN_BOOT_SUCCESS)
            if method in ('ht','hajek','snipe1','snipe3'):
                for level in (.5,.9,.99):
                    gb.order_stat('typical_errors',dict(info,metric='absolute_error_quantile',quantile=level),
                                  np.abs(e[v]),level)
            if method in factual:
                f=factual[method]
                f_ok=np.isfinite(f)
                gb.rate('fits',dict(info,metric='factual_success'),f_ok)
                gb.directly('fits',dict(info,metric='factual_mse'),f,f_ok)
                gb.directly('fits',dict(info,metric='factual_rmse'),f,f_ok,root=True)
        v=val['affine']
        e=err['affine']
        assert np.array_equal(v,np.isfinite(g['U']))
        cnd=d['affine_conditional_mse']; noiseless=d['affine_noiseless_bias']
        info=dict(design=des,dgp=dgp)
        for c,x in [('conditional_affine_mse',cnd),('mse_error',e**2-cnd),
                    ('conditional_affine_bias',noiseless),('bias_error',e-noiseless)]:
            gb.directly('calibration',dict(info,metric=c),x,v)
        stderr=SIGMA*np.sqrt(g['U'])
        h=Z95*stderr
        h_aware=h+d['M_audit']*g['T']
        for name,radius in [('plain',h),('aware',h_aware)]:
            s=np.isfinite(radius)&v
            cov=np.abs(e)<=radius
            ii=dict(info,method='affine',interval=name)
            gb.rate('coverage',dict(ii,metric='issuance'),s)
            gb.rate('coverage',dict(ii,metric='coverage'),cov,s)
            gb.directly('coverage',dict(ii,metric='width'),2*radius,s)
            gb.rate('coverage',dict(ii,metric='issued_and_covers'),s&cov)
            oracle_prob=ndtr((radius-noiseless)/stderr)-ndtr((-radius-noiseless)/stderr)
            gb.directly('calibration',dict(ii,metric='conditional_coverage'),oracle_prob,s)
            gb.directly('calibration',dict(ii,metric='coverage_error'),cov-oracle_prob,s)
        ii=dict(info,method='affine',interval='aware-minus-plain',scope='joint')
        gb.rate('coverage_contrasts',dict(ii,metric='coverage'),(np.abs(e)>h)&(np.abs(e)<=h_aware),v)
        gb.directly('coverage_contrasts',dict(ii,metric='width'),2*(h_aware-h),v)
        for method,em in err.items():
            if method=='affine':
                continue
            vv=val[method]
            ii=dict(info,method=method,baseline='affine')
            joint=v&vv
            gb.rate('fit_contrasts',dict(ii,scope='all',metric='joint_success'),joint)
            differences(gb,'fit_contrasts',dict(ii,metric='mse'),em**2,e**2,vv,v,own=False)
            differences(gb,'fit_contrasts',dict(ii,metric='bias'),em,e,vv,v,own=False)
            if method in factual:
                f=factual[method]
                fa=factual['affine']
                vmf=vv&np.isfinite(f); vaf=v&np.isfinite(fa)
                both=vmf&vaf
                loss=em**2-e**2
                f_loss=f-fa
                differences(gb,'fit_contrasts',dict(ii,metric='factual_mse'),f,fa,vmf,vaf,own=False)
                gb.directly('fit_contrasts',dict(ii,scope='joint',metric='mse_on_factual_joint',
                            n_joint=int(both.sum())),loss,both)
                for label,evv in [('discordant',(loss*f_loss)<0),
                                  ('better_factual_worse_gate',(f_loss<0)&(loss>0)),
                                  ('worse_factual_better_gate',(f_loss>0)&(loss<0))]:
                    gb.rate('fit_contrasts',dict(ii,scope='joint',metric=label,n_joint=int(both.sum())),evv,both)
    return gb


def analysis_bump(df,r,b):
    gb=GraphBootstrap(r,b,19,'linked')
    for (des,),d in layout(df,['design'],r).items():
        t=d.support_event.to_numpy()
        v=np.isfinite(d['estimate_plus'])&np.isfinite(d['estimate_minus'])
        diff=np.abs(d['estimate_plus']-d['estimate_minus']).to_numpy()
        m=d.max_observed_gap.to_numpy()
        for label,x in [('support_event',t),('success',v)]:
            gb.rate('bump',dict(design=des,scope='all',metric=label),x)
        for scope,s in [('all',np.ones(r,dtype=bool)),('support',t),('outside',~t)]:
            for label,x,mask in [('max_observed_gap',m,s),('abs_fit_gap',diff,s&v),
                                 ('truth_separation',(d.target_plus-d.target_minus).to_numpy(),s),
                                 ('max_q',d.max_q.to_numpy(),s),
                                 ('mean_sign_pair_mse',((d.error_plus**2+d.error_minus**2)/2).to_numpy(),s&v),
                                 ('mse_plus',(d.error_plus**2).to_numpy(),s&v),
                                 ('mse_minus',(d.error_minus**2).to_numpy(),s&v)]:
                gb.directly('bump',dict(design=des,scope=scope,metric=label),x,mask)
            gb.rate('bump',dict(design=des,scope=scope,metric='identical_data'),m==0,s)
            gb.rate('bump',dict(design=des,scope=scope,metric='identical_fit'),diff==0,s&v)
        if des=='node':
            gb.directly('bump',dict(design=des,scope='all',metric='node_union_probability_lb'),d.node_union_probability_lb)
    return gb


POOL_KEYS=('design','baseline','dgp','method','scope','interval','metric','ratio')
POOL_TABLES=('geometry','design_contrasts','sensitivity','fits','fit_contrasts','coverage','coverage_contrasts','calibration')


def row_identity(row):
    return tuple(row.get(c) for c in POOL_KEYS)


def group_name(spec):
    return spec.name.rsplit('-',1)[0] if spec.family in ('sbm','ba') else spec.name


def make_pooled(group,rows):
    for (table,identity),grp in rows.items():
        assert len(grp)==3
        keys={c:v for c,v in zip(POOL_KEYS,identity) if v is not None}
        each=[x for x,_ in grp]
        x=np.array([r['estimate'] for r in each])
        if table=='fits' and keys['metric'] in ('rmse','factual_rmse'):
            p=float(np.sqrt(np.mean(x**2)))
            samples=np.sqrt(np.mean([b**2 for _,b in grp],axis=0))
        else:
            p=float(np.mean(x))
            samples=np.mean([b for _,b in grp],axis=0)
        a,b=bounds(samples)
        if not np.all(np.isfinite([r['lo'] for r in each])):
            a=b=np.nan
        # For bounded rates with an all-identical/near-boundary block, retain a
        # conservative stratified exact interval instead of a degenerate bootstrap.
        if all('numerator' in r for r in each) and any(
                min(r['numerator'],r['n']-r['numerator'])<10 for r in each):
            a,b=np.mean([clopper(r['numerator'],r['n'],.05/len(each)) for r in each],axis=0)
        elif keys['metric']=='success' and table=='design_contrasts':
            if any(r['discordant_plus']+r['discordant_minus']<10 for r in each):
                a,b=np.mean([discordance_bounds(r['discordant_plus'],r['discordant_minus'],r['R'],
                                                .05/len(each)) for r in each],axis=0)
        hw,ok=precision(keys['metric'],p,a,b)
        numerators={k:int(sum(r.get(k,0) for r in each)) for k in
                    ('R','n','numerator','n_joint','n_base','n_method') if all(k in r for r in each)}
        yield table,dict(group=group,**keys,estimate=p,lo=a,hi=b,half_width=hw,goal_met=ok,
                         seed_min=float(x.min()),seed_max=float(x.max()),n_graphs=len(each),**numerators)


def make_topology_contrasts(record):
    cells=[('degree_n2048','sbm-2048-64-80','sbm-2048-16-80'),
           ('degree_n4096','sbm-4096-64-80','sbm-4096-16-80'),
           ('size_d16','sbm-4096-16-80','sbm-2048-16-80'),
           ('size_d64','sbm-4096-64-80','sbm-2048-64-80'),
           ('locality_high_minus_low','sbm-4096-64-80','sbm-4096-64-30')]
    outputs=[]
    def contr(info,rr):
        est=np.mean([y for y,_,_,_ in rr]); z=np.mean([q for _,q,_,_ in rr],axis=0)
        l,h=bounds(z)
        if info['metric']=='success':
            flat=[r for _,_,a,b in rr for r in (a,b)]
            def sparse(r):
                if 'numerator' in r:
                    return min(r['numerator'],r['n']-r['numerator'])<10
                return r['discordant_plus']+r['discordant_minus']<10
            if any(map(sparse,flat)):
                alpha=.05/len(flat)
                def exact(r):
                    if 'numerator' in r:
                        return clopper(r['numerator'],r['n'],alpha)
                    return discordance_bounds(r['discordant_plus'],r['discordant_minus'],r['R'],alpha)
                ll,hh=np.asarray(list(map(exact,flat))).T
                l,h=np.mean(ll[::2]-hh[1::2]),np.mean(hh[::2]-ll[1::2])
        outputs.append(dict(info,estimate=est,lo=l,hi=h,seed_min=min(y for y,_,_,_ in rr),
                            seed_max=max(y for y,_,_,_ in rr)))
    for name,a,b in cells:
        if a not in record or b not in record:
            continue
        ka,kb=record[a],record[b]
        for k in ka.keys()&kb.keys():
            table,ident=k
            seed_a=sorted(ka[k],key=lambda x:x[0]['graph'])
            seed_b=sorted(kb[k],key=lambda x:x[0]['graph'])
            paired=[]
            keys={c:v for c,v in zip(POOL_KEYS,ident) if v is not None}
            info=dict(contrast=name,group=a,baseline_group=b,source=table,**keys)
            for (rowa,ba),(rowb,bb) in zip(seed_a,seed_b):
                s=rowa['graph'].rsplit('-',1)[1]
                assert rowb['graph'].endswith(s)
                rr=(rowa['estimate']-rowb['estimate'],ba-bb,rowa,rowb)
                paired.append(rr)
                contr(dict(info,graph_seed=s),[rr])
            contr(dict(info,graph_seed='equal_weight'),paired)
    return outputs


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=Path('build'))
    p.add_argument('--plan',type=Path,default=Path('primary_plan.json'))
    p.add_argument('--output',type=Path,default=Path('results/summary'))
    p.add_argument('--bootstrap',type=int,default=B_DEFAULT)
    p.add_argument('--bump-reps',type=int,default=3000)
    p.add_argument('--only',type=int,nargs='+',help='Summarize these graph indices; pool only complete synthetic panels')
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    plan=json.loads(args.plan.read_text())['graphs']
    tables=defaultdict(list)
    grouped=defaultdict(lambda:defaultdict(list))
    graph_names=[]; exemplars=[]
    selected={s.name for s in SPECS if args.only is None or s.id in args.only}
    expected=defaultdict(set)
    for s in SPECS:
        if s.family in ('sbm','ba'):
            expected[group_name(s)].add(s.name)
    pool_groups={g for g,ns in expected.items() if ns<=selected}
    for spec in SPECS:
        if args.only is not None and spec.id not in args.only:
            continue
        graph_names.append(spec.name)
        meta=json.loads((args.work/'topology'/f'topology.{spec.name}.json').read_text())
        for row in meta:
            row['group']=group_name(spec)
            row['cluster_sizes']=json.dumps(row['cluster_sizes'],separators=(',',':'))
            tables['topology'].append(row)
        if spec.family=='linked':
            db=load_shards(args.work/'bump','bump',spec.name)
            pipeline=analysis_bump(db,args.bump_reps,args.bootstrap)
        else:
            root=args.work/'primary'
            g,f=[load_shards(root,key,spec.name) for key in ('geometry','fits')]
            gc=load_shards(root,'exposure',spec.name)
            exemplars.append(gc)
            pipeline=analysis_graph(spec,g,f,plan[spec.name],args.bootstrap)
        for table,row,boot in pipeline.evaluate():
            if table=='crossings' and row['metric']=='crossing_exists':
                row['bootstrap_fraction_crossing']=float(boot.mean())
                row['lo']=row['hi']=np.nan
            row['group']=group_name(spec)
            row['graph_seed']=spec.graph_seed
            tables[table].append(row)
            if group_name(spec) in pool_groups and table in POOL_TABLES:
                grouped[group_name(spec)][table,row_identity(row)].append((row,boot.copy()))
        print(f'summarized {spec.name}',flush=True)
    if pool_groups:
        for group,rows in grouped.items():
            for table,row in make_pooled(group,rows):
                tables[f'pooled_{table}'].append(row)
        # Compare graph settings at fixed graph seed for common geometry/standard affine metrics.
        top=defaultdict(dict)
        for group,rs in grouped.items():
            for k,rows in rs.items():
                table,ident=k
                kw=dict(zip(POOL_KEYS,ident))
                if ((table=='geometry' and kw['metric'] in ('U','T2','success','upper_risk','qmean1','qmax1')) or (
                      table in ('fits','design_contrasts') and kw['dgp'] in ('affine','quadratic','cubic','geometry') and (
                          kw['method'] in ('affine',None) and kw['metric'] in ('mse','bias','U','T2','upper_risk','success')))):
                    top[group][k]=rows
        tables['topology_contrasts']=make_topology_contrasts(top)
    for name,rows in tables.items():
        frame=pd.DataFrame(rows)
        if not frame.empty:
            first=[k for k in ('group','graph','graph_seed','design','baseline','dgp','method','scope','interval',
                              'ratio','metric','estimate','lo','hi','R','n','n_base','n_joint') if k in frame]
            rest=[k for k in frame if k not in first]
            if name=='topology_contrasts':
                first=['contrast',*first]
                rest.remove('contrast')
                frame=frame.sort_values(first[:first.index('estimate')],kind='stable')
            frame[first+rest].to_csv(args.output/f'{name}.csv',index=False)
    if exemplars:
        pd.concat(exemplars).to_parquet(args.output/'exposure.parquet',index=False,compression='zstd')
    (args.output/'summary_run.json').write_text(json.dumps(dict(graphs=graph_names,bootstrap_reps=args.bootstrap,
        bootstrap_seed=BOOT_SEED, min_boot_success=MIN_BOOT_SUCCESS, ratios=RATIOS.tolist()),indent=2)+'\n')


if __name__=='__main__':
    with threadpool_limits(limits=4):
        main()
