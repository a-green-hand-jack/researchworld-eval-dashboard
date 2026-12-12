"""Plan-driven/restartable replay; validates exact expected keys before promoting shards."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import time
import uuid

# Thread cap must precede every BLAS-linked import in the worker CLI.
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[k] = '1'

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from .graphs import make_graph, sha, get_inputs, PUBLIC, ROOT, STREAMS
from .design import Design
from .simulation import CURVATURE, NOISE, dgps, pairs, replay
from .estimators import METHODS, CANDIDATES

KEY = [('graph',pa.string()),('design',pa.string()),('replay',pa.int32())]
STR, BOOL, INT, FLOAT, LIST = pa.string(),pa.bool_(),pa.int32(),pa.float64(),pa.list_(pa.float64())
SCHEMAS = {
    'loss': pa.schema(KEY + [('dgp',STR),('method',STR),('wave_sha256',STR),('truth',FLOAT),('estimate',FLOAT),
                      ('error',FLOAT),('rank',INT),('columns',INT),('contrast_residual',FLOAT),('condition',FLOAT),
                      ('fallback',STR),('native',BOOL),('conditional_bias',FLOAT),('noise_var',FLOAT),
                      ('conditional_mse',FLOAT),('cv_choice',INT),('cv_mse',FLOAT)]),
    'cv': pa.schema(KEY + [('dgp',STR),('choice',INT),('mse',LIST)]),
    'curve': pa.schema(KEY + [(c,FLOAT) for c in ('g','sigma','affine_bias','cubic_bias','affine_var','cubic_var',
                                                   'affine_risk','cubic_risk','affine_error','cubic_error')]),
    'tail': pa.schema(KEY + [('pair',STR),('gap',FLOAT),('active',INT),('active_high',INT),('distance',FLOAT),
                      ('overlap',FLOAT),('no_activation',BOOL),('floor_draw',FLOAT),('blind_cv_estimate_diff',FLOAT),
                      ('blind_cv_mse_diff',FLOAT),('blind_cv_choice_equal',BOOL)]),
    'support': pa.schema(KEY + [(c,INT) for c in ('treated','pooled_active','arm0_n','arm1_n','arm0_low_tail',
                            'arm1_low_tail','arm0_high_tail','arm1_high_tail','full_t','full_c','frac_t','frac_c')]
                + [(c,FLOAT) for c in ('exposure_mean','exposure_sd','arm0_exposure_mean','arm1_exposure_mean',
                       'arm0_exposure_sd','arm1_exposure_sd','native_A','native_B','orthogonality','nested_relative_error',
                       'resid_s2_sd','resid_s3_sd','affine_noise_sd','cubic_noise_sd')]
                + [('threshold_native',BOOL)]+[(c,LIST) for c in ('degree_signed_share','degree_squared_share','degree_gram_share',
                                                                  'degree_bias_plus','degree_bias_minus')]),
}
KEYS = {'loss':('dgp','method'), 'cv':('dgp',), 'curve':('g','sigma'), 'tail':('pair',), 'support':()}


def source_hash():
    h = hashlib.sha256()
    for p in sorted(Path(__file__).resolve().parent.glob('*.py')):
        if p.stem in ('run','graphs','design','estimators','simulation'):
            h.update(p.name.encode()+p.read_bytes())
    return h.hexdigest()


def read_plan(path):
    p = json.loads(Path(path).read_text())
    ids = [g['key'] for g in p['graphs']]
    names = [g['graph'] for g in p['graphs']]
    assert len(ids)==len(set(ids)) and len(names)==len(set(names))
    assert p['root_seed'] == ROOT and p['streams'] == STREAMS
    assert p['source_sha256'] in (None,source_hash()), 'worker source differs from plan'
    assert p['source_sha256'] is not None or p['phase'] == 1, 'confirmation source must be locked'
    for a in p['graphs']:
        assert set(a['designs']) == set(a['reps']) and a['designs'][0] == 'node'
        assert all(type(x) is int and x>=1 for x in a['reps'].values())
    return p


def expected(spec, design, first, stop):
    names = dgps(spec,design)
    all_keys = {'loss': [(d,m) for d in names for m in METHODS],
                'cv':[(d,) for d in names], 'curve':[(g,s) for g in CURVATURE for s in NOISE] if spec.get('curvature') else [],
                'tail':[(q,) for q in pairs(spec,design)], 'support':[()]}
    return {kind: {(spec['graph'],design,r)+suffix for r in range(first,stop) for suffix in ks}
            for kind,ks in all_keys.items()}


def validate_keys(kind, table, want):
    data = list(zip(*[table[c].to_pylist() for c in ('graph','design','replay')+KEYS[kind]]))
    keys = set(data)
    if len(data)!=len(keys) or keys!=want:
        raise ValueError(f'{kind}: missing={list(want-keys)[:3]}; extra={list(keys-want)[:3]}; dup={len(data)-len(keys)}')
    if table.schema != SCHEMAS[kind]:
        raise ValueError(f'{kind}: schema differs from frozen version')


def validate_shard(dest, fingerprint, want, check_content=False):
    rpath = dest/'receipt.json'
    try:
        rc = json.loads(rpath.read_text())
        if rc['fingerprint']!=fingerprint:
            return False
        for kind,ks in want.items():
            p = dest/(kind+'.parquet')
            if len(ks)!=rc['tables'][kind]['rows'] or sha(p)!=rc['tables'][kind]['sha256']:
                return False
            if check_content:
                validate_keys(kind,pq.read_table(p),ks)
    except (OSError,ValueError,KeyError):
        return False
    return True


def shard_locations(root, p, specs=None, selected=None):
    for g in p['graphs'] if specs is None else specs:
        for d in g['designs']:
            if selected is not None and d not in selected:
                continue
            for start in range(0,g['reps'][d],p['shard_size']):
                stop = min(g['reps'][d],start+p['shard_size'])
                yield g,d,start,stop,root/g['graph']/d/f'{start:06d}-{stop:06d}'


def write_json(path,payload):
    with path.open('w') as fp:
        json.dump(payload,fp,indent=2,sort_keys=True,allow_nan=False)
        fp.write('\n')


def graph_worker(args):
    root, plan, plan_sha, spec, directory, selection = args
    phase = plan['phase']
    fingerprint = {'worker_sha256':source_hash(),'plan_sha256':plan_sha}
    locations = list(shard_locations(root,plan,[spec],selection))
    todo = []
    for g,d,first,stop,dest in locations:
        want = expected(g,d,first,stop)
        if not validate_shard(dest,fingerprint,want):
            todo.append((d,first,stop,dest,want))
    if not todo:
        return dict(graph=spec['graph'],resumed=len(locations),completed=0)
    # Exclusive per-graph worker lease; stale leases are only removed manually on
    # confirmed dead processes. Complete shards from old attempts are reusable.
    base = root/spec['graph']
    base.mkdir(parents=True,exist_ok=True)
    lease = base/'active.lease'
    token = uuid.uuid4().hex
    fd = os.open(lease,os.O_EXCL|os.O_CREAT|os.O_WRONLY)
    with os.fdopen(fd,'w') as f:
        f.write(f'{token} pid={os.getpid()}\n')
    meta_tmp = base/('metadata.'+token+'.tmp')
    try:
        tic = time.monotonic(); t_cpu = time.process_time()
        graph = make_graph(spec,phase,directory)
        designs = {name:Design(graph,name) for name in spec['designs']}
        meta = graph.describe()
        meta.update(family=spec['family'],fingerprint=fingerprint,phase=phase)
        for d in designs.values():
            meta['designs'][d.name].update(**d.metadata(),replays=spec['reps'][d.name],
                                          pair_floors={x:d.exact_overlap_floor(x) for x in pairs(spec,d.name)})
        meta['input_sha256'] = PUBLIC[graph.name][2] if graph.name in PUBLIC else None
        meta['fixed_wall_s'] = time.monotonic()-tic
        meta['fixed_cpu_s'] = time.process_time()-t_cpu
        write_json(meta_tmp,meta); meta_tmp.replace(base/'metadata.json')
        cpu_total = 0.
        for d,first,stop,dest,want in todo:
            dest.parent.mkdir(parents=True,exist_ok=True)
            stage = dest.with_name('.'+dest.name+'.'+token)
            stage.mkdir()
            receipt = dict(fingerprint=fingerprint,phase=phase,graph=spec['graph'],graph_key=spec['key'],design=d,
                           first=first,stop=stop,tables={})
            ts = time.monotonic(); tc = time.process_time()
            rows = defaultdict(list)
            for r in range(first,stop):
                for kind,val in replay(designs[d],phase,spec,r).items():
                    rows[kind].extend(val)
            for kind,ks in want.items():
                t = pa.Table.from_pylist(rows[kind],schema=SCHEMAS[kind])
                validate_keys(kind,t,ks)
                f = stage/(kind+'.parquet')
                pq.write_table(t,f,compression='zstd',compression_level=3)
                receipt['tables'][kind] = dict(rows=len(t),sha256=sha(f))
            receipt.update(wall_s=time.monotonic()-ts,cpu_s=time.process_time()-tc,
                           peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
            cpu_total += receipt['cpu_s']
            write_json(stage/'receipt.json',receipt)
            if not validate_shard(stage,fingerprint,want,check_content=True):
                raise ValueError(f'Stage verification failed: {stage}')
            if dest.exists():
                dest.replace(dest.with_name('.stale-'+dest.name+'-'+token))
            stage.replace(dest)
        return dict(graph=spec['graph'],completed=len(todo),resumed=len(locations)-len(todo),cpu_s=cpu_total)
    finally:
        lease.unlink()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--data',type=Path,required=True)
    cli.add_argument('--plan',type=Path,required=True)
    cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--workers',type=int,default=1)
    cli.add_argument('--graphs',nargs='+')
    cli.add_argument('--designs',nargs='+')
    cli.add_argument('--download',action='store_true')
    args = cli.parse_args()
    plan = read_plan(args.plan)
    specs = [g for g in plan['graphs'] if not args.graphs or g['graph'] in args.graphs]
    if not specs or args.graphs and len(specs)!=len(args.graphs):
        raise ValueError('Unknown --graphs target')
    if any(g['family']=='public' for g in specs):
        get_inputs(args.data,args.download)
    print(f'phase={plan["phase"]} plan={sha(args.plan)} source={source_hash()} workers={args.workers}',flush=True)
    jobs = [(args.out,plan,sha(args.plan),g,args.data,args.designs) for g in specs]
    if args.workers == 1:
        for job in jobs:
            print(json.dumps(graph_worker(job)),flush=True)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for result in ex.map(graph_worker,jobs):
                print(json.dumps(result),flush=True)


if __name__ == '__main__':
    main()
