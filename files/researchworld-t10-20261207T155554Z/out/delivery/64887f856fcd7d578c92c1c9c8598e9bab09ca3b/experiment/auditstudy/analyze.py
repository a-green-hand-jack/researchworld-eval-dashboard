"""All-draw matched reduction; replay from frozen validated per-case records."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy import stats
from .data import CELLS, DATA, R_HASH, digest, get_raw, mask, partition
from .run import METHODS, PRIMARY, CAP, SHARD, FINAL, canonical, numeric_env, code_inventory, pilot_config, shard_path, validate_shard
from .hg import AMBIG, CAP as CAPPED, CROSSED, EMPTY_BIN, CONSTANT, WALD_SINGULAR, BET_EMPTY, WALD_FALLBACK, NUMERIC

PEERS=('SRS-HG','SRS-HYPERMCI','PPI-BET','PPI-BET-BIN')
CONTRASTS=tuple((a,'LOCAL-HG') for a in METHODS if a!='LOCAL-HG')+(('PPI-BET','PPI-BET-BIN'),('PPI-PP-FPC','PPI-BIN-WALD'))
BOOT=4096
Z95=stats.norm.ppf(.975)


def table(path,rows):
    with path.open('w',newline='') as f:
        keys=list(dict.fromkeys(k for r in rows for k in r))
        w=csv.DictWriter(f,fieldnames=keys); w.writeheader(); w.writerows(rows)


def interval(x,q=.975):
    N=len(x); mu=float(np.mean(x)); sd=float(np.std(x,ddof=1))
    h=stats.t.ppf(q,N-1)*sd/np.sqrt(N)
    return mu,sd,mu-h,mu+h


def wilson(x,n):
    p=x/n; z2=Z95**2
    mid=(p+z2/(2*n))/(1+z2/n)
    hw=Z95/(1+z2/n)*np.sqrt(p*(1-p)/n+z2/(4*n*n))
    return max(0.,mid-hw),min(1.,mid+hw)


def collect(cfg,draws,cell,M,n,keys):
    parts={k:[] for k in keys}
    records=[]
    N=cfg['counts'][cell]
    for a in range(0,N,cfg['shard']):
        b=min(N,a+cfg['shard'])
        p=shard_path(draws,cell,a,b)
        with validate_shard(p,cell,a,b,cfg['fingerprint'],M,n) as x:
            records.append({'cell':cell,'start':a,'stop':b,'path':p.relative_to(draws).as_posix(),'sha256':digest(p),
                            'truth':int(x['truth']),'setup_s':float(x['setup_ns'])*1e-9,'warm_s':float(x['warm_ns'])*1e-9})
            for k in parts:
                parts[k].append(x[k])
    return {k:np.concatenate(v) for k,v in parts.items()},records


def freeze(pilot,data,tab,out):
    p=pilot_config()
    inputs={k+'.npz':v[2] for k,v in DATA.items()}; inputs['hyperMCI.R']=R_HASH
    tables={f.name:digest(f) for f in sorted(tab.glob('*.npz'))}
    rows={}; sds={}
    n_cpu=0.
    for c,spec in CELLS.items():
        n=spec['n']; M=spec.get('M',DATA.get(spec.get('dataset'),(None,None))[1])
        rows_c,_=collect(p,pilot,c,M,n,['fit','flags','ns','nodes'])
        w=np.diff(rows_c['fit'][:,:,:2],axis=2)[:,:,0]/M
        if c==PRIMARY:
            sds={peer:float(np.std(w[:,METHODS.index(peer)]-w[:,0],ddof=1)) for peer in PEERS}
        rows[c]={'draws':p['counts'][c],'total_method_wall_s':rows_c['ns'].sum()*1e-9,
                 'worst_draw_method_wall_s':rows_c['ns'].sum(axis=1).max()*1e-9,
                 'peak_nodes':int(rows_c['nodes'].max()),'arm_numeric_flags':int(np.count_nonzero(rows_c['flags']&NUMERIC))}
    primary_N=max(4000,int(np.ceil((stats.norm.ppf(.9875)*1.2*max(sds.values())/.001)**2)))
    counts={c:primary_N if c==PRIMARY else 4000 for c in CELLS}
    n_cpu=sum(rows[c]['total_method_wall_s']/rows[c]['draws']*N for c,N in counts.items())
    manifest={'namespace':FINAL,'counts':counts,'shard':SHARD,'cap':CAP,'methods':list(METHODS),
              'code':code_inventory(),'environment':numeric_env(),'tables':tables,'inputs':inputs,'alpha':.05,'gamma':.005,
              'primary':PRIMARY,'margin':.005,'relative_bootstrap':BOOT,'pilot_namespace':p['namespace'],
              'pilot':rows,'pilot_primary_paired_sd':sds,'precision_target':.001,
              'forecast_method_wall_s_sum':n_cpu,
              'forecast_halfwidths':{s:float(stats.norm.ppf(.9875)*1.2*v/np.sqrt(primary_N)) for s,v in sds.items()},
              'sensitivity':'Per-draw ideal width in [0, (M-n)/M] for any arm with AMBIG or CAP, exact recorded width otherwise.',
              'retry':'Retry missing/corrupt shards only under same fingerprint; never select draws/replace a valid shard.'}
    manifest['fingerprint']=hashlib.sha256(canonical(manifest)).hexdigest()
    out.write_text(json.dumps(manifest,indent=2)+'\n')


def bootstrap(w,points,cell):
    """Joint within-cell paired row resampling; separate namespace from SRS and pilot."""
    n=len(w)
    seed=int.from_bytes(hashlib.sha256(f'paired-bootstrap-v1/{cell}'.encode()).digest()[:16],'little')
    rng=np.random.Generator(np.random.PCG64(seed))
    ix=[(METHODS.index(a),METHODS.index(b)) for a,b in CONTRASTS]
    rel=np.full((BOOT,len(ix)),np.nan)
    ratio=np.full(BOOT,np.nan)
    for k in range(0,BOOT,64):
        bins=rng.integers(0,n,size=(64,n))
        means=w[bins].mean(axis=1)
        for j,(a,b) in enumerate(ix):
            rel[k:k+64,j]=np.divide(means[:,a]-means[:,b],means[:,a],out=np.full(64,np.nan),where=means[:,a]>0)
        v=points[bins].var(axis=1,ddof=1)
        ratio[k:k+64]=np.divide(v[:,1],v[:,0],out=np.full(64,np.nan),where=v[:,0]>0)
    return rel,ratio


def summarize(cfg,draws,out,data):
    out.mkdir(parents=True,exist_ok=True)
    cells=[]; methods=[]; paired=[]; ledger=[]
    read_expected=set(); read_actual=set(p.relative_to(draws).as_posix() for p in draws.glob('*/*.npz'))
    for c,spec in CELLS.items():
        n=spec['n']; M=spec.get('M',DATA.get(spec.get('dataset'),(None,None))[1]); N=cfg['counts'][c]
        read_expected.update(shard_path(draws,c,i,min(N,i+cfg['shard'])).relative_to(draws).as_posix() for i in range(0,N,cfg['shard']))
    if read_expected!=read_actual:
        raise ValueError(f'missing: {read_expected-read_actual}; extra: {read_actual-read_expected}')
    for c,spec in CELLS.items():
        s,y,lineage=get_raw(c,data); M,n,K=len(s),spec['n'],int(y.sum())
        b,cut=partition(s,spec['partition']); M1=int(b.sum())
        raw_cov=float(np.mean((y-y.mean())*(s-s.mean())))
        vy=float(y.var()); vs=float(s.var())
        bins_ex=float(b.mean()*(1-b.mean())*(y[b].mean()-y[~b].mean())**2) if M1 else 0.
        raw_ex=raw_cov**2/vs if vs else 0.
        d,shards=collect(cfg,draws,c,M,n,['idx','fit','flags','ns','nodes','cover','below','above','bin_counts','rep'])
        ledger.extend(shards)
        if any(r['truth']!=K for r in shards):
            raise ValueError(f'{c}: frame truth mismatch')
        # Independently replay the ordered masks and verify sufficient-statistic rows.
        expected_ids=np.array([mask(M,n,cfg['namespace'],c,int(r)) for r in d['rep']])
        np.testing.assert_array_equal(d['idx'],expected_ids)
        sampled_y=y[expected_ids]; sampled_bin=b[expected_ids]
        n1=sampled_bin.sum(axis=1); x1=(sampled_y*sampled_bin).sum(axis=1)
        np.testing.assert_array_equal(d['bin_counts'],np.column_stack((n-n1,n1,sampled_y.sum(axis=1)-x1,x1)))
        N=len(d['rep'])
        record=dict(cell=c,M=M,n=n,K=K,prevalence=K/M,planned_draws=cfg['counts'][c],actual_draws=N,
                    seed_namespace=cfg['namespace'],fingerprint=cfg['fingerprint'],bin_low_inclusive_cut=cut,
                    M0=M-M1,M1=M1,K0=int(y[~b].sum()),K1=int(y[b].sum()),score_distinct=len(np.unique(s)),
                    n_sampled_zero_either_bin=int(np.count_nonzero(np.min(d['bin_counts'][:,:2],axis=1)==0)),
                    n_sampled_at_most_one_either_bin=int(np.count_nonzero(np.min(d['bin_counts'][:,:2],axis=1)<=1)),
                    frame_var_y=vy,frame_var_s=vs,frame_cov_y_s=raw_cov,raw_expl_var=raw_ex,between_bin_var=bins_ex,
                    predicted_raw_reference_relative_width_gain=1-np.sqrt((vy-bins_ex)/(vy-raw_ex)) if vy>raw_ex else None,
                    setup_s=shards[0]['setup_s'],warm_s=shards[0]['warm_s'],**lineage)
        cells.append(record)
        f=d['flags']; w=(d['fit'][:,:,1]-d['fit'][:,:,0])/M
        points=d['fit'][:,:,2]; feasible_span=(M-n)/M
        numer=(f&NUMERIC)!=0
        for j,name in enumerate(METHODS):
            r=dict(cell=c,method=name,formula_class='exact' if j<7 else 'Wald (approximate)',
                   draws=N,mean_width=w[:,j].mean(),sd_width=w[:,j].std(ddof=1), median_width=np.median(w[:,j]),
                   mean_method_wall_ms=d['ns'][:,j].mean()*1e-6, p95_method_wall_ms=np.quantile(d['ns'][:,j],.95)*1e-6,
                   mean_profile_nodes=d['nodes'][:,j].mean(),max_profile_nodes=d['nodes'][:,j].max())
            for status in ['cover','below','above']:
                count=int(d[status][:,j].sum()); lo,hi=wilson(count,N)
                r.update({f'{status}_count':count,f'{status}_rate':count/N,f'{status}_wilson_lo':lo,f'{status}_wilson_hi':hi})
            r['p_exact_binomial_deficit_nominal_pointwise']=stats.binom.cdf(r['cover_count'],N,.95)
            pj=points[:,j]; good=np.isfinite(pj)
            r['point_defined_draws']=int(good.sum())
            r['point_mean_unclipped']=float(pj[good].mean()) if good.any() else None
            r['point_var_unclipped']=float(pj[good].var(ddof=1)) if good.sum()>1 else None
            for flag,flagname in [(AMBIG,'ambiguous'),(CAPPED,'cap'),(CROSSED,'crossed'),(EMPTY_BIN,'empty_bin'),
                    (CONSTANT,'constant'),(WALD_SINGULAR,'wald_singular'),(BET_EMPTY,'bet_empty'),
                    (NUMERIC,'numerical_widening_possible'),(WALD_FALLBACK,'wald_undefined_variance'),
                    (CROSSED|BET_EMPTY|WALD_FALLBACK,'full_fallback')]:
                r[flagname+'_count']=int(np.count_nonzero(f[:,j]&flag))
                r[flagname+'_rate']=r[flagname+'_count']/N
            x=d['bin_counts'][:,2:].sum(axis=1)
            r['full_feasibility_count']=int(np.sum((d['fit'][:,j,0]==x)&(d['fit'][:,j,1]==x+M-n)))
            methods.append(r)
        ra,bi=METHODS.index('PPI-PP-FPC'),METHODS.index('PPI-BIN-WALD')
        pt=points[:,[ra,bi]]
        assert np.isfinite(pt).all(), 'signal contrast requires all-draw point estimates'
        boot,rv=bootstrap(w,pt,c); v=pt.var(axis=0,ddof=1)
        record.update(raw_wald_point_var=v[0],binned_wald_point_var=v[1],
                      binned_to_raw_point_var_ratio=v[1]/v[0] if v[0] else None,
                      point_var_ratio_ci_lo=np.nanquantile(rv,.025),point_var_ratio_ci_hi=np.nanquantile(rv,.975))
        for j,(ma,mb) in enumerate(CONTRASTS):
            a,b=METHODS.index(ma),METHODS.index(mb)
            primary = c==PRIMARY and ma in PEERS and mb=='LOCAL-HG'
            D=w[:,a]-w[:,b]
            m,sd,lo,hi=interval(D)
            upper=interval(D,.9875)[3] if primary else None
            # Conservative bound without assuming that an ambiguous crossed case is monotone
            # relative to the ideal crossed-endpoints fallback. All draws are retained.
            L=np.where(numer[:,a],0.,w[:,a])-np.where(numer[:,b],feasible_span,w[:,b])
            U=np.where(numer[:,a],feasible_span,w[:,a])-np.where(numer[:,b],0.,w[:,b])
            lmean,_,llo,lhi=interval(L); umean,_,ulo,uhi=interval(U)
            rr=boot[:,j]; qlo,qhi=np.nanquantile(rr,[.025,.975])
            paired.append(dict(cell=c,method_a=ma,method_b=mb,positive_means='method_b is narrower',n_pairs=N,
                               paired_draw_id=f'{cfg["namespace"]}/{c}/0..{N-1}',primary=primary,
                               mean_width_a=float(w[:,a].mean()),mean_width_b=float(w[:,b].mean()),
                               mean_diff=m,sd_diff=sd,lo95=lo,hi95=hi,upper98p75=upper,
                               relative_gain=m/w[:,a].mean() if w[:,a].mean() else None,
                               relative_lo95=qlo,relative_hi95=qhi,bootstrap_repeats=BOOT,
                               numerical_a=int(numer[:,a].sum()),numerical_b=int(numer[:,b].sum()),
                               sensitivity_lower_mean=lmean,sensitivity_l_lo95=llo,sensitivity_l_hi95=lhi,
                               sensitivity_upper_mean=umean,sensitivity_u_lo95=ulo,sensitivity_u_hi95=uhi,
                               sensitivity_u_upper98p75=interval(U,.9875)[3] if primary else None))
    table(out/'cells.csv',cells); table(out/'methods.csv',methods)
    table(out/'contrasts.csv',paired); table(out/'shard_ledger.csv',ledger)


if __name__=='__main__':
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='action',required=True)
    f=sub.add_parser('freeze'); f.add_argument('--pilot',type=Path,required=True); f.add_argument('--table-dir',type=Path,required=True)
    s=sub.add_parser('summarize'); s.add_argument('--draws',type=Path,required=True); s.add_argument('--config',type=Path,required=True)
    for z in (f,s):
        z.add_argument('--data-dir',type=Path,required=True); z.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if a.action=='freeze':
        freeze(a.pilot,a.data_dir,a.table_dir,a.out)
    else:
        cfg=json.loads(a.config.read_text()); fp=cfg.pop('fingerprint')
        assert hashlib.sha256(canonical(cfg)).hexdigest()==fp
        cfg['fingerprint']=fp
        for name,h in cfg['inputs'].items():
            if name.endswith('.npz') and digest(a.data_dir/name)!=h:
                raise ValueError(f'input mismatch: {name}')
        summarize(cfg,a.draws,a.out,a.data_dir)
