"""Read only development outcomes; forecast confirmation sample sizes and cost."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from .collect import collect
from .estimators import CANDIDATES, METHODS
from .inference import power_hoeffding, primary_precision
from .run import write_json, source_hash


def summary(pilot_root):
    config=json.loads((pilot_root/'plan.json').read_text())
    manifest=json.loads((pilot_root/'manifest.json').read_text())
    assert config['phase']==1 and manifest['phase']==1, 'Pilot code refuses confirmation outcomes'
    sd_int={8:[],48:[]}; sd_real={8:[],48:[]}; endpoint_sds={8:[],48:[]}
    support_out=[]; public_influences=[]; block_influences=[]; block_drop=[]; block_diffs=[]; full_attempt=[]
    ig={x:[] for x in ['dispersed_08','dispersed_48','assortative_48','stanford3','snap']}
    fixed_cpu=sum(x['fixed_cpu_s'] for x in manifest['graphs'].values())
    fit_cpu=sum(r['cpu_s'] for r in manifest['sharding'])
    for case in config['graphs']:
        g=case['graph']; path=pilot_root/'ledger'/g
        meta=manifest['graphs'][g]
        loss=pd.read_parquet(path/'loss.parquet'); support=pd.read_parquet(path/'support.parquet')
        tail=pd.read_parquet(path/'tail.parquet'); cv=pd.read_parquet(path/'cv.parquet')
        gb=loss.groupby(['design','dgp','replay']); assert gb.wave_sha256.nunique().eq(1).all()
        assert gb.method.nunique().eq(len(METHODS)).all() and len(loss.method.unique())==len(METHODS)
        l=loss.query('dgp=="cubic_truth"').copy(); l['sq']=l.error**2
        ls=l.pivot(index=['design','replay'],columns='method',values='sq')
        ints=l.pivot(index=['design','replay'],columns='method',values='conditional_mse')
        max_rel=support.nested_relative_error.max(); assert max_rel < 1e-8
        graph_row=dict(graph=g,key=case['key'],n=meta['n'],edges=meta['edges'],degree_min=meta['degree_min'],degree_max=meta['degree_max'],
                       native_relative_nested_identity_max=float(max_rel),designs={})
        if case['family']=='dispersed':
            d=case['d']
            sd_int[d].append(float((ints.affine-ints.cubic).std())); sd_real[d].append(float((ls.affine-ls.cubic).std()))
            endpoint_sds[d].extend(support.cubic_noise_sd)
        if case['family']=='assortative':
            p=support.pivot(index='replay',columns='design',values='pooled_active')/meta['n']
            block_drop.append(float((p.aligned-p.shuffled).mean()))
            u=tail.query('pair=="pooled"').pivot(index='replay',columns='design',values='overlap')
            block_diffs.append(u.shuffled-u.aligned)
        for d,nr in case['reps'].items():
            m=meta['designs'][d]; fit=l[l.design==d]
            sup=support[support.design==d]; tl=tail[(tail.design==d)&(tail.pair=='pooled')]
            key=g if case['family']=='public' else f'{case["family"]}_{case["d"]:02d}'
            cpu=sum(x['cpu_s'] for x in manifest['sharding'] if x['graph']==g and x['design']==d)/nr
            ig[key].append(cpu)
            if case['family']!='dispersed':
                x=ls.loc[d,'cv_plugin']; y=ls.loc[d,'affine']
                r,s=np.sqrt(x.mean()),np.sqrt(y.mean())
                dest = public_influences if case['family']=='public' else block_influences
                dest.append(dict(graph=g,design=d,sd=float((x/(2*r)-y/(2*s)).std())))
            stats=dict(replays=nr,avg_pooled_active_fraction=float((sup.pooled_active/meta['n']).mean()),
                       avg_own_arm_gated_active_fraction=float(((sup.arm0_low_tail+sup.arm1_high_tail)/meta['n']).mean()),
                       mean_overlap_pooled=float(tl.overlap.mean()),
                       avg_exposure_sd=float(sup.exposure_sd.mean()),median_cubic_noise_sd=float(sup.cubic_noise_sd.median()),
                       n_clusters=m['clusters'],effective_clusters=m['effective_clusters'],
                       intracluster_edge_fraction=m['intracluster_edge_fraction'],
                       max_log10_ht_weight=m['log10_max_weight_full'],ht_iid_log10_mse_floor=m['iid_log10_noise_mse_floor_full'],
                       zero_ht_events=int(((sup.full_t+sup.full_c)==0).sum()),
                       spline_picks=int(sum('spline' in CANDIDATES[j][0] for j in cv[cv.design==d].choice)),
                       cv_scored=len(cv[cv.design==d]),cpu_seconds_per_replay=cpu,
                       native_cubic_truth={x:int(y.native.sum()) for x,y in fit.groupby('method')})
            full_attempt.append(fit.method.nunique()==len(METHODS))
            graph_row['designs'][d]=stats
        support_out.append(graph_row)
    medians={str(d):float(np.median(endpoint_sds[d])) for d in sd_int}
    separation=medians['48']/medians['8']
    assert separation > 4 and np.mean(block_drop)>=.05 and all(full_attempt)
    # Paired integrated MSE primary: 1.5x max within-graph pilot SD, .9 marginal
    # power to ensure ≥.8 conjunction by union bound. High-degree adverse alt
    # =2.05 squared units; plan also for width ≤2 even though pilot variance
    # can be far below the variation in realized squared losses.
    prec={str(d):primary_precision(1.5*max(sd_int[d]),h,dist) for d,h,dist in ((8,.06,.05),(48,2.,2.))}
    representative=primary_precision(1.5*max(x['sd'] for x in public_influences),.1,.10,alpha=.05,power=.8)
    nprim={k:max(v['n_half_width'],v['n_power']) for k,v in prec.items()}
    reps_primary={k:512*max(1,int(np.ceil(n/3072))) for k,n in nprim.items()}
    n8,n48=[6*reps_primary[str(d)] for d in [8,48]]
    # Public RMSE precision does not extend to every sparse-support structured
    # cell. Give the difficult assortative benchmark 4x the per-graph anchor
    # count. Record its worst-stratum width rather than promising .1 on all cells.
    block_reps=2048
    tail_power=power_hoeffding([1/n8+1/n48,4/(6*block_reps)])
    assert max(tail_power['half_widths'])<=.08 and tail_power['joint_power_lower']>=.8
    n_repr=max(representative['n_half_width'],representative['n_power'])
    public_reps=int(512*max(4,np.ceil(n_repr/512)))
    block_worst_half_width=float(1.96*1.5*max(x['sd'] for x in block_influences)/np.sqrt(6*block_reps))
    cpu_upper_seconds=(n8*max(ig['dispersed_08']) + n48*max(ig['dispersed_48'])
                       + 18*block_reps*max(ig['assortative_48'])
                       + 3*public_reps*(max(ig['stanford3'])+max(ig['snap']))
                       + 8*512*max(ig['dispersed_48']) + 12*512*max(ig['assortative_48']))*1.3 + fixed_cpu*4
    # Recommended fixed production counts; representative graph risk is not a
    # power claim for every method/design or every rare HT event.
    return dict(status='measured development only',root_seed=config['root_seed'],phase=1,streams=config['streams'],
                graphs=support_out, graph_native_check_fraction=float(np.mean(full_attempt)),
                cubic_noise_sd_medians=medians,cubic_noise_sd_high_low_ratio=separation,
                mean_pooled_active_fraction_alignment_gain=float(np.mean(block_drop)),
                paired_overlap_sd_alignment=[float(x.std()) for x in block_diffs],
                physical_graphs=len(config['graphs']),replays=manifest['total_replays'],
                observed_integrated_difference_sd_by_graph=sd_int,observed_realized_difference_sd_by_graph=sd_real,
                public_rmse_influence_sd_by_stratum=public_influences,block_rmse_influence_sd_by_stratum=block_influences,
                block_worst_planning_half_width=block_worst_half_width,primary_sizing=prec,representative_public_sizing=representative,
                overlap_sizing=tail_power, measured_fixed_cpu_s=fixed_cpu,measured_replay_cpu_s=fit_cpu,
                max_peak_rss_mib=float(max(s['peak_rss_mib'] for s in manifest['sharding'])),
                cpu_seconds_per_replay=ig,planned_worker_hour_upper=float(cpu_upper_seconds/3600),
                recommended_production=dict(regular_graphs_per_anchor=6,anchor_reps_per_graph=reps_primary,
                                            assortative_d48_graphs=6,assortative_d48_reps_per_design=block_reps,
                                            public_reps_per_design=public_reps))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--pilot-ledger',type=Path,required=True)
    cli.add_argument('--pilot-out',type=Path,required=True)
    a=cli.parse_args()
    write_json(a.pilot_out,summary(a.pilot_ledger))
