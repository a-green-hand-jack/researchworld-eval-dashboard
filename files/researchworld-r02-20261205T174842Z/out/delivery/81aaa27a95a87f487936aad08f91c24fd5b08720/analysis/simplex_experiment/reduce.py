"""Validate shard completeness, then produce analysis-owned evidence tables."""
import argparse
import json
from pathlib import Path
from collections import defaultdict
from itertools import product
import platform
import resource
import time
import numpy as np
import pandas as pd
from .inference import (PRIMARY, SECONDARY, POINTWISE, ALPHA_SMOOTH, ALPHA_CONSTANT,
                        GRID_METHODS, PRIMARY_NS, PRIMARY_COMPS,
                        PRIMARY_WORLDS, primary_cell, policy_ci, coverage_difference,
                        interval, paired, add, binomial_interval, pair_feature, max_t, covered,
                        key, envelope, negative_decision)
from .policies import BETAS, NS, RADII, robust, extremes
from .oracle import TARGETS, store
from .run import sha, NP_REGTEST, NP_BETA, FIRST_CHECK, write_json
from .worlds import PI, DIMS, WORLD_NAMES, rng

CONTRASTS = [('quota',m) for m in (*PRIMARY_COMPS,'two_stage','pooled_density','pooled_tv')]
CONTRASTS += [('weighted_offset','weighted_raw'),('rank_lattice','quota'),('rank_lattice','weighted_offset')]


def expected_policies():
    ans = {key(m,b) for m,b in product(GRID_METHODS,BETAS)}
    ans |= {key(m,90,r) for m,r in product(('quota','weighted_raw'),RADII)}
    return ans | {key('two_stage'),key('rank_lattice')}


def beta_fit_eligible(alpha):
    """No positive-mass context may have a constant density score on a face."""
    a=np.asarray(alpha,dtype=float)
    return not any(np.any(np.all(chunk.reshape(4,d)==1.,axis=1))
                   for chunk,d in zip(np.split(a,4*np.cumsum(DIMS)[:-1]),DIMS))


def load(root,smoke,manifest=None):
    shards = sorted(root.glob('**/complete.json'))
    if not shards:
        raise ValueError(f'no completed shards: {root}')
    rows,fits,audits,desc = [],[],[],[]
    for stat in shards:
        cfg = json.loads(stat.read_text())
        if cfg['phase'] != ('smoke' if smoke else 'main'):
            raise ValueError('phase contamination')
        if manifest is not None and (cfg['namespace']!=manifest['production_namespace'] or
                                     cfg['packages']!=manifest['environment']):
            raise ValueError('shard namespace/environment drift from production manifest')
        for name,vals in cfg['files'].items():
            path=stat.parent/name
            if vals['bytes']!=path.stat().st_size or vals['sha256']!=sha(path):
                raise ValueError(f'content digest mismatch: {path}')
        r=pd.read_parquet(stat.parent/'replicates.parquet')
        f=pd.read_parquet(stat.parent/'fits.parquet')
        if len(r)!=cfg['n_rows'] or list(f['rep'])!=list(range(cfg['rep_start'],cfg['rep_stop'])):
            raise ValueError('replicate intervals and rows disagree')
        rows.append(r)
        fits.append(f)
        if cfg['n_audit']:
            a=pd.read_parquet(stat.parent/'iid_audit.parquet')
            if len(a)!=cfg['n_audit']:
                raise ValueError('audit row count mismatch')
            audits.append(a)
        desc.append(cfg|{'path':str(stat.parent.relative_to(root))})
    main=pd.concat(rows,ignore_index=True)
    proper=pd.concat(fits,ignore_index=True)
    if proper.duplicated(['world','rep']).any():
        raise ValueError('duplicated fitted replicate')
    if main.duplicated(['world','rep','n_cal','method','beta','rho_design']).any():
        raise ValueError('duplicated policy row')
    eligibility=proper[['world','rep']].copy()
    eligibility['beta_fit_continuous']=proper['alpha'].map(beta_fit_eligible)
    # Join validation matters: a missing or duplicate fit may not silently
    # reduce an ostensibly paired diagnostic denominator.
    main=main.merge(eligibility,on=['world','rep'],how='left',validate='many_to_one')
    if main['beta_fit_continuous'].isna().any():
        raise ValueError('missing fitted model for a realized-fit diagnostic')
    keys=['world','n_cal','method','beta','rho_design']
    ds=defaultdict(dict)
    for (w,n,m,b,r),g in main.groupby(keys,sort=True):
        ds[w,n][m,b,r]=g.set_index('rep').sort_index()
    if not smoke and set(ds)!=set(product(WORLD_NAMES,NS)):
        raise ValueError('incomplete world/count matrix')
    run_reps={}
    for (w,n),d in ds.items():
        if set(d)!=expected_policies():
            raise ValueError(f'incomplete policy matrix in {w}, n={n}')
        expected=proper['rep'][proper['world']==w].sort_values().to_numpy()
        for p,rr in d.items():
            if not np.array_equal(rr.index.to_numpy(),expected) or len(rr)<2:
                raise ValueError(f'incomplete matched replicate structure: {w},{n},{p}')
        run_reps[w]=len(expected)
        if not np.array_equal(expected,np.arange(len(expected))):
            raise ValueError('gaps or nonzero start in replicate keys')
    if not smoke and (manifest is None or set(run_reps.values())!={manifest['outer_replicates']}):
        raise ValueError('frozen common replicate count was not maintained')
    if audits:
        audits=pd.concat(audits,ignore_index=True)
        if audits.duplicated(keys+['rep','target']).any():
            raise ValueError('duplicated independent-audit row')
        for _,g in audits.groupby(keys+['target']):
            if not np.array_equal(np.sort(g['rep']),np.arange(min(run_reps[g.iloc[0]['world']],FIRST_CHECK))):
                raise ValueError('incomplete independent-audit row')
    else:
        audits=pd.DataFrame()
    if not smoke:
        expected_audit = set()
        for w,n,m,target in product(PRIMARY_WORLDS,PRIMARY_NS,(*GRID_METHODS,'two_stage','rank_lattice'),range(4)):
            expected_audit.add((w,n,*key(m),target))
        if set(audits[keys+['target']].itertuples(index=False,name=None))!=expected_audit:
            raise ValueError('incomplete independent shifted-draw matrix')
    return ds,audits,desc,run_reps


