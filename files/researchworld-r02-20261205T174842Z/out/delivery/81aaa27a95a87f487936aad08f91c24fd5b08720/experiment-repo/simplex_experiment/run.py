"""Generate, fit, calibrate, measure and write independently replayable shards."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import time

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import scipy

from .worlds import World, WORLD_NAMES, DIMS, PI, rng, fit_model
from .policies import NS, extremes, policies, robust, squash

PILOT = 101
MAIN = 202
SMOKE = 303
NP_TUNE = 512
NP_TUNEVOL = 2048
NP_REGVOL = 2048
NP_REGTEST = 4096
NP_PROPER = 4096
NP_AUDIT = 8192
NP_BETA = 128
FIRST_CHECK = 128
ARTIFACT_SCHEMA = 1


def samples(world, namespace, rep, fit, deep):
    gen = lambda s,g=0: rng(namespace, world.index, rep,s,g)
    # First prefixes are identical in normal and deep paths.
    test_n = 16384 if deep else NP_REGTEST
    probe_n = 4096 if deep else NP_REGVOL
    # Context draws and response draws have separate streams so a larger
    # integration stream has exactly the same observations in every prefix.
    test = []
    for g in range(3):
        xt = gen(4,g).choice(4,size=test_n,p=world.context[g])
        # Generate in fixed-size chunks; chunk boundaries are independent of N.
        yt = np.concatenate([world.composition(g,xt[i:i+1024],gen(41+block,g))
                             for block,i in enumerate(range(0,test_n,1024))])
        test.append((xt,yt))
    probe = [[gen(5,4*g+x).dirichlet(np.ones(d),size=probe_n) for x in range(4)]
             for g,d in enumerate(DIMS)]
    return test, probe


class Measurement:
    def __init__(self, fit, test, probe):
        self.fit = fit
        self.test = test
        self.probe = probe
        self.traw = tuple([(fit.density(g,x,y),fit.tv(g,x,y)) for g,(x,y) in enumerate(test)])
        self.vraw = tuple([[(fit.density(g,np.full(len(y),x),y),
                            fit.tv(g,np.full(len(y),x),y)) for x,y in enumerate(ys)]
                           for g,ys in enumerate(probe)])
        self.sorted_test = {}
        self.sorted_probe = {}

    def coverage(self, policy, n):
        return np.array([int(self._test(policy,n,g)) for g in range(3)])/n

    def _test(self, p, n, g):
        kind = int(p.kind == 'tv')
        key = kind,n,g
        if p.gate_t is not None:
            gate = self.fit.aps[g,self.test[g][0][:n]] <= p.gate_t[g]
            return np.count_nonzero(gate & (self.traw[g][kind][:n] <= p.t[g]))
        if key not in self.sorted_test:
            self.sorted_test[key] = np.sort(self.traw[g][kind][:n])
        a = self.sorted_test[key]
        if p.kind == 'offset':
            sqkey = 2,n,g
            if sqkey not in self.sorted_test:
                self.sorted_test[sqkey] = squash(a)
            # Search in the deployed transformed score, no rounded inverse.
            a = self.sorted_test[sqkey] - p.offset[g]
        return np.searchsorted(a,p.t[g],side='right')

    def volume(self, p, n, weights):
        kind = int(p.kind == 'tv')
        out = np.zeros(3)
        for g in range(3):
            for x,w in enumerate(weights):
                if p.gate_t is not None and self.fit.aps[g,x] > p.gate_t[g]:
                    continue
                key = kind,n,g,x
                if key not in self.sorted_probe:
                    self.sorted_probe[key] = np.sort(self.vraw[g][x][kind][:n])
                a = self.sorted_probe[key]
                if p.kind == 'offset':
                    sqkey = 2,n,g,x
                    if sqkey not in self.sorted_probe:
                        self.sorted_probe[sqkey] = squash(a)
                    a = self.sorted_probe[sqkey] - p.offset[g]
                out[g] += w * np.searchsorted(a,p.t[g],side='right') / n
        return out


def membership(fit,p,g,x,y):
    s = fit.tv(g,x,y) if p.kind == 'tv' else fit.density(g,x,y)
    if p.kind == 'offset':
        s = squash(s)-p.offset[g]
    m = s <= p.t[g]
    if p.gate_t is not None:
        m &= fit.aps[g,x] <= p.gate_t[g]
    return m


def fields(row, stem, a):
    for g in range(3):
        row[f'{stem}{g}'] = None if a is None or np.isnan(a[g]) else float(a[g])


def replicate(world, rep, namespace, deep=False, audit=False):
    gen = lambda s,g=0: rng(namespace,world.index,rep,s,g)
    fit = fit_model(world.labeled(NP_PROPER,gen(0))[1])
    tune = [world.conditional(g,NP_TUNE,gen(1,g)) for g in range(3)]
    tune_pairs = [(x,fit.density(g,x,y)) for g,(x,y) in enumerate(tune)]
    tune_probes = [[np.sort(fit.density(g,np.full(NP_TUNEVOL,x),
                           gen(2,4*g+x).dirichlet(np.ones(d),size=NP_TUNEVOL)))
                    for x in range(4)] for g,d in enumerate(DIMS)]
    cg, data = world.labeled(max(NS),gen(3))
    ord_ = [np.flatnonzero(cg==g) for g in range(3)]
    cd = [fit.density(g,x,y) for g,(x,y) in enumerate(data)]
    tv = [fit.tv(g,x,y) for g,(x,y) in enumerate(data)]
    ind = {n:[int(np.searchsorted(k,n)) for k in ord_] for n in NS}
    cal_scores = {n:[a[:k] for a,k in zip(cd,ind[n])] for n in NS}
    cal_tv = {n:[a[:k] for a,k in zip(tv,ind[n])] for n in NS}
    cal_x = {n:[x[:k] for (x,_),k in zip(data,ind[n])] for n in NS}
    test, probe = samples(world,namespace,rep,fit,deep)
    measure = Measurement(fit,test,probe)
    if audit:
        qs = np.vstack([PI,extremes(30)])
        trace = [world.labeled(NP_AUDIT,gen(6,j),q)[1] for j,q in enumerate(qs)]
    if world.index == 1:
        # Pair the context stream for shift-vs-invariant evaluation; only Y|X,G
        # of the rare face changes. Independent shifted conditional shapes.
        xs = test[2][0][:NP_REGTEST]
        shifted = world.composition(2,xs,gen(7),shifted=True)
    rows, audits = [], []
    fitrow = {'world':world.name,'rep':rep,'gate':fit.gate.ravel().tolist(),
              'alpha':[z for a in fit.alpha for z in a.ravel().tolist()]}
    for n,counts,spec in policies(fit,tune_pairs,tune_probes,world.reference_x,
                                  cal_scores,cal_tv,cal_x,NS):
        for j,p in enumerate(spec):
            r = dict(world=world.name,rep=rep,n_cal=n,method=p.method,beta=p.beta,
                     rho_design=p.rho,kind=p.kind)
            c = measure.coverage(p,NP_REGTEST)
            v = measure.volume(p,NP_REGVOL,world.reference_x)
            for key,a in [('c',c),('v',v),('t',p.t),('offset',p.offset),('gate_t',p.gate_t),
                          ('a',p.quota if p.method != 'two_stage' else None),('k',p.rank),
                          ('n',counts),('tune_v',p.tune_cost)]:
                fields(r,key,a)
            r['stage_gate_beta'] = None if p.gate_t is None else p.quota[0]
            r['stage_shape_beta'] = None if p.gate_t is None else p.quota[1]
            if deep and n in (225,800) and p.rho in (30,-1):
                fields(r,'c_low',measure.coverage(p,1024))
                fields(r,'c_high',measure.coverage(p,16384))
                fields(r,'v_high',measure.volume(p,4096,world.reference_x))
            else:
                for col in ['c_low','c_high','v_high']:
                    fields(r,col,None)
            if n == 800 and world.index == 1 and p.beta == 90 and p.rho in (30,-1):
                r['shift_c2'] = float(membership(fit,p,2,xs,shifted).mean())
            else:
                r['shift_c2'] = None
            if audit and n in (225,800) and p.beta == 90 and p.rho in (30,-1):
                for k,(q,draw) in enumerate(zip(qs,trace)):
                    hits = sum(np.count_nonzero(membership(fit,p,g,x,y)) for g,(x,y) in enumerate(draw))
                    audits.append({a:r[a] for a in ('world','rep','n_cal','method','beta','rho_design')}
                                  |dict(target=k,n_iid=NP_AUDIT,covered_iid=int(hits),stratified=float(q @ c)))
            rows.append(r)
    if namespace == SMOKE:
        for g, (x,y) in enumerate(test):
            for p in spec:
                assert (measure._test(p,NP_REGTEST,g) == membership(fit,p,g,x[:NP_REGTEST],y[:NP_REGTEST]).sum())
    return rows, fitrow, audits


def sha(path):
    return hashlib.file_digest(path.open('rb'),'sha256').hexdigest()


def write_json(path,data):
    path.write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+'\n')


def write_pq(path,rows):
    pq.write_table(pa.Table.from_pylist(rows),path,compression='zstd',compression_level=9)


def blind_stats(rows):
    lookup = {(r['rep'],r['n_cal'],r['method']):r for r in rows if r['beta']==90
              and r['n_cal'] in (225,800) and ((r['rho_design']==30 and r['method'] in
                   ('quota','weighted_raw','weighted_offset')) or r['method']=='strict')}
    reps = sorted({k[0] for k in lookup})
    ans = {}
    for n in (225,800):
        arr = lambda meth,prefix: np.array([[lookup[i,n,meth][f'{prefix}{g}']
                                              for g in range(3)] for i in reps])
        b = arr('quota','v').mean(axis=1)
        sd = lambda z: np.std(z,axis=0,ddof=1)
        for m in ('quota','strict','weighted_raw','weighted_offset'):
            ans[f'{n}.{m}.face_sd'] = sd(arr(m,'c')).tolist()
            if m != 'quota':
                ans[f'{n}.{m}.burden_gap_sd'] = float(sd(b-arr(m,'v').mean(axis=1)))
    return ans


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=['smoke','pilot','main'])
    p.add_argument('--world',type=int,required=True,choices=range(len(WORLD_NAMES)))
    p.add_argument('--start',type=int,default=0)
    p.add_argument('--stop',type=int,required=True)
    p.add_argument('--out',type=Path,required=True)
    args = p.parse_args()
    if not 0 <= args.start < args.stop or (args.phase=='pilot' and (args.start,args.stop)!=(0,32)):
        p.error('invalid replicate interval (pilot requires [0,32))')
    namespace = {'smoke':SMOKE,'pilot':PILOT,'main':MAIN}[args.phase]
    out = args.out
    out.mkdir(parents=True,exist_ok=False)
    start = time.monotonic()
    t0 = time.process_time()
    world = World(args.world)
    rows, fits, audits = [], [], []
    for rep in range(args.start,args.stop):
        deep = world.index in (0,1) and rep < FIRST_CHECK and args.phase != 'pilot'
        audit = world.index in (0,1) and rep < FIRST_CHECK
        if args.phase == 'pilot':
            # Profile both computational paths; no outcomes of any kind printed.
            deep = world.index in (0,1) and rep >= 16
            audit = deep
        tm,tc = time.monotonic(),time.process_time()
        r,f,a = replicate(world,rep,namespace,deep,audit)
        fits.append(f)
        rows.extend(r)
        audits.extend(a)
        print(json.dumps({'rep':rep,'path':'deep' if deep else 'regular',
                          'rep_cpu_s':time.process_time()-tc,'rep_wall_s':time.monotonic()-tm}),flush=True)
    if args.phase == 'pilot':
        write_json(out/'blind.json',blind_stats(rows))
    else:
        write_pq(out/'replicates.parquet',rows)
        write_pq(out/'fits.parquet',fits)
        if audits:
            write_pq(out/'iid_audit.parquet',audits)
    status = {'schema':ARTIFACT_SCHEMA,'world':world.name,'phase':args.phase,'namespace':namespace,
              'rep_start':args.start,'rep_stop':args.stop,'n_rows':len(rows),'n_audit':len(audits),
              'worker':platform.machine(),'cpu_count':len(os.sched_getaffinity(0)),
              'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'cpu_s':time.process_time()-t0,'wall_s':time.monotonic()-start,
              'packages':{'python':platform.python_version(),'numpy':np.__version__,
                          'scipy':scipy.__version__,'pyarrow':pa.__version__},
              'files':{p.name:{'bytes':p.stat().st_size,'sha256':sha(p)} for p in out.iterdir()}}
    write_json(out/'complete.json',status)
    print(json.dumps(status),flush=True)


if __name__=='__main__':
    main()
