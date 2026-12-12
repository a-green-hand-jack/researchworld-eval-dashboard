#!/usr/bin/env python3
"""Offline finite-archive replay. Each job atomically commits one fingerprinted NPZ."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import time
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
import numpy as np

from bt import BT, iid_moments
from cohorts import load_all
from fetch import ROOT, SOURCES, sha, verify


class Masks:
    def __init__(self,groups):
        idx=np.argsort(groups,kind='stable')
        cuts=np.flatnonzero(np.diff(groups[idx]))+1
        self.bins=np.split(idx,cuts)
        self.n=len(idx)
        self.end=np.cumsum([len(z) for z in self.bins])
        self.keys=np.arange(len(self.bins))

    def uniform(self,k,rng):
        return rng.choice(self.n,k,replace=False,shuffle=True)

    def burst(self,k,rng):
        # Equivalent to uniform circular position in shuffled blocks, with
        # within-block permutations. Instantiates only the visited slices.
        start=rng.integers(self.n)
        g=int(np.searchsorted(self.end,start,side='right'))
        z=self.bins[g]
        tail=min(k,self.end[g]-start)
        remainder=k-tail
        order=[] if not remainder else rng.permutation(self.keys)
        visits=[(g,tail)]
        for h in order:
            if h!=g:
                take=min(remainder,len(self.bins[h])); remainder-=take
                visits.append((h,take))
            if not remainder:
                break
        out=[]
        z0=rng.choice(z,tail+remainder,replace=False,shuffle=True)
        out.append(z0[:tail])
        for h,num in visits[1:]:
            zz=self.bins[h]
            if num==len(zz):
                out.append(rng.permutation(zz))
            else:
                out.append(rng.choice(zz,num,replace=False,shuffle=True))
        if remainder:
            out.append(z0[tail:])
        return np.concatenate(out)


def info(bt,order,ks,plan,do_witness):
    p=bt.p;l,r=order[:2]; sign=bt.sign
    cert,safety=bt.certificate(l,ks[-1],plan['cert_slack'])
    wit=bt.witness(l,ks[-1],plan['witness_rules'],plan['rank_tol']) if do_witness else {}
    assert all(z is None or z['k']>cert for z in wit.values())
    v=-bt.gap_drops(r,l)
    return dict(panel=p.name,n=len(p.a),m=bt.m,pairs=len(bt.i),possible_pairs=bt.m*(bt.m-1)//2,
                roster=p.roster,clean_scores=bt.theta.tolist(),
                leader=p.roster[l],runner=p.roster[r],gap=float(bt.theta[l]-bt.theta[r]),
                leader_rows=int(((p.a==l)|(p.b==l)).sum()),
                runner_rows=int(((p.a==r)|(p.b==r)).sum()),
                head_to_head=int(((p.a==min(l,r))&(p.b==max(l,r))).sum()),
                min_item_rows=int(np.bincount(np.r_[p.a,p.b]).min()),
                max_item_rows=int(np.bincount(np.r_[p.a,p.b]).max()),
                max_pair_rows=int(bt.count.max()),safe_k=cert,cap=ks[-1],
                safety_at_k=float(safety[cert]) if cert>=0 else None,
                witnesses=wit, uniform_moments=[iid_moments(v,k) for k in ks])


def metrics(bt, theta, lin, order):
    u,v=np.triu_indices(len(order),k=1); a,b=order[u],order[v]
    l,r=order[:2]; other=order[1:]
    dif=theta[:,b]-theta[:,a]
    inversions=((dif>0)|((dif==0)&(b<a))).sum(axis=1)
    pert=theta[:,l]-theta[:,r]; local=lin[:,l]-lin[:,r]
    return np.array([np.max(theta[:,other]-theta[:,l,None],axis=1),
                     np.max(lin[:,other]-lin[:,l,None],axis=1),
                     inversions,pert,local]).T


def get_plan():
    return json.loads((ROOT/'research/protocol.json').read_text())


def jobs(plan):
    return ['mt_pair' if p=='mt_h' else p for p in plan['panels'] if p!='mt_g']


def fingerprint(plan, reps, canary):
    h=hashlib.sha256(json.dumps([plan,reps,canary,SOURCES],sort_keys=True).encode())
    for name in ('fetch.py','cohorts.py','bt.py','run.py'):
        h.update((ROOT/'code'/name).read_bytes())
    return h.hexdigest()


ALL = None


def task(args):
    plan,job,out,reps,tag,canary=args
    t0=time.perf_counter()
    dest=out/f'{job}.npz'
    panels=[ALL[p] for p in (['mt_h','mt_g'] if job=='mt_pair' else [job])]
    bts=[BT(p,plan['ridge'],plan['gradient_tol']) for p in panels]
    bt=bts[0]; p=panels[0]; n=len(p.a)
    ks=[max(1,n*f//10000) for f in plan['fractions_per_10000']]
    orders=[np.argsort(-b.theta,kind='stable') for b in bts]
    if len(bts)>1:
        for p2 in panels[1:]:
            assert np.array_equal(p.a,p2.a) and np.array_equal(p.b,p2.b) and np.array_equal(p.question,p2.question)
    arms=plan['arms']+(['question'] if p.name in plan['extra_question_arms'] else [])
    data={}
    for armid,arm in enumerate(arms):
        rng=np.random.default_rng(np.random.SeedSequence([plan['canary_seed'] if canary else plan['seed'],jobs(plan).index(job),armid]))
        geom=Masks(p.question if arm=='question' else bt.group)
        sampler = geom.uniform if arm=='uniform' else geom.burst
        # [r, budget, max competitor lead, local counterpart, Kendall discordant
        # count, gap vs original runner, local gap vs original runner].
        Ms=np.empty((len(bts),reps,len(ks),5))
        mh=hashlib.sha256()
        for st in range(0,reps,64):
            ed=min(reps,st+64)
            # Separate budget vectors share one nested edit mask per draw.
            d=[np.empty((ed-st,len(ks),b.m)) for b in bts]
            for i in range(ed-st):
                ids=sampler(ks[-1],rng)
                mh.update(ids.astype('<i8',copy=False).tobytes())
                for q,b in enumerate(bts):
                    if arm=='uniform':
                        # Uniform random sample has no locality in source row order.
                        d[q][i]=[b.deltas(ids[:k]) for k in ks]
                    else:
                        d[q][i]=b.prefix_deltas(ids)[np.asarray(ks)-1]
            for q,b in enumerate(bts):
                flat=d[q].reshape((-1,b.m)); theta=b.fit(b.s+flat,b.theta)
                lin=b.theta+flat@b.Hi
                Ms[q,st:ed]=metrics(b,theta,lin,orders[q]).reshape(ed-st,len(ks),5)
        assert np.isfinite(Ms).all()
        data[arm]=Ms
        data[arm+'_masksha']=np.array(mh.hexdigest())
    metadata=[info(b,order,ks,plan,not canary) for b,order in zip(bts,orders)]
    data.update(metadata=np.array(json.dumps(metadata,sort_keys=True)),tag=np.array(tag),ks=ks)
    part=dest.with_suffix(f'.{os.getpid()}.tmp')
    with open(part,'wb') as f:
        np.savez_compressed(f,**data)
    part.replace(dest)
    print(f'{job}: n={n}, m={bt.m}, reps={reps}, {time.perf_counter()-t0:.2f} s, {sha(dest)}',flush=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data',type=Path,default=ROOT/'data')
    ap.add_argument('--out',type=Path,default=ROOT/'results')
    ap.add_argument('--workers',type=int,default=4)
    ap.add_argument('--canary',action='store_true')
    args=ap.parse_args()
    plan=get_plan()
    global ALL
    verify(args.data)
    ALL,flow=load_all(args.data,plan)
    args.out.mkdir(exist_ok=True,parents=True)
    reps=32 if args.canary else plan['reps']
    tag=fingerprint(plan,reps,args.canary)
    todo=[]
    for j in (['arena','mt_pair','nba2012'] if args.canary else jobs(plan)):
        path=args.out/f'{j}.npz'
        try:
            with np.load(path,allow_pickle=False) as z:
                assert str(z['tag'])==tag
                assert z['uniform'].shape[1]==reps
                for key in z.files:  # verify CRC/decodability, not just marker
                    z[key]
        except (OSError,ValueError,KeyError,AssertionError,EOFError):
            todo.append((plan,j,args.out,reps,tag,args.canary))
    if args.workers==1:
        for spec in todo:
            task(spec)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(task,todo))
    o=args.out/'manifest.json'; temp=o.with_suffix('.tmp')
    temp.write_text(json.dumps(dict(tag=tag,plan=plan,flow=flow,canary=args.canary,reps=reps),indent=2)+'\n')
    temp.replace(o)


if __name__=='__main__':
    main()