def point_policy_rows(w,n,k,sub,ci):
    m,b,r=k
    radius_set={30} if b!=90 else set(RADII) if (m in ('pooled_density','pooled_tv','strict') or
                                               (m=='quota' and r==30)) else {30 if r==-1 else r}
    for rho in sorted(radius_set):
        row=dict(world=w,n_cal=n,method=m,beta=b,rho_design=r,rho_eval=rho,n_outer=len(sub),
                 interval_family=ci.family)
        for g in range(3):
            add(row,f'c{g}',ci.face[:,g])
            add(row,f'v{g}',ci.volume[:,g])
        add(row,'reference',ci.reference)
        add(row,'robust',robust(ci.face,rho))
        add(row,'burden',ci.burden)
        add(row,'repriced',ci.repriced)
        for metric,flag in zip(('c0','c1','c2','v0','v1','v2','burden','repriced','reference'),ci.constant):
            row[f'{metric}_constant_sample']=bool(flag)
        candidates=np.flatnonzero(ci.face[1]<=ci.face[2].min()+1e-14)
        row['possible_worst_faces']='|'.join(map(str,candidates))
        row['unique_worst_face']=int(candidates[0]) if len(candidates)==1 else None
        row['outer_coverage_precision_ok']=np.max(np.abs(robust(ci.face,rho)[1:] - robust(ci.face,rho)[0])) <= .01
        yield row


def nominal_rows(w,n,d,cis,critical):
    for m,comp in CONTRASTS:
        a,b=key(m),key(comp)
        x,y=d[a],d[b]
        joint=(critical is not None and m=='quota' and comp in PRIMARY_COMPS)
        if joint:
            ac,bc=cis[a].face,cis[b].face
            gaps=interval(pair_feature(x,y),critical=critical)
        else:
            ac=interval(covered(x),multiple=11,bounds=(0.,1.))
            bc=interval(covered(y),multiple=11,bounds=(0.,1.))
            gaps=interval(pair_feature(x,y),multiple=11)
        diffc=coverage_difference(ac,bc,30,gaps[:,2:5])
        q=dict(world=w,n_cal=n,method=m,comparator=comp,beta=90,rho_eval=30,
               n_outer=len(x),interval_family=PRIMARY if joint else SECONDARY)
        add(q,'delta_burden',gaps[:,0])
        add(q,'delta_repriced',gaps[:,1])
        add(q,'delta_robust',diffc)
        add(q,'robust_method',robust(ac,30))
        add(q,'robust_comparator',robust(bc,30))
        q['gap_precision_ok']=max(abs(gaps[0,0]-gaps[1,0]),abs(gaps[0,0]-gaps[2,0]))<=.01
        q['burden_decision']=negative_decision(gaps[:,0],.02)
        yield q


