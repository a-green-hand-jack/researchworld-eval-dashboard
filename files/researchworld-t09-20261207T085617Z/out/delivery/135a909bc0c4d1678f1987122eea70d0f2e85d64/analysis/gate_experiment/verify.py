"""Independent audit of exact exported keys, selected replay fields, and primary statistics."""
import argparse
import csv
import json
import math
from pathlib import Path

from .run import read_plan, expected, SCHEMAS, validate_keys, write_json
from .graphs import make_graph, rng, sha, ROOT, STREAMS
from .design import Design
from .simulation import replay
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import t, binom


def repeated_case_reads(pilot, confirm, output):
    """Scope of strict auditor: reads for study sizing (not nodal within-wave CV)."""
    def rows(config):
        for graph in config['graphs']:
            for d,n in graph['reps'].items():
                for r in range(n):
                    g=f'{config["phase"]}:{graph["key"]}:{r}'
                    yield dict(group=g,unit=f'{g}:{d}')
    development=list(rows(pilot)); evaluation=list(rows(confirm));
    assert pilot['phase']==1 and confirm['phase']==2 and {m['unit'] for m in development}.isdisjoint(m['unit'] for m in evaluation)
    d=list(m['unit'] for m in development); e=list(m['unit'] for m in evaluation)
    write_json(output,dict(scopes=[dict(id='study-protocol',members=dict(fit=[],select=development,calibrate=[],evaluate=evaluation),
                    reads=[dict(id='pilot-collect-and-size',phase='select',units=d),
                           dict(id='commit-plan',phase='lock',units=[]),
                           dict(id='collect-score-confirmation',phase='evaluate',units=e)])]))


def _row_key(row, k):
    cols = {'loss':('dgp','method'), 'cv':('dgp',), 'curve':('g','sigma'), 'tail':('pair',), 'support':()}
    return tuple(row[c] for c in ('graph','design','replay')+cols[k])


def _assert_replay_value(a, b):
    if a==b:
        return 0.
    if type(a) is list and type(b) is list:
        return max(_assert_replay_value(x,y) for x,y in zip(a,b,strict=True))
    if isinstance(a,float) and isinstance(b,float) and abs(a-b)<=1e-10+1e-11*max(abs(a),abs(b)):
        return abs(a-b)
    raise ValueError(f'Non-deterministic scientific field: {a} != {b}')


def rate_entries(support, n, phase, graph_key, revision):
    for r in support:
        prefix=f'{phase}:{graph_key}:{r["replay"]}'
        stream=STREAMS['node' if r['design']=='node' else 'cluster']
        for kind,num,den in [
            ('pooled_active',r['pooled_active'],n),
            ('gated_active',r['arm0_low_tail']+r['arm1_high_tail'],n),
            ('full_exposure_nonempty',int(r['full_t']+r['full_c']>0),1),
        ]:
            yield dict(cell=f'{r["graph"]}/{r["design"]}/{kind}',replicate=str(r['replay']),
                       block=prefix,seed=f'{ROOT}:{prefix}:{stream}',revision=revision,status='ok',
                       numerator=num,denominator=den,value=num/den,na_reason='')


def rate_plan(config, chosen=None):
    rows=[]; minima={}
    for sp in config['graphs']:
        for d,n in sp['reps'].items():
            ids=range(n) if chosen is None else chosen.get((sp['graph'],d),[])
            for kind in ('pooled_active','gated_active','full_exposure_nonempty'):
                c=f'{sp["graph"]}/{d}/{kind}'
                if not ids:
                    continue
                minima[c]=len(ids)
                for r in ids:
                    prefix=f'{config["phase"]}:{sp["key"]}:{r}'
                    stream=STREAMS['node' if d=='node' else 'cluster']
                    rows.append(dict(cell=c,replicate=str(r),block=prefix,seed=f'{ROOT}:{prefix}:{stream}'))
    return dict(revision=config['source_sha256'],min_blocks=minima,rows=rows)


def rates_csv(dest, rows):
    with dest.open('w') as f:
        w=csv.DictWriter(f,fieldnames=['cell','replicate','block','seed','revision','status','numerator','denominator','value','na_reason'])
        w.writeheader(); w.writerows(rows)


