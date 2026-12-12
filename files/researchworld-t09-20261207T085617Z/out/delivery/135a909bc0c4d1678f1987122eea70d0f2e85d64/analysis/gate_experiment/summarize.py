"""Deterministic tables from a collected ledger; each row states its case scope."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from .run import read_plan
from .graphs import sha
from .estimators import CANDIDATES, METHODS
from .inference import (adjudicate,bounded,independent_rmse_delta,mc_interval,mean,quantile,rmse_delta,
                        threshold_interval,weights)
import numpy as np
import pandas as pd
from scipy.special import logsumexp

CORE = ('raw','affine','cubic','ls_prop3','cv_plugin','full_ht','hajek_075')
META = ('clusters','effective_clusters','intracluster_edge_fraction','log10_max_weight_full',
        'log10_max_weight_frac','zero_propensity_full','zero_propensity_frac','expected_n_full_total',
        'expected_n_frac_total','iid_log10_noise_mse_floor_full')


def sl(row, name=''):
    return {name+k:v for k,v in row.items()}


def pull(rows, name):
    return [b[name].to_numpy() for b in rows]


def risk_rows(rows, method, meta, offered, key):
    es = pull(rows,'error'); sq=[x*x for x in es]; n=sum(len(x) for x in es)
    b=mc_interval(es); mse=mc_interval(sq)
    q=quantile([abs(x) for x in es],[.5,.95,.99]); rr=float(np.sqrt(mse['estimate']))
    top=np.concatenate(sq); tmp=np.concatenate([a/(len(a)*len(sq)) for a in sq])
    boundary = quantile(sq,[.99])[0]
    out=dict(**key,method=method,offered=offered,replays=n,graphs=len(rows),truth=mean(pull(rows,'truth')),
             native_n=int(sum(x.native.sum() for x in rows)),native_rate=mean(pull(rows,'native')),
             fallback_affine_n=sum((x.fallback=='affine').sum() for x in rows),
             fallback_raw_n=sum((x.fallback=='raw').sum() for x in rows),fallback_zero_n=sum((x.fallback=='zero').sum() for x in rows),
             rank_deficient_n=sum((x['rank']<x['columns']).sum() for x in rows) if any(x['rank'].notna().any() for x in rows) else None,
             rmse=rr,rmse_lo=np.sqrt(max(0,mse['lo'])) if mse['lo'] is not None else None,
             rmse_hi=np.sqrt(max(0,mse['hi'])) if mse['hi'] is not None else None,
             sd=np.sqrt(max(0,rr*rr-b['estimate']**2)),abs_median=q[0],abs_p95=q[1],abs_p99=q[2],
             abs_max=quantile([abs(x) for x in es],[1])[0],
             mse_share_cases_at_or_above_p99=tmp[top>=boundary].sum()/mse['estimate'] if mse['estimate'] else 0.,
             **sl(b,'bias_'),**sl(mse,'mse_'))
    if method=='full_ht':
        # Optional iid lower bound for the all-design repeated-experiment MSE,
        # not a replay sample or an estimand on conditional common success.
        if key['cohort']=='all' and key['dgp']!='cubic_correlated':
            unit = np.log(10)
            logs = [a['iid_log10_noise_mse_floor_full']*unit for a in meta]
            out['analytic_iid_ht_noise_mse_floor_log10'] = float((logsumexp(logs)-np.log(len(meta)))/unit)
    if method!='cv_plugin':
        cb=pull(rows,'conditional_bias'); cv=pull(rows,'noise_var'); cr=pull(rows,'conditional_mse')
        mb=mean(cb); mb2=mean([x*x for x in cb]); mv=mean(cv)
        out.update(mean_conditional_bias=mb, marginal_systematic_bias_sq=mb**2, assignment_bias_variance=max(0,mb2-mb**2),
                   mean_conditional_bias_sq=mb2,mean_conditional_noise_var=mv,
                   **sl(mc_interval(cr),'integrated_mse_'))
    else:
        out.update(mean_node_cv_mse=mean(pull(rows,'cv_mse')))
    for k in ('rank','contrast_residual','condition'):
        incl=[x[k].dropna().to_numpy() for x in rows if x[k].notna().any()]
        if incl:
            out[f'{k}_min']=float(min(a.min() for a in incl)); out[f'{k}_max']=float(max(a.max() for a in incl))
    return out


def _two_methods(rows_a, rows_b, alpha=.05, independence=False):
    xa=pull(rows_a,'error'); xb=pull(rows_b,'error'); a=[x*x for x in xa]; b=[x*x for x in xb]
    if independence:
        ms=mc_interval(a+b,alpha,np.r_[weights(a),weights(b,-1)])
        rm=independent_rmse_delta(a,b,alpha)
    else:
        for x,y in zip(rows_a,rows_b):
            assert np.array_equal(x.replay,y.replay)
        ms=mc_interval([x-y for x,y in zip(a,b)],alpha)
        rm=rmse_delta(a,b,alpha=alpha)
    out=dict(**sl(ms,'mse_diff_'),**sl(rm,'rmse_diff_'))
    if rows_a[0].conditional_mse.notna().all() and rows_b[0].conditional_mse.notna().all():
        ca=pull(rows_a,'conditional_mse'); cb=pull(rows_b,'conditional_mse')
        integ=(mc_interval(ca+cb,alpha,np.r_[weights(ca),weights(cb,-1)]) if independence else
               mc_interval([x-y for x,y in zip(ca,cb)],alpha))
        out.update(sl(integ,'integrated_diff_'))
    return out


def panel_name(spec):
    return spec['graph'] if spec['family']=='public' else f'{spec["family"]}_{spec["d"]:02d}'


class Ledgers:
    def __init__(self, dest):
        self.dest=dest
        self.plan=read_plan(dest/'plan.json')
        self.manifest=json.loads((dest/'manifest.json').read_text())
        assert self.manifest['fingerprint']['plan_sha256']==sha(dest/'plan.json')
        self.config={g['graph']:g for g in self.plan['graphs']}
        self.panels={}
        self.data={}
        for sp in self.plan['graphs']:
            g=sp['graph']; pane=panel_name(sp)
            self.panels.setdefault(pane,[]).append(g)
            self.data[g]={k:pd.read_parquet(dest/'ledger'/g/(k+'.parquet'))
                          for k in ('loss','support','tail','curve')}
            l=self.data[g]['loss']
            self.data[g]['grouped_loss']={name:rows.sort_values('replay') for name,rows in l.groupby(['design','dgp','method'])}
            self.data[g]['grouped_support']={name:rows.sort_values('replay') for name,rows in self.data[g]['support'].groupby('design')}
            self.data[g]['grouped_tail']={name:rows.sort_values('replay') for name,rows in self.data[g]['tail'].groupby(['design','pair'])}
        self.meta=self.manifest['graphs']
        self.results=defaultdict(list)

    def take(self, gs, k, idx):
        return [self.data[g]['grouped_'+k][idx] for g in gs]

    def levels(self):
        return [(p,'panel',gs) for p,gs in self.panels.items()]+[(g,'graph',[g]) for g in self.data]

    def push(self, name, rows):
        self.results[name].append(rows)

    def absolute(self):
        for name,scope,gs in self.levels():
            for dgp_key in sorted({(d,dp) for d,dp,m in self.data[gs[0]]['grouped_loss']}):
                d,dgp=dgp_key
                meta=[self.meta[g]['designs'][d] for g in gs]
                fit={m:self.take(gs,'loss',(d,dgp,m)) for m in METHODS}
                success=[np.logical_and.reduce([fit[m][i].native.to_numpy() for m in CORE]) for i in range(len(gs))]
                offered=sum(x['replays'] for x in meta)
                for m,full in fit.items():
                    for cohort in ('all','common_native'):
                        t=full if cohort=='all' else [x[mask] for x,mask in zip(full,success)]
                        eligible=[x for x in t if len(x)]
                        key=dict(panel=name,scope=scope,design=d,dgp=dgp,cohort=cohort)
                        if eligible:
                            use_meta=[mm for rr,mm in zip(t,meta) if len(rr)]
                            self.push('accuracy',risk_rows(eligible,m,use_meta,offered,key))
                        else:
                            self.push('accuracy',dict(**key,method=m,offered=offered,replays=0,graphs=0,native_n=0))
                if scope!='panel':
                    continue
                for m in METHODS:
                    if m=='affine':
                        continue
                    for cohort in ('all','pair_native'):
                        ra,rb=fit[m],fit['affine']
                        if cohort=='pair_native':
                            mask=[a.native.to_numpy() & b.native.to_numpy() for a,b in zip(ra,rb)]
                            ra,rb=[a[z] for a,z in zip(ra,mask) if z.any()],[b[z] for b,z in zip(rb,mask) if z.any()]
                        key=dict(panel=name,design=d,dgp=dgp,cohort=cohort,method_A=m,method_B='affine',
                                 graph_strata=len(ra), offered=offered)
                        if not ra:
                            self.push('method_contrasts',dict(**key,mse_diff_n=0)); continue
                        self.push('method_contrasts',dict(**key,**_two_methods(ra,rb)))

    def density(self):
        for d,order in ((8,('affine','cubic')),(48,('cubic','affine'))):
            pn=f'dispersed_{d:02d}'; gs=self.panels[pn]
            a,b=[self.take(gs,'loss',('node','cubic_truth',m)) for m in order]
            out=_two_methods(a,b,alpha=.025)
            integ={x:out['integrated_diff_'+x] for x in ('estimate','lo','hi')}
            self.push('density_primary',dict(panel=pn,degree=d,design='node',dgp='cubic_truth',cohort='all',
                                             method_A=order[0],method_B=order[1],margin=.05,
                                             decision=adjudicate(integ,.05),**out))

    def paired_diagnostics(self):
        """Outline v0.2 contrasts on complete, replay-keyed cubic-truth cases."""
        dgp = 'cubic_truth'

        def fit_pair(g, design):
            a,b = (self.data[g]['grouped_loss'][design,dgp,m] for m in ('affine','cubic'))
            roster = np.arange(self.config[g]['reps'][design])
            for arm in (a,b):
                if not np.array_equal(arm.replay.to_numpy(),roster) or not arm.graph.eq(g).all():
                    raise ValueError(f'Incomplete or duplicate replay roster: {g}/{design}')
            if not np.array_equal(a.wave_sha256.to_numpy(),b.wave_sha256.to_numpy()):
                raise ValueError(f'Fits did not share a wave: {g}/{design}')
            return a,b

        settings = dict(dgp=dgp,cohort='all',scope='panel',interval='stratified_satterthwaite_t',pairing='paired_within_graph')
        for degree in (8,48):
            panel = f'dispersed_{degree:02d}'
            real = defaultdict(list); integrated = defaultdict(list)
            for g in self.panels[panel]:
                for name,arm in zip(('affine','cubic'),fit_pair(g,'node')):
                    real[name].append(arm.error.to_numpy()**2)
                    integrated[name].append(arm.conditional_mse.to_numpy())
            order = ('affine','cubic') if degree==8 else ('cubic','affine')
            for m,b in (('affine',None),('cubic',None),order):
                r,i = real[m],integrated[m]
                if b:
                    r=[x-y for x,y in zip(r,real[b])]
                    i=[x-y for x,y in zip(i,integrated[b])]
                stat=mc_interval([x-y for x,y in zip(r,i)])
                self.push('density_calibration',dict(panel=panel,degree=degree,design='node',**settings,
                          kind='oriented_contrast' if b else 'single_method',method_A=m,method_B=b,
                          realized_mse=mean(r),integrated_mse=mean(i),**stat))

        panel = 'assortative_48'
        a,b = 'aligned','shuffled'
        aa,bb = [],[]
        for g in self.panels[panel]:
            x,y = fit_pair(g,a),fit_pair(g,b)
            if not np.array_equal(x[0].replay.to_numpy(),y[0].replay.to_numpy()):
                raise ValueError(f'Designs did not share replay indices: {g}')
            aa.append(x[0].conditional_mse.to_numpy()-x[1].conditional_mse.to_numpy())
            bb.append(y[0].conditional_mse.to_numpy()-y[1].conditional_mse.to_numpy())
        self.push('design_interaction',dict(panel=panel,design_A=a,design_B=b,method_A='affine',method_B='cubic',
                  **settings,design_A_mse_diff=mean(aa),design_B_mse_diff=mean(bb),
                  **mc_interval([x-y for x,y in zip(aa,bb)])))

    def curvature(self):
        for pn,scope,gs in self.levels():
            if self.data[gs[0]]['curve'].empty:
                continue
            support=self.take(gs,'support','node')
            elig=[x[x.threshold_native] for x in support if x.threshold_native.any()]
            native=threshold_interval(pull(elig,'native_A'),pull(elig,'native_B')) if elig else dict(n=0)
            self.push('threshold',dict(panel=pn,scope=scope,design='node',offered=sum(len(x) for x in support),
                                 graphs_with_native=len(elig),max_nested_relative_error=max(x.nested_relative_error.max() for x in elig) if elig else None,
                                 **sl(native,'ratio_')))
            blocks=[{tuple(k):f.sort_values('replay') for k,f in self.data[g]['curve'].groupby(['g','sigma'])} for g in gs]
            for g,sigma in blocks[0]:
                x=[b[g,sigma] for b in blocks]
                delta=mc_interval(pull([a.assign(delta=a.affine_risk-a.cubic_risk) for a in x],'delta'))
                real=mc_interval([a.affine_error.to_numpy()**2-a.cubic_error.to_numpy()**2 for a in x])
                self.push('curvature',dict(panel=pn,scope=scope,g=g,sigma=sigma,cohort='all',design='node',truth=1.,
                    **{name:mean(pull(x,name)) for name in ('affine_risk','cubic_risk','affine_var','cubic_var','affine_bias','cubic_bias')},
                    **sl(delta,'affine_minus_cubic_integrated_'),**sl(real,'affine_minus_cubic_realized_')))

    def support(self):
        for pn,scope,gs in self.levels():
            for d in self.config[gs[0]]['designs']:
                rows=self.take(gs,'support',d); n=[self.meta[g]['n'] for g in gs]
                k=dict(panel=pn,scope=scope,design=d,replays=sum(len(x) for x in rows),graphs=len(gs))
                vals={s:mean(pull(rows,s)) for s in ['exposure_mean','exposure_sd','pooled_active','full_t','full_c','frac_t','frac_c']}
                vals.update(affine_noise_sd_median=quantile(pull(rows,'affine_noise_sd'),[.5])[0],
                            cubic_noise_sd_median=quantile(pull(rows,'cubic_noise_sd'),[.5])[0],
                            residualized_s2_sd_mean=np.mean([r.resid_s2_sd.mean() for r in rows]),
                            residualized_s3_sd_mean=np.mean([r.resid_s3_sd.mean() for r in rows]),
                            full_zero_event_replays=sum(((r.full_t+r.full_c)==0).sum() for r in rows),
                            frac_missing_arm_replays=sum(((r.frac_t*r.frac_c)==0).sum() for r in rows),
                            full_missing_arm_replays=sum(((r.full_t*r.full_c)==0).sum() for r in rows),
                            threshold_native_replays=sum(r.threshold_native.sum() for r in rows))
                for u in ('arm0','arm1'):
                    for side in ('low_tail','high_tail','exposure_mean','exposure_sd'):
                        vals[f'{u}_{side}']=mean([a[f'{u}_{side}'].dropna().to_numpy() for a in rows])
                    vals[f'{u}_high_tail_of_arm']=mean([(a[f'{u}_high_tail']/a[f'{u}_n']).dropna().to_numpy() for a in rows])
                    vals[f'{u}_low_tail_of_arm']=mean([(a[f'{u}_low_tail']/a[f'{u}_n']).dropna().to_numpy() for a in rows])
                vals['pooled_active_of_n']=mean([(a.pooled_active/z).to_numpy() for a,z in zip(rows,n)])
                vals['gated_active_of_n']=mean([((a.arm0_low_tail+a.arm1_high_tail)/z).to_numpy() for a,z in zip(rows,n)])
                for m in META:
                    v=[self.meta[g]['designs'][d][m] for g in gs]
                    vals.update({m+'_mean':np.mean(v),m+'_min':min(v),m+'_max':max(v)})
                self.push('support',dict(**k,**vals))
        for p,gs in self.panels.items():
            if 'aligned' not in self.config[gs[0]]['designs']:
                continue
            for da,db in (('aligned','shuffled'),('aligned','node')):
                a=self.take(gs,'support',da); b=self.take(gs,'support',db)
                assert all(np.array_equal(x.replay,y.replay) for x,y in zip(a,b))
                for name,f in (
                    ('pooled_active_of_n',lambda x,n:x.pooled_active/n),
                    ('gated_active_of_n',lambda x,n:(x.arm0_low_tail+x.arm1_high_tail)/n),
                    ('exposure_sd',lambda x,n:x.exposure_sd),
                    ('arm1_minus_arm0_exposure_mean',lambda x,n:x.arm1_exposure_mean-x.arm0_exposure_mean),
                    ('affine_noise_sd',lambda x,n:x.affine_noise_sd),('cubic_noise_sd',lambda x,n:x.cubic_noise_sd),
                    ('residualized_cubic_sd',lambda x,n:x.resid_s3_sd),
                ):
                    diff=[f(x,self.meta[g]['n']).to_numpy()-f(y,self.meta[g]['n']).to_numpy() for g,x,y in zip(gs,a,b)]
                    incl=[x[np.isfinite(x)] for x in diff if np.isfinite(x).any()]
                    result=mc_interval(incl) if incl else dict(n=0,estimate=None,lo=None,hi=None,level=.95)
                    self.push('support_contrasts',dict(panel=p,design_A=da,design_B=db,metric=name,
                                   offered=sum(len(x) for x in a),pairing='paired_within_graph',**result))
        for g in ('stanford3','snap'):
            if g not in self.data:
                continue
            x=self.data[g]['grouped_support']['node']
            xn=x[x.degree_signed_share.notna()]
            for i,bin_meta in enumerate(self.meta[g]['degree_bins']):
                row=dict(graph=g,design='node',degree_bin=i,replays=len(xn),offered=len(x),**bin_meta)
                for stat in ('signed_share','squared_share','gram_share','bias_plus','bias_minus'):
                    y=xn['degree_'+stat].dropna()
                    if len(y):
                        row.update(sl(mc_interval([np.stack(y)[:,i]]),stat+'_'))
                self.push('degree_bins',row)

    def designs(self):
        for p,gs in self.panels.items():
            ds=self.config[gs[0]]['designs']
            if len(ds)<3:
                continue
            for a,b in (('shuffled','aligned'),('node','aligned'),('node','shuffled')):
                common={k[1] for k in self.data[gs[0]]['grouped_loss'] if k[0]==a}&{k[1] for k in self.data[gs[0]]['grouped_loss'] if k[0]==b}
                for dp in sorted(common):
                    for m in METHODS:
                        aa=self.take(gs,'loss',(a,dp,m)); bb=self.take(gs,'loss',(b,dp,m))
                        self.push('design_contrasts',dict(panel_A=p,panel_B=p,design_A=a,design_B=b,method=m,dgp=dp,
                                                         pairing='paired_within_graph',cohort='all',**_two_methods(aa,bb)))
        for d in (8,48):
            a,b=f'assortative_{d:02d}',f'dispersed_{d:02d}'
            if a not in self.panels or b not in self.panels:
                continue
            for dp in ('affine_truth','cubic_truth'):
                for m in METHODS:
                    aa=self.take(self.panels[a],'loss',('node',dp,m)); bb=self.take(self.panels[b],'loss',('node',dp,m))
                    self.push('design_contrasts',dict(panel_A=a,panel_B=b,design_A='node',design_B='node',method=m,dgp=dp,
                                                     pairing='independent_graph_strata',cohort='all',**_two_methods(aa,bb,independence=True)))
        for p,gs in self.panels.items():
            if not self.config[gs[0]].get('stress'):
                continue
            for d in self.config[gs[0]]['designs']:
                for m in ('affine','cubic','twohop','ls_prop3'):
                    sw=self.take(gs,'loss',(d,'cubic_correlated',m)); iid=self.take(gs,'loss',(d,'cubic_truth',m))
                    cv=pull(sw,'noise_var'); iv=pull(iid,'noise_var')
                    assert all(np.allclose(x.conditional_bias,y.conditional_bias,rtol=0,atol=1e-12) for x,y in zip(sw,iid))
                    self.push('covariance_stress',dict(panel=p,design=d,method=m,correlated_noise_var=mean(cv),iid_noise_var=mean(iv),
                                                      **sl(mc_interval([a-b for a,b in zip(cv,iv)]),'noise_var_diff_'),
                                                      **_two_methods(sw,iid)))

    def overlap(self):
        for name,scope,gs in self.levels():
            for d,p in sorted(self.data[gs[0]]['grouped_tail']):
                x=self.take(gs,'tail',(d,p)); e=bounded(pull(x,'overlap'),.05,[1]*len(gs),limits=(0,1))
                f=bounded(pull(x,'no_activation'),.05,[1]*len(gs),limits=(0,1))
                aa=[self.meta[g]['designs'][d]['pair_floors'][p] for g in gs]
                gap=aa[0]['gap']; assert all(x['gap']==gap for x in aa)
                levels=dict(panel=name,scope=scope,design=d,pair=p,gap=gap,**sl(e,'overlap_'),**sl(f,'no_activation_'),
                            **{c:np.mean([q[c] for q in aa]) for c in ('union_floor','jensen_floor','expected_active','expected_squared_shift')},
                            **{'risk_floor_'+k:e[k]*gap**2/4 for k in ('estimate','lo','hi')},
                            **{'rmse_floor_'+k:np.sqrt(e[k])*abs(gap)/2 for k in ('estimate','lo','hi')},
                            active_mean=mean(pull(x,'active')),active_high_mean=mean(pull(x,'active_high')),
                            no_activation_count=int(sum(a.no_activation.sum() for a in x)),
                            blind_cv_equal_n=int(sum(a.blind_cv_choice_equal.eq(True).sum() for a in x)),
                            blind_cv_max_estimate_diff=max([0.]+[a.blind_cv_estimate_diff.abs().max() for a in x if a.no_activation.any()]))
                self.push('overlap',levels)
        for pair in ('pooled','gated'):
            a,b='dispersed_48','dispersed_08'
            xa=self.take(self.panels[a],'tail',('node',pair)); xb=self.take(self.panels[b],'tail',('node',pair))
            x,y=pull(xa,'overlap'),pull(xb,'overlap')
            w=np.r_[weights(x),weights(y,-1)]; primary=pair=='pooled'
            v=bounded(x+y,.025 if primary else .05,[1]*len(w),w,certified=primary,limits=(-1,1))
            self.push('overlap_contrasts',dict(contrast='dense_minus_sparse',panel_A=a,panel_B=b,design_A='node',design_B='node',
                        pair=pair,pair_A=pair,pair_B=pair,comparison='independent_graph_strata',primary=primary,
                        n_A=sum(len(a) for a in x),n_B=sum(len(b) for b in y),margin=.20 if primary else None,
                        decision=adjudicate(v,.20) if primary else None,**v))
        for pane,gs in self.panels.items():
            if 'aligned' not in self.config[gs[0]]['designs']:
                continue
            for pair in ('pooled','gated'):
                xa=self.take(gs,'tail',('shuffled',pair)); xb=self.take(gs,'tail',('aligned',pair))
                x,y=pull(xa,'overlap'),pull(xb,'overlap'); primary=pane=='assortative_48' and pair=='pooled'
                assert all(np.array_equal(a.replay,b.replay) for a,b in zip(xa,xb))
                v=bounded([a-b for a,b in zip(x,y)],.025 if primary else .05,[2]*len(x),certified=primary,limits=(-1,1))
                self.push('overlap_contrasts',dict(contrast='shuffled_minus_aligned',panel_A=pane,panel_B=pane,
                            design_A='shuffled',design_B='aligned',pair=pair,pair_A=pair,pair_B=pair,
                            comparison='paired_within_graph',primary=primary,n_A=sum(len(a) for a in x),n_B=sum(len(b) for b in y),
                            margin=.20 if primary else None,decision=adjudicate(v,.20) if primary else None,**v))
            if pane not in ('stanford3','snap'):
                continue
            xa=self.take(gs,'tail',('node','high')); xb=self.take(gs,'tail',('node','uniform'))
            a,b=xa[0],xb[0]; assert np.array_equal(a.replay,b.replay) and np.allclose(a.gap,b.gap,atol=1e-14)
            v=bounded([a.overlap.to_numpy()-b.overlap.to_numpy()],.05,[2],limits=(-1,1))
            self.push('overlap_contrasts',dict(contrast='high_minus_uniform_equal_gap',panel_A=pane,panel_B=pane,
                        design_A='node',design_B='node',pair='equal_gap',pair_A='high',pair_B='uniform',
                        comparison='paired_same_assignment',target_gap=float(a.gap.iloc[0]),primary=False,
                        n_A=len(a),n_B=len(b),margin=None,decision=None,**v))

    def cv(self):
        for p,gs in self.panels.items():
            for d,dp,m in sorted(self.data[gs[0]]['grouped_loss']):
                if m!='cv_plugin':
                    continue
                x=self.take(gs,'loss',(d,dp,m)); rng=[f.cv_choice.to_numpy().astype(int) for f in x]
                cv=pull(x,'cv_mse')
                total=sum(len(a) for a in rng)
                for i,(basis,alpha) in enumerate(CANDIDATES):
                    flags=[a==i for a in rng]
                    n=sum(a.sum() for a in flags)
                    self.push('cv_selection',dict(panel=p,design=d,dgp=dp,candidate_id=i,basis=basis,alpha=alpha,
                                                  chosen_n=n,replays=total,chosen_rate=mean(flags),
                                                  mean_selected_cv_mse=mean(cv)))

    def export(self, output, pilot_check=False):
        self.absolute(); self.curvature(); self.support(); self.designs(); self.cv()
        if not pilot_check:
            assert self.plan['phase']==2
            self.density(); self.overlap(); self.paired_diagnostics()
        output.mkdir(parents=True,exist_ok=True)
        for k,rows in self.results.items():
            pd.DataFrame.from_records(rows).to_csv(output/(k+'.csv'),index=False,float_format='%.17g')
        print({k:len(rows) for k,rows in sorted(self.results.items())})


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--ledger',type=Path,required=True); cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--pilot-check',action='store_true')
    a=cli.parse_args(); Ledgers(a.ledger).export(a.out,a.pilot_check)