def attained_rows(w,n,cis,n_outer):
    points,matched=[],[]
    cell={}
    for m in GRID_METHODS:
        bands=[cis[key(m,b)] for b in BETAS]
        face=np.stack([b.face for b in bands],axis=1)
        burden=np.stack([b.burden for b in bands],axis=1)
        for target in TARGETS:
            caps=robust(face,30)
            vals,lam,plam,support=envelope(face,burden,target)
            row=dict(world=w,n_cal=n,method=m,rho_eval=30,target=target,n_outer=n_outer,
                     interval_family=bands[0].family,support=support,
                     n_grid=len(BETAS),n_grid_point=int((caps[0]>=target).sum()),
                     n_grid_lower=int((caps[1]>=target).sum()))
            add(row,'burden',vals)
            for label,mix in [('point',lam),('pessimistic',plam)]:
                row[label+'_mix']=(None if mix is None else '|'.join(f'{b}:{z:.17g}' for b,z in zip(BETAS,mix) if z>0))
                risk=(None,)*3 if mix is None else robust(np.einsum('ijk,j->ik',face,mix),30)
                add(row,label+'_robust',risk)
                add(row,label+'_slack',[None if z is None else z-target for z in risk])
            cell[m,target]=row
            points.append(row)
    for target in (.90,.92):
        for a,b in [('quota',m) for m in PRIMARY_COMPS]+[('weighted_offset','weighted_raw')]:
            x,y=cell[a,target],cell[b,target]
            val=None if x['burden'] is None or y['burden'] is None else x['burden']-y['burden']
            lo=None if x['burden_lo'] is None or y['burden_hi'] is None else x['burden_lo']-y['burden_hi']
            hi=None if x['burden_hi'] is None or y['burden_lo'] is None else x['burden_hi']-y['burden_lo']
            q=dict(world=w,n_cal=n,method=a,comparator=b,target=target,rho_eval=30,n_outer=n_outer,
                   interval_family=x['interval_family'],support_method=x['support'],support_comparator=y['support'],
                   both_verified=x['support']==y['support']=='verified')
            add(q,'gap',[val,lo,hi])
            q['burden_decision']=negative_decision([val,lo,hi],.02) if q['both_verified'] else 'unverified'
            for which,row in [('method',x),('comparator',y)]:
                for label in ('point','pessimistic'):
                    for metric in ('robust','slack'):
                        add(q,f'{which}_{label}_{metric}',[row[f'{label}_{metric}{s}'] for s in ('','_lo','_hi')])
            for label in ('point','pessimistic'):
                q[f'both_{label}_within_equal_slack'] = all(
                    row[f'{label}_slack_lo'] is not None and row[f'{label}_slack_lo']>=-1e-9
                    and row[f'{label}_slack_hi']<=.01 for row in (x,y))
            matched.append(q)
    return points,matched