def check_data(base, graph_dir, work, replay_spots=True):
    p=read_plan(base/'plan.json'); manifest=json.loads((base/'manifest.json').read_text())
    assert sha(base/'plan.json')==manifest['fingerprint']['plan_sha256']
    if replay_spots and graph_dir is None:
        raise ValueError('--data required for computational spot checks')
    nchecked=0; worst=0.; scalars=0; raw_rows=0
    rates=[]; replay_rates=[]; spot_rates=[]; chosen={}; chosen_details=[]
    for g in p['graphs']:
        gn=g['graph']; files=base/'ledger'/gn
        meta=manifest['graphs'][gn]; release={}
        for k in SCHEMAS:
            st=files/(k+'.parquet'); rec=manifest['files'][str(st.relative_to(base))]
            if sha(st)!=rec['sha256'] or st.stat().st_size!=rec['bytes']:
                raise ValueError(f'Digest/length mismatch: {st}')
            tbl=pq.read_table(st)
            keys=set()
            for d, nr in g['reps'].items():
                keys |= expected(g,d,0,nr)[k]
            validate_keys(k,tbl,keys)
            raw_rows += len(tbl)
            release[k]=tbl
        loss=release['loss'].to_pandas()
        groups=loss.groupby(['design','dgp','replay'])
        assert groups.wave_sha256.nunique().eq(1).all() and groups.truth.nunique().eq(1).all()
        assert np.isfinite(loss[['truth','estimate','error']]).all().all()
        np.testing.assert_allclose(loss.error,loss.estimate-loss.truth,rtol=1e-13,atol=1e-13)
        fixed=loss[loss.method!='cv_plugin']; flex=loss[loss.method=='cv_plugin']
        assert flex[['conditional_mse','noise_var','conditional_bias']].isna().all().all()
        assert np.isfinite(fixed[['conditional_mse','noise_var','conditional_bias']]).all().all()
        assert np.all(fixed.noise_var>=0)
        np.testing.assert_allclose(fixed.conditional_mse,fixed.conditional_bias**2+fixed.noise_var,rtol=1e-12,atol=1e-13)
        assert loss.native.eq(loss.fallback=='native').all()
        sup=release['support'].to_pandas()
        tails=release['tail'].to_pandas()
        assert ((tails.overlap>=0)&(tails.overlap<=1)).all()
        assert (tails.no_activation==(tails.active==0)).all()
        no=tails[tails.no_activation]; assert no.overlap.eq(1).all() and no.blind_cv_choice_equal.all()
        assert (no.blind_cv_estimate_diff.abs()<=1e-10).all() and (no.blind_cv_mse_diff.abs()<=1e-12).all()
        assert (sup.arm0_n+sup.arm1_n).eq(meta['n']).all()
        assert (sup.arm0_low_tail+sup.arm1_low_tail+sup.arm0_high_tail+sup.arm1_high_tail).eq(sup.pooled_active).all()
        assert len(loss[(loss.method=='full_ht') & loss.native]) == len(release['cv'])
        if 'aligned' in g['designs']:
            assert meta['designs']['aligned']['cluster_sizes']==meta['designs']['shuffled']['cluster_sizes']
        rates.extend(rate_entries(release['support'].to_pylist(),meta['n'],p['phase'],g['key'],p['source_sha256']))
        if not replay_spots:
            continue
        graph=make_graph(g,p['phase'],graph_dir)
        got=graph.describe()
        for attr in ('input_n','n','edges','topology_sha256','degree_bins','top_half_n'):
            assert got[attr]==meta[attr],(gn,attr)
        for i,d in enumerate(g['designs']):
            assert got['designs'][d]['partition_sha256']==meta['designs'][d]['partition_sha256']
            D=Design(graph,d)
            r=int(rng(p['phase'],g['key'],i,'audit').integers(g['reps'][d])); chosen[gn,d]=[r]
            actual=replay(D,p['phase'],g,r); nchecked+=1
            chosen_details.append(dict(graph=gn,design=d,replay=r))
            for k in SCHEMAS:
                data=release[k].to_pandas()
                orig=release[k].filter((data.design==d).to_numpy() & (data.replay==r).to_numpy()).to_pylist()
                a={_row_key(x,k):x for x in orig}; b={_row_key(x,k):x for x in actual[k]}
                assert a.keys()==b.keys()
                for x in a:
                    assert a[x].keys()==b[x].keys()
                    for c in a[x]:
                        worst=max(worst,_assert_replay_value(a[x][c],b[x][c])); scalars+=1
                if k=='support':
                    replay_rates.extend(rate_entries(actual[k],meta['n'],p['phase'],g['key'],p['source_sha256']))
                    spot_rates.extend(rate_entries(orig,meta['n'],p['phase'],g['key'],p['source_sha256']))
    work.mkdir(parents=True,exist_ok=True)
    rates_csv(work/'rates.csv',rates); write_json(work/'rate-plan.json',rate_plan(p))
    if replay_spots:
        rates_csv(work/'replayed-spot-rates.csv',replay_rates); rates_csv(work/'spot-rates.csv',spot_rates)
        write_json(work/'spot-rate-plan.json',rate_plan(p,chosen))
    return dict(ledger_sha256=sha(base/'manifest.json'),checked_rows=raw_rows,checked_cases=manifest['total_replays'],
                spot_replayed_cases=nchecked,spot_replay_cases=chosen_details,spot_field_comparisons=scalars,
                spot_max_absolute_field_difference=worst,rate_rows=len(rates))


