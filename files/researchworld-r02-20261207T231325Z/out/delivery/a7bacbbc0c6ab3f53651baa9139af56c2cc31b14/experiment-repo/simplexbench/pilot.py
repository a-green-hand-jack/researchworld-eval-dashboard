"""Development-only paired precision, resolution, and workload readout."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform

import numpy as np
from scipy.stats import chi2, t

from . import audit, design as dsg, inference as inf, metrics, run


def required(s,alpha,goal,n0,step=128):
    n=n0
    while t.ppf(1-alpha/2,n-1)*s/math.sqrt(n) > goal:
        n+=step
    return n


def rounding(x):
    return round(float(x),12)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--runs',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args(); out=a.out
    ids=audit.reconcile(a.runs,out,'pilot')
    work={}; res={}; all_times={}; mstats=[]; invari={}; endpoints={}; diag=[]
    for c,b,s in ids:
        path=audit.full_paths(a.runs,'pilot',(c,b,s))
        meta,arr=run.load(path)
        metric,_=metrics.metrics(meta,arr)
        if c in dsg.SYNTHETIC:
            work.setdefault(c,[]).append(metric)
            for row in metrics.resolution(meta,arr):
                k=(c,row['endpoint'],row['method'],row['reference'])
                res.setdefault(k,[]).append(row)
        for label,n,e in metrics.invariants(meta,arr):
            n0,e0 = invari.get((c,label),(0,0)); invari[(c,label)]=(n0+n,e0+e)
        time_meta=json.loads(path.with_suffix('.time.json').read_text())
        baseprobe_bytes=sum(p.nbytes for k,p in arr.items() if k.startswith('probe_x1_b1_k'))
        all_times.setdefault(c,[]).append(dict(
            cpu_s=meta['cpu_s'], wall_s=meta['wall_s'], serialize_cpu_s=time_meta['serialize_cpu_s'],
            shard_bytes=time_meta['shard_bytes'], peak_rss_kib=time_meta['peak_rss_kib'],
            primary_probe_plane_bytes=baseprobe_bytes, f2_cpu_s=meta.get('f2_cpu_s',0)))
        for m, cut in meta['cutoffs'].items():
            for v in cut:
                diag.append(dict(cell=c,block=b,method=m,**{k:v.get(k) for k in ('key','n','rank','q','overflow','ties','at_max','saturates')}))
        if c.startswith('CIFAR'):
            for m,kv in metric.items():
                for k in ('C_all','C_g1','C_g23','C_g4plus','V_I','V_B'):
                    mstats.append(dict(cell=c,method=m,endpoint=k,count=kv[k][1],denominator=kv[k][2]))
        if c in (dsg.COVER,dsg.BLIND):
            _,ep,a0,b0,_,_ = inf.registered(c)[0]
            endpoints.setdefault(c,[]).extend(dict(stratum=c,block_id=f'{c}/{b}',method=m,status='ok',
                numerator=metric[m][ep][1],denominator=metric[m][ep][2]) for m in (a0,b0))
    for cell,rows in endpoints.items():
        audit.write_csv(out/f'endpoint_{cell}.csv',rows)
    audit.write_csv(out/'invariants.csv',(dict(cell=c,check=k,n_checked=n,n_mismatched=e)
                    for (c,k),(n,e) in sorted(invari.items())))
    audit.write_csv(out/'cutoff_diagnostics.csv',diag)
    audit.write_csv(out/'cifar_counts.csv',mstats)
    blocks={c:(768 if c in dsg.CHOICE else 256) for c in dsg.SYNTHETIC}
    precision=[]; overlap=[]; numeric=[]; fast=[]
    for cell,recs in work.items():
        n0=blocks[cell]
        for family,e,m,r,alpha,goal in inf.registered(cell):
            x=inf.series(recs,e,m,r)
            sd=np.std(x,ddof=1)
            # Approximate upper planning multiplier under normal outer blocks.
            # Both nominal and sensitivity are recorded; no selected sign.
            sd_80=sd*np.sqrt((len(x)-1)/chi2.ppf(.20,len(x)-1))
            n_req=required(sd_80,alpha,goal,n0)
            blocks[cell]=max(blocks[cell],n_req)
            precision.append(dict(cell=cell,family=family,endpoint=e,method=m,reference=r,
                                  pilot_blocks=len(x),sd=sd,sd_80_sensitivity=sd_80,alpha=alpha,
                                  halfwidth_goal=goal,initial_blocks=n0,required_blocks=n_req,
                                  initial_halfwidth=t.ppf(1-alpha/2,n0-1)*sd/math.sqrt(n0),
                                  initial_halfwidth_80=t.ppf(1-alpha/2,n0-1)*sd_80/math.sqrt(n0)))
        if cell in (dsg.NEAR,dsg.CHOICE_OVERLAP,dsg.OVERLAP_SMALL):
            i=inf.series(recs,'C_I','HX-P'); b=inf.series(recs,'C_B','HX-P'); diff=b-i
            outc=inf.ci(diff)
            overlap.append(dict(cell=cell,n_blocks=len(i),n_per_block_group=dsg.N_TEST_GROUP,
                                mean_C_I=i.mean(),mean_C_B=b.mean(),gap_B_minus_I=outc['point'],
                                gap_lower=outc['lower'],gap_upper=outc['upper'],mean_abs_gap=np.abs(diff).mean(),
                                pooled_competitive=bool(.87<=i.mean()<=.93 and .87<=b.mean()<=.93 and
                                    abs(diff.mean())<=.02 and np.abs(diff).mean()<=.025)))
    for row in precision:
        row['chosen_blocks']=blocks[row['cell']]
        n=row['chosen_blocks']
        row['chosen_halfwidth_80']=t.ppf(1-row['alpha']/2,n-1)*row['sd_80_sensitivity']/math.sqrt(n)
    for (c,e,m,r), rows in res.items():
        n=blocks[c]
        bd=np.array([v['bank_diff'] for v in rows]); xd=np.array([v['x_diff'] for v in rows]);
        rms=lambda a: float(np.sqrt(np.mean(np.asarray(a)**2)))
        # Difference of independent estimates of identical fixed X/calibrator,
        # then paired across blocks; avoid spuriously counting probes as Xs.
        bw=rms(bd)/math.sqrt(2); xw=rms(xd)/math.sqrt(2)
        crit=t.ppf(1-(inf.CHOICE_ALPHA if c in dsg.CHOICE else inf.PRIMARY_ALPHA)/2,n-1)
        numeric.append(dict(cell=c,endpoint=e,method=m,reference=r,pilot_blocks=len(rows),
                            projected_blocks=n,probes_per_block=rows[0]['probe_denominator'],
                            paired_discordance_total=sum(v['paired_discordance'] for v in rows) if r else None,
                            zero_hit_X=sum(v['zero_hit_X'] for v in rows) if not r else None,
                            one_or_fewer_hit_X=sum(v['one_or_fewer_hit_X'] for v in rows) if not r else None,
                            mean_primary=np.mean([v['primary'] for v in rows]),
                            bank_independent_rms=rms(bd),
                            bank_enlarged_rms=rms([v['bank_enlarged'] for v in rows]),
                            independent_augmented_bank_X_rms=rms(xd),
                            enlarged_augmented_bank_X_rms=rms([v['x_enlarged'] for v in rows]),
                            projected_bank_hw=crit*bw/math.sqrt(n),
                            projected_X_hw_conservative=crit*xw/math.sqrt(n),
                            projected_joint_hw_conservative=crit*math.hypot(bw,xw)/math.sqrt(n)))
    for c,v in all_times.items():
        n=blocks.get(c,1)
        fast.append(dict(cell=c,pilot_blocks=len(v),confirm_blocks=n,
                         cpu_s_median=np.median([x['cpu_s'] for x in v]),
                         cpu_s_max=max(x['cpu_s'] for x in v),
                         wall_s_max=max(x['wall_s'] for x in v),
                         serialize_cpu_s_max=max(x['serialize_cpu_s'] for x in v),
                         f2_cpu_s_median=np.median([x['f2_cpu_s'] for x in v]),
                         peak_rss_kib=max(x['peak_rss_kib'] for x in v),
                         shard_bytes_mean=np.mean([x['shard_bytes'] for x in v]),
                         serialized_bytes_upper=n*max(x['shard_bytes'] for x in v),
                         primary_probe_plane_bytes=v[0]['primary_probe_plane_bytes']))
    ready_focus = [z for z in numeric if z['cell'] in dsg.CHOICE and z['endpoint'] in ('V_I','V_B') and
                   (z['method'],z['reference']) in inf.CHOICE_PAIRS[z['cell']]]
    audit.write_csv(out/'precision.csv',precision)
    audit.write_csv(out/'overlap.csv',overlap)
    audit.write_csv(out/'probe_resolution.csv',numeric)
    audit.write_csv(out/'timing.csv',fast)
    budget=dict(estimated_cpu_h_using_pilot_max=sum(x['confirm_blocks']*(x['cpu_s_max']+x['serialize_cpu_s_max']) for x in fast)/3600,
                compressed_shard_bytes_upper_using_dev_max=sum(x['serialized_bytes_upper'] for x in fast),
                max_single_worker_rss_kib=max(x['peak_rss_kib'] for x in fast), total_synthetic_blocks=sum(blocks.values()),
                half_width_resolution_goal=.0023,
                max_focus_hw=max(x['projected_joint_hw_conservative'] for x in ready_focus))
    audit.write_json(out/'readiness.json',dict(producer=run.code_fingerprint(),overlap=overlap,budget=budget,
        design_commit=dsg.IDEA_REVISION,synthetic_pilot_blocks=len(dsg.PILOT_BLOCKS)*len(dsg.SYNTHETIC),
        real_pilot_calibration_slices=dsg.PILOT_REAL_NUMBERS,platform=platform.platform(),chosen_blocks=blocks))
    print(json.dumps(budget,indent=2))


if __name__=='__main__':
    main()