def rank_rows(w,n,method,d):
    c=covered(d)
    ranks=covered(d,'k').astype(int)
    ns=covered(d,'n').astype(int)
    u=ranks/(ns+1)
    a=covered(d,'a')
    has_quota=method!='rank_lattice'
    out=[]
    assert np.all(robust(u,30)>=.90-1e-13)
    for g in range(3):
        q=dict(world=w,n_cal=n,method=method,beta=90,rho_eval=30,face=g,n_outer=len(d),
               interval_family='descriptive_and_pointwise_95',n_matches_mean=ns[:,g].mean(),
               n_matches_p10=np.quantile(ns[:,g],.10),n_matches_median=np.median(ns[:,g]),
               n_matches_p90=np.quantile(ns[:,g],.90),min_count=ns[:,g].min(),max_count=ns[:,g].max())
        add(q,'quota',interval(a[:,g],bounds=(0.,1.)) if has_quota else (None,)*3)
        add(q,'rounded_quota',interval(u[:,g],bounds=(0.,1.)))
        add(q,'face_burden',interval(covered(d,'v')[:,g],bounds=(0.,1.)))
        add(q,'face_coverage',interval(c[:,g],bounds=(0.,1.)))
        add(q,'tune_face_proxy',interval(covered(d,'tune_v')[:,g],bounds=(0.,1.)))
        add(q,'coverage_minus_rank',interval(c[:,g]-u[:,g]))
        add(q,'rounded_face_slack',interval(u[:,g]-a[:,g],bounds=(0.,1.)) if has_quota else (None,)*3)
        full=ranks[:,g]==ns[:,g]+1
        add(q,'full',binomial_interval(int(full.sum()),len(d)))
        add(q,'empty',binomial_interval(int((ranks[:,g]==0).sum()),len(d)))
        add(q,'planned_full',binomial_interval(int((a[:,g]==1).sum()),len(d)) if has_quota else (None,)*3)
        add(q,'fallback',binomial_interval(int((full & (a[:,g]<1) & (a[:,g]>0)).sum()),len(d)) if has_quota else (None,)*3)
        add(q,'rounded_robust_slack',interval(robust(u,30)-.90,bounds=(0.,.10)))
        add(q,'rounding_added_robust',interval(robust(u,30)-robust(a,30),bounds=(0.,1.)) if has_quota else (None,)*3)
        q['fixed_robust_rank_lower_bound']=robust(u.mean(axis=0),30)
        out.append(q)
    return out


def paired_rank_row(w,n,lattice,quota):
    """Paired diagnostics of the count-only intervention, at focal beta/rho."""
    cs=[f'n{g}' for g in range(3)]
    if np.any(paired(lattice,quota,cs)):
        raise ValueError('lattice and quota have different face counts on the same prefix')
    counts=covered(quota,'n')
    lt=covered(lattice,'k')
    qt=covered(quota,'k')
    if not np.all(np.isfinite(lt) & np.isfinite(qt)):
        raise ValueError('paired rank diagnostics require two rank-defined policies')
    lu,qu=lt/(counts+1),qt/(counts+1)
    dv=paired(lattice,quota,['v0','v1','v2'])
    dc=paired(lattice,quota,['c0','c1','c2'])
    metrics=np.c_[dv,dv.mean(axis=1),robust(lu,30)-robust(qu,30),lu[:,2]-qu[:,2],dc[:,2]]
    # Seven paired t intervals, plus two exact discordance intervals per face.
    n_stats=13
    intervals=interval(metrics,multiple=n_stats)
    row=dict(world=w,n_cal=n,method='rank_lattice',comparator='quota',beta=90,rho_eval=30,
             n_outer=len(quota),interval_family=SECONDARY)
    names=['delta_v0','delta_v1','delta_v2','delta_burden','delta_rounded_robust_slack',
           'delta_rare_rounded_quota','delta_rare_coverage']
    for i,name in enumerate(names):
        add(row,name,intervals[:,i])
    for g in range(3):
        lf=lt[:,g]==counts[:,g]+1
        qf=qt[:,g]==counts[:,g]+1
        gained=binomial_interval(int(np.sum(lf & ~qf)),len(quota),multiple=n_stats)
        lost=binomial_interval(int(np.sum(qf & ~lf)),len(quota),multiple=n_stats)
        add(row,f'delta_full{g}',[gained[0]-lost[0],gained[1]-lost[2],gained[2]-lost[1]])
        row[f'full_gained{g}']=int(np.sum(lf & ~qf))
        row[f'full_removed{g}']=int(np.sum(qf & ~lf))
    return row


def beta_coverage(w,n,m,d):
    r=covered(d,'k').astype(int)
    ns=covered(d,'n').astype(int)
    gen=rng(701,WORLD_NAMES.index(w),n,('strict','quota','rank_lattice').index(m))
    alpha=np.maximum(1,r)
    beta=np.maximum(1,ns+1-r)
    c=gen.beta(alpha[:,None],beta[:,None],size=(len(d),NP_BETA,3))
    c=np.where(r[:,None]==0,0,np.where(r[:,None]==ns[:,None]+1,1,c))
    return robust(c,30),robust(gen.binomial(NP_REGTEST,c)/NP_REGTEST,30)