def independent_primary(base, summary):
    p=json.loads((base/'plan.json').read_text()); dens=pd.read_csv(summary/'density_primary.csv'); tails=pd.read_csv(summary/'overlap_contrasts.csv')
    result={}
    for deg,direction in ((8,1),(48,-1)):
        m,v,ns=[],[],[]
        for g in p['graphs']:
            if g['family']!='dispersed' or g['d']!=deg:
                continue
            def errors(method):
                a=pd.read_parquet(base/'ledger'/g['graph']/'loss.parquet',filters=[('design','==','node'),('dgp','==','cubic_truth'),('method','==',method)])
                a=a.sort_values('replay'); assert len(a)==g['reps']['node']
                return a.conditional_bias.to_numpy()**2+a.noise_var.to_numpy()
            delta=direction*(errors('affine')-errors('cubic')); n=len(delta)
            ns.append(n); m.append(sum(delta)/n); v.append(np.var(delta,ddof=1)/n)
        v=np.array(v)/len(v)**2
        point=sum(m)/len(m); df=sum(v)**2/sum(vi**2/(n-1) for vi,n in zip(v,ns)); half=t.ppf(.9875,df)*math.sqrt(sum(v))
        a=dens[dens.degree==deg].iloc[0]
        np.testing.assert_allclose([point,point-half,point+half,sum(ns)],
               a[['integrated_diff_estimate','integrated_diff_lo','integrated_diff_hi','integrated_diff_n']].to_numpy(dtype=float),rtol=1e-11)
        result[str(deg)]=dict(n=sum(ns),estimate=point,lo=point-half,hi=point+half)
    for cond in ('dense_minus_sparse','shuffled_minus_aligned'):
        cs=[]; ss=[]
        f=tails[(tails.contrast==cond)&tails.primary].iloc[0]
        for panel,d,sign in [(f.panel_A,f.design_A,1),(f.panel_B,f.design_B,-1)]:
            sp=[g for g in p['graphs'] if g['family']!='public' and g['family']+'_'+f'{g["d"]:02d}'==panel]
            for g in sp:
                df=pd.read_parquet(base/'ledger'/g['graph']/'tail.parquet',filters=[('design','==',d),('pair','==','pooled')])
                cs.append(sign*df.overlap.mean()/len(sp)); ss.append(1/(len(sp)**2*len(df)))
        # Covariance is not used in the bound: paired differences have range 2,
        # twice the sum of the independent range-1 contributions when n matches.
        radius=math.sqrt(math.log(80)*sum(ss)*(.5 if cond=='dense_minus_sparse' else 1))
        point=sum(cs); lo=max(-1,point-radius); hi=min(1,point+radius)
        np.testing.assert_allclose([point,lo,hi],[f.estimate,f.lo,f.hi],atol=1e-13,rtol=1e-12)
        result[cond]=dict(estimate=point,lo=lo,hi=hi)
    dense_lower=1-4096*2*binom.cdf(9,48,.5)
    o=pd.read_csv(summary/'overlap.csv')
    tab=o[(o.panel=='dispersed_48')&(o.scope=='panel')&(o.pair=='pooled')].iloc[0]
    np.testing.assert_allclose(tab.union_floor,dense_lower,rtol=0,atol=1e-13)
    # Independently join public pairs by IDs; matching length is insufficient
    # when two arrays came from separately filtered (different-index) frames.
    sb=pd.read_csv(summary/'support_contrasts.csv')
    for g in ('stanford3','snap'):
        ff=base/'ledger'/g
        tdf=pd.read_parquet(ff/'tail.parquet',filters=[('design','==','node')])
        u=tdf.pivot(index='replay',columns='pair',values='overlap')
        v=(u.high-u.uniform).to_numpy(); assert np.isfinite(v).all()
        rr=tails[(tails.panel_A==g)&(tails.contrast=='high_minus_uniform_equal_gap')].iloc[0]
        width=(t.ppf(.975,len(v)-1)*np.std(v,ddof=1)/np.sqrt(len(v)) if np.std(v)>0 else
               np.sqrt(2*np.log(40)/len(v)))
        np.testing.assert_allclose([v.mean(),max(-1,v.mean()-width),min(1,v.mean()+width),len(v)],
                                   [rr.estimate,rr.lo,rr.hi,rr.n_A],atol=1e-14,rtol=1e-12)
        sup=pd.read_parquet(ff/'support.parquet').pivot(index='replay',columns='design',values='exposure_sd')
        wanted=sb[(sb.panel==g)&(sb.design_B=='shuffled')&(sb.metric=='exposure_sd')].iloc[0]
        np.testing.assert_allclose([wanted.estimate,wanted.n],[(sup.aligned-sup.shuffled).mean(),len(v)])
        result[g+'_equal_gap_overlap_diff']=dict(estimate=float(v.mean()),n=len(v))
    return result | {'dense_union_bound':dense_lower}


