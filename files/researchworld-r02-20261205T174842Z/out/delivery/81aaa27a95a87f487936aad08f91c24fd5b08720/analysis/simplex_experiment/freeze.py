"""Resolve the production manifest from blinded pilot variability and costs."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import subprocess
from scipy.stats import norm
from .run import sha, write_json, PILOT, MAIN, NP_PROPER, NP_TUNE, NP_TUNEVOL, NP_REGVOL, NP_REGTEST, NP_AUDIT, FIRST_CHECK
from .worlds import WORLD_NAMES
from .policies import BETAS, RADII, NS


def resolve(pilot,smoke_manifest,source_commit):
    stats={}
    pilots={}
    timing=[]
    revs=[]
    for w,name in enumerate(WORLD_NAMES):
        d=pilot/f'w{w}'
        path=d/'complete.json'
        s=json.loads(path.read_text())
        if s['schema']!=1 or s['phase']!='pilot' or s['namespace']!=PILOT or s['world']!=name or (s['rep_start'],s['rep_stop'])!=(0,32):
            raise ValueError(f'invalid blinded pilot: {d}')
        b=d/'blind.json'
        if sha(b)!=s['files']['blind.json']['sha256']:
            raise ValueError(f'digest mismatch in {b}')
        stats[name]=json.loads(b.read_text())
        pilots[name]={'summary':s,'stats_sha256':sha(b)}
        timing.append(s['cpu_s']/32)
        revs.append(s['packages'])
    if not all(v==revs[0] for v in revs):
        raise ValueError('pilot package drift')
    crit=norm.ppf(1-.05/(2*60))
    cells={}
    for w in WORLD_NAMES[:2]:
        for m,value in stats[w].items():
            cells[f'{w}.{m}'] = math.ceil((crit*(max(value) if isinstance(value,list) else value)/.01)**2)
    r_req=max(cells.values())
    goal=min(2048,max(384,math.ceil(r_req/64)*64))
    # Planning margins, not resource observations. Reserve 2 CPU-hours for
    # oracle, inference and non-run work; double estimated production cost
    # for full replay and use a further 50% margin on observed pilot cost.
    cpufactor=3*sum(timing)
    cpu_cap=int((60-2)*3600/cpufactor)//64*64
    smoke=json.loads(smoke_manifest.read_text())
    if smoke['phase']!='smoke':
        raise ValueError('storage forecast must use nonproduction smoke')
    smoke_bpr=sum(v['bytes'] for v in smoke['files'].values())/(smoke['rep_stop']-smoke['rep_start'])
    # Constant parquet headers make this conservative; extra factor includes
    # replay copy and tables and filesystem space for alternate outputs.
    storage_per_replicate=3*len(WORLD_NAMES)*smoke_bpr
    storage_cap=int((10_000_000_000-50_000_000)/storage_per_replicate)//64*64
    r=min(goal,cpu_cap,storage_cap)
    if r<384:
        raise RuntimeError('fewer than 384 affordable; revise protocol before running, do not quietly shrink')
    return dict(schema=1,utc_frozen=datetime.now(timezone.utc).isoformat(),source_commit=source_commit,
                worlds=list(WORLD_NAMES),n_cal=list(NS),rho=list(RADII),beta=list(BETAS),
                n_proper=NP_PROPER,n_tune_per_face=NP_TUNE,n_tune_probes_per_face_context=NP_TUNEVOL,
                n_test_per_face=NP_REGTEST,n_probes_per_face_context=NP_REGVOL,n_iid_audit=NP_AUDIT,
                outer_replicates=r,range_rule='[0, outer_replicates) independently per mechanism',
                pilot_namespace=PILOT,production_namespace=MAIN,oracle_namespaces=[401,402],
                oracle_cases_per_law_per_face=[2**18,2**22],seed_root=80420731,precision=dict(primary_cells=list(WORLD_NAMES[:2]),
                    calibration_size=[225,800],half_width_goal=.01,z=float(crit),components=60,
                    unconstrained_n=r_req,rounded_capped_n=goal,component_requirements=cells),
                secondary_checks=dict(first_replicates=FIRST_CHECK,test_sizes=[1024,4096,16384],
                    probe_sizes=[2048,4096],iid_radius=30,nominal_beta=90),
                pilot_summary=pilots,environment=revs[0],
                resource=dict(cpu_cap_reps=cpu_cap,storage_cap_reps=storage_cap,
                    predicted_cpu_hour_with_full_replay=2+r*cpufactor/3600,
                    predicted_storage_bytes=int(50_000_000+r*storage_per_replicate),
                    assumption='50% margin on pilot CPU average; double for replay; two CPU-hours reserved; storage from smoke with 3x margin and 50 MB reserve.'),
                failure_rule='Abort a shard on any failed fit, invalid state or omitted row. Diagnose before retransmission; retry only a failed shard into a fresh path at identical seeds and full settings. No fit exclusions; reduce only hash-verified complete shards covering [0,R) exactly once.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pilot',required=True,type=Path)
    p.add_argument('--smoke-manifest',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    args=p.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    rev=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    write_json(args.out,resolve(args.pilot,args.smoke_manifest,rev))


if __name__=='__main__':
    main()