def realized_rows(w,n,m,d):
    obs=robust(covered(d),30)
    continuous=d['beta_fit_continuous'].to_numpy(bool) if m in ('strict','quota','rank_lattice') else np.zeros(len(d),dtype=bool)
    n_eligible=int(continuous.sum())
    compare=n_eligible>=2
    eobs=obs[continuous]
    if compare:
        latent,measured=beta_coverage(w,n,m,d.iloc[continuous])
    row=dict(world=w,n_cal=n,method=m,beta=90,rho_eval=30,n_outer=len(d),
             n_test_per_face=NP_REGTEST,interval_family=POINTWISE,
             test_plugin_downward_bias_bound=.30*np.sqrt(np.log(3)/(2*NP_REGTEST)),
             beta_n_eligible=n_eligible,beta_draws_per_outer=NP_BETA if compare else 0)
    add(row,'realized_mean',interval(obs,bounds=(0.,1.)))
    add(row,'realized_eligible_mean',interval(eobs,bounds=(0.,1.)) if compare else (None,)*3)
    add(row,'beta_latent_mean',interval(latent.mean(axis=1),bounds=(0.,1.)) if compare else (None,)*3)
    add(row,'beta_measured_mean',interval(measured.mean(axis=1),bounds=(0.,1.)) if compare else (None,)*3)
    add(row,'observed_minus_beta_measured_mean',interval(eobs-measured.mean(axis=1)) if compare else (None,)*3)
    for p in (.05,.10,.50,.90,.95):
        for label,x in [('observed',obs),('observed_eligible',eobs if compare else None),
                        ('beta_latent',latent if compare else None),('beta_measured',measured if compare else None)]:
            row[f'{label}_p{int(p*100):02}']=np.quantile(x,p) if x is not None else None
    ecdf=[]
    for value in sorted(set([.90,*[i/100 for i in range(65,101)]])):
        q={k:row[k] for k in ['world','n_cal','method','beta','rho_eval','n_outer','beta_n_eligible','interval_family']}
        q['threshold']=value
        hits=obs<=value
        add(q,'observed_cdf',binomial_interval(int(hits.sum()),len(d)))
        add(q,'observed_eligible_cdf',binomial_interval(int(hits[continuous].sum()),n_eligible) if compare else (None,)*3)
        add(q,'beta_latent_cdf',interval((latent<=value).mean(axis=1),bounds=(0.,1.)) if compare else (None,)*3)
        add(q,'beta_measured_cdf',interval((measured<=value).mean(axis=1),bounds=(0.,1.)) if compare else (None,)*3)
        add(q,'cdf_gap',interval(hits[continuous]-(measured<=value).mean(axis=1)) if compare else (None,)*3)
        ecdf.append(q)
    return row,ecdf


def mc_rows(w,n,k,d):
    d=d.dropna(subset=['c_high0','v_high0'])
    if not len(d):
        return
    m,b,r=k
    for lo,hi,what in [('c_low','c','test'),('c','c_high','test'),('v','v_high','probe')]:
        a,z=covered(d,lo),covered(d,hi)
        nn={'c_low':1024,'c':4096,'c_high':16384,'v':2048,'v_high':4096}
        q=dict(world=w,n_cal=n,method=m,beta=b,rho_design=r,rho_eval=30,n_outer=len(d),
               varied=what,low_size=nn[lo],high_size=nn[hi],interval_family=SECONDARY)
        dif=interval(z-a,multiple=10)
        for g in range(3):
            add(q,f'face{g}_delta',dif[:,g])
        add(q,'realized_delta',interval(robust(z,30)-robust(a,30),multiple=10) if what=='test' else (None,)*3)
        add(q,'fixed_delta',coverage_difference(interval(z,multiple=15,bounds=(0.,1.)),
            interval(a,multiple=15,bounds=(0.,1.)),30,interval((z-a)@extremes(30).T,multiple=15))
            if what=='test' else (None,)*3)
        q['interval_family']='secondary_per_metric_within_row_95' # not joint across all reported metrics
        add(q,'burden_delta',interval((z-a).mean(axis=1)) if what=='probe' else (None,)*3)
        yield q


def shift_row(w,n,k,d):
    g=d['shift_c2'].to_numpy()
    c=covered(d)
    q=extremes(30)[2]
    row=dict(world=w,n_cal=n,method=k[0],beta=k[1],rho_design=k[2],rho_eval=30,
             n_outer=len(d),target='rare_face_extreme',interval_family=SECONDARY)
    add(row,'invariant',interval(c@q,multiple=4,bounds=(0.,1.)))
    add(row,'shifted',interval(c@q+q[2]*(g-c[:,2]),multiple=4,bounds=(0.,1.)))
    add(row,'shift_minus_invariant',interval(q[2]*(g-c[:,2]),multiple=4))
    add(row,'rare_face_coverage_change',interval(g-c[:,2],multiple=4))
    return row