def independent_paired_diagnostics(base, summary):
    """Rebuild the two requested joins by key, from primitive loss components."""
    p=json.loads((base/'plan.json').read_text())
    calibration=pd.read_csv(summary/'density_calibration.csv',keep_default_na=False)
    interaction=pd.read_csv(summary/'design_interaction.csv')
    assert len(calibration)==6 and len(interaction)==1
    verified=[]

    def arrays(family,degree,designs):
        builds=[]
        for g in p['graphs']:
            if g['family']!=family or g['d']!=degree:
                continue
            f=base/'ledger'/g['graph']/'loss.parquet'
            x=pd.read_parquet(f,filters=[('dgp','==','cubic_truth'),('design','in',list(designs)),
                                          ('method','in',['affine','cubic'])])
            x['real']=(x.estimate-x.truth)**2
            x['risk']=x.conditional_bias*x.conditional_bias+x.noise_var
            joined=x.pivot(index='replay',columns=['design','method'],values=['real','risk','wave_sha256'])
            for d in designs:
                assert list(joined.index)==list(range(g['reps'][d]))
                assert joined.wave_sha256[d].affine.equals(joined.wave_sha256[d].cubic)
            builds.append((joined['real'].astype(float),joined['risk'].astype(float)))
        assert len(builds)==6
        return builds

    def check(values,row,replicates):
        assert all(len(x)==replicates and np.isfinite(x).all() for x in values)
        fact=1/len(values)
        point=math.fsum(x.mean()*fact for x in values)
        var=[fact**2*x.var(ddof=1)/len(x) for x in values]
        se=math.sqrt(sum(var))
        df=sum(var)**2/sum(a*a/(len(x)-1) for a,x in zip(var,values))
        h=t.ppf(.975,df)*se
        expected=[point,point-h,point+h,se,df,sum(map(len,values)),6,.95]
        np.testing.assert_allclose(row[['estimate','lo','hi','mcse','df','n','strata','level']].astype(float),expected,
                                   rtol=1e-11,atol=1e-12)
        verified.append(dict(panel=row.panel,estimate=point,lo=point-h,hi=point+h,n=sum(map(len,values)),
                             method_A=row.method_A,method_B=row.method_B,kind=row.get('kind','design_interaction')))

    for deg,order in [(8,('affine','cubic')),(48,('cubic','affine'))]:
        joined=arrays('dispersed',deg,['node'])
        for a,b in [('affine',''),('cubic',''),order]:
            d=calibration[(calibration.degree==deg)&(calibration.method_A==a)&(calibration.method_B==b)]
            assert len(d)==1 and d.iloc[0].design=='node' and d.iloc[0].cohort=='all'
            deltas=[]
            for r,i in joined:
                e=r['node',a]-i['node',a]
                if b:
                    e-=r['node',b]-i['node',b]
                deltas.append(e.to_numpy())
            check(deltas,d.iloc[0],512)
    a,b='aligned','shuffled'
    joined=arrays('assortative',48,[a,b])
    d=interaction.iloc[0]
    assert (d.panel,d.design_A,d.design_B,d.dgp,d.cohort)==('assortative_48',a,b,'cubic_truth','all')
    check([((i[a,'affine']-i[b,'affine'])-(i[a,'cubic']-i[b,'cubic'])).to_numpy() for _,i in joined],d,2048)
    return verified


if __name__=='__main__':
    x=argparse.ArgumentParser(description=__doc__)
    for z in ('ledger','summary','work'):
        x.add_argument('--'+z,type=Path,required=True)
    x.add_argument('--data',type=Path)
    x.add_argument('--pilot-plan',type=Path)
    a=x.parse_args()
    stats=check_data(a.ledger,a.data,a.work,a.data is not None)
    stats['primary_independent_recompute']=independent_primary(a.ledger,a.summary)
    stats['paired_diagnostics_independent_recompute']=independent_paired_diagnostics(a.ledger,a.summary)
    if a.pilot_plan:
        repeated_case_reads(read_plan(a.pilot_plan),read_plan(a.ledger/'plan.json'),a.work/'split-reads.json')
    write_json(a.work/'verification.json',stats)
    print(stats | {'spot_replay_cases':'see verification.json'})