def independent_audit(a):
    keys=['world','n_cal','method','beta','rho_design','target']
    rows=[]
    if a.empty:
        return rows
    for values,d in a.groupby(keys,sort=True):
        q=dict(zip(keys,values))
        q.update(dict(n_outer=len(d),n_iid=int(d['n_iid'].iloc[0]),interval_family=SECONDARY))
        iid=d['covered_iid']/d['n_iid']
        strat=d['stratified']
        add(q,'iid',interval(iid,multiple=3,bounds=(0.,1.)))
        add(q,'stratified',interval(strat,multiple=3,bounds=(0.,1.)))
        add(q,'iid_minus_stratified',interval(iid-strat,multiple=3))
        rows.append(q)
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--smoke',action='store_true')
    parser.add_argument('--manifest',type=Path,help='Required frozen manifest unless --smoke')
    args=parser.parse_args()
    if not args.smoke and args.manifest is None:
        parser.error('production reduction requires --manifest')
    manifest=None if args.manifest is None else json.loads(args.manifest.read_text())
    if manifest is not None and (manifest['n_cal']!=list(NS) or manifest['beta']!=list(BETAS) or
                                 manifest['rho']!=list(RADII) or manifest['worlds']!=list(WORLD_NAMES)):
        raise ValueError('compiled matrix differs from the frozen manifest')
    args.out.mkdir(parents=True,exist_ok=False)
    utc,cpu=time.monotonic(),time.process_time()
    ds,a,shards,counts=load(args.source,args.smoke,manifest)
    critical=max_t(ds) if not args.smoke else None
    ans=defaultdict(list)
    ans['shift_audit']=independent_audit(a)
    for (w,n),d in sorted(ds.items()):
        cr=critical if primary_cell(w,n) else None
        cis={k:policy_ci(v,cr if k[2] in (30,-1) else None,
                         len(GRID_METHODS)*len(BETAS)*9 if k[0] in GRID_METHODS and k[2] in (30,-1) else None)
             for k,v in d.items()}
        for k,v in d.items():
            ans['policy'].extend(point_policy_rows(w,n,k,v,cis[k]))
            if w in PRIMARY_WORLDS and n in PRIMARY_NS and k[2] in (30,-1):
                ans['mc_size'].extend(mc_rows(w,n,k,v))
            if v['shift_c2'].notna().all():
                ans['within_face_shift'].append(shift_row(w,n,k,v))
        ans['nominal'].extend(nominal_rows(w,n,d,cis,cr))
        ans['rank_contrasts'].append(paired_rank_row(w,n,d[key('rank_lattice')],d[key('quota')]))
        points,matched=attained_rows(w,n,cis,counts[w])
        ans['attained'].extend(points)
        ans['matched'].extend(matched)
        for m in (*GRID_METHODS,'two_stage','rank_lattice'):
            p=d[key(m)]
            r,dist=realized_rows(w,n,m,p)
            ans['realized'].append(r)
            ans['realized_ecdf'].extend(dist)
            if m in ('quota','strict','rank_lattice'):
                ans['rank'].extend(rank_rows(w,n,m,p))
        print(f'reduced {w}, n={n}, outer={counts[w]}',flush=True)
    for name,rows in sorted(ans.items()):
        if rows:
            store(args.out/f'{name}.csv',rows)
    write_json(args.out/'complete.json',dict(world_reps=counts,max_t_draws=4096,
               primary_critical=None if critical is None else critical.critical,
               primary_family_coordinates=None if critical is None else critical.dimensions,
               regular_alpha=ALPHA_SMOOTH,constant_sample_alpha=ALPHA_CONSTANT,
               phase='smoke' if args.smoke else 'main',
               manifest_sha256=sha(args.manifest) if args.manifest is not None else None,
               runtime=dict(wall_s=time.monotonic()-utc,cpu_s=time.process_time()-cpu,
                            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,worker=platform.machine()),
               pandas=pd.__version__,shards=shards,
               files={p.name:dict(sha256=sha(p),bytes=p.stat().st_size) for p in args.out.iterdir()}))


if __name__=='__main__':
    main()
