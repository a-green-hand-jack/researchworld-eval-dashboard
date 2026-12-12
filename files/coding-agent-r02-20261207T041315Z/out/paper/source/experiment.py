"""Frozen simulator, calibration, and restartable paired block runner (protocol v1)."""
from __future__ import annotations
import argparse
import concurrent.futures as cf
import hashlib
import json
import math
import os
from pathlib import Path
import time
import traceback
from dataclasses import dataclass, asdict

# Bound numeric threads before NumPy imports, including on clean replay.
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[key] = '1'
import numpy as np
from scipy.linalg import helmert
from scipy.special import softmax

VERSION = 'v1'
SEED = 20261207
BLOCKS, TRAIN, TEST = 320, 1400, 1000  # TEST in each fixed test stratum
METHODS = ('tv', 'hel', 'raw_full', 'hel_full', 'ilr_ball', 'ilr_scalar', 'ilr_global', 'ilr_full', 'probe_lr')
WEIGHTED = ('tv', 'hel_full', 'ilr_full')
TAU, RIDGE = .48, .05

@dataclass(frozen=True)
class Cell:
    id: str
    d: int
    rot: int
    scale: int
    n: int
    p: float = .20
    depth: int = 0
    shift: int = 0  # 1 = covariate, 2 = covariate + response drift


def design():
    return ([Cell(f'ln{d}-r{r}s{s}-n{n}', d, r, s, n) for d in (6, 15)
             for n in (159, 799) for r in (0, 1) for s in (0, 1)]
            + [Cell(f'count{d}-m{m}', d, 1, 1, 799, depth=m) for d in (6, 15) for m in (12, 60)]
            + [Cell(f'rare15-n{n}', 15, 1, 1, n, p=.06) for n in (119, 799)]
            + [Cell(f'shift6-{s}', 6, 1, 1, 799, shift=s) for s in (1, 2)])


def arms(c):
    return [(m, t) for m in METHODS + (('ilr_smooth',) if c.depth else ()) for t in ('P', 'G')]


def all_arms(c):
    return arms(c) + ([(m, 'W') for m in WEIGHTED] if c.shift else [])


def threshold(score):
    n = len(score)
    k = (9*(n+1)+9)//10
    return float(np.partition(score, k-1)[k-1]) if k <= n else math.inf


def weighted_threshold(score, g, p, p_test):
    weights = np.array([(1-p_test)/(1-p), p_test/p])
    order = np.argsort(score, kind='stable')
    cum = np.cumsum(weights[g[order]])
    # Last term is the mass at +infinity for this test group.
    loc = np.searchsorted(cum, .9*(cum[-1]+weights), side='left')
    return np.array([score[order[j]] if j < len(order) else np.inf for j in loc])


def generator(c, b, phase, role, H, g_test=None):
    # Role-tagged streams are independent; related cells reuse base draws on purpose.
    tag = {'train': 11, 'cal': 12, 'test': 13+int(g_test or 0)}[role]
    streams = [np.random.default_rng(np.random.SeedSequence([SEED, phase, b, c.d, tag, i])) for i in range(6)]
    n = {'train': TRAIN, 'cal': 799, 'test': TEST}[role]
    g = streams[0].random(n) < c.p if g_test is None else np.full(n, bool(g_test))
    x = .55*streams[1].standard_normal((n,c.d-1))
    x[:,0] += .2
    axis_noise = streams[2].standard_normal((n,c.d-1))
    eps = .20 * axis_noise
    eps[:,0] *= 3.6
    if c.rot:
        eps[g,0], eps[g,1] = eps[g,1].copy(), eps[g,0].copy()
    if c.scale:
        eps *= np.where(g, 1.65, .65)[:,None]
    if c.shift == 2 and role == 'test' and g_test == 1:
        eps *= 1.5
    eta = x @ H
    if c.depth:
        eta[:,0] += 2.8
    bias = (.12 * H[2])[None,:]
    pred = softmax(eta + bias, axis=1)
    latent = softmax(eta + eps @ H, axis=1)
    y = streams[3].multinomial(c.depth, latent)/c.depth if c.depth else latent
    if role == 'cal':
        return g[:c.n].astype(int), pred[:c.n], y[:c.n]
    if role != 'test':
        return g.astype(int), pred, y
    gauss = softmax(eta + bias + TAU*(streams[4].standard_normal(x.shape) @ H), axis=1)
    prob = streams[5].gamma(35 * pred)
    prob /= prob.sum(axis=1, keepdims=True)
    if c.depth:
        gauss = streams[4].multinomial(c.depth, gauss)/c.depth
        prob = streams[5].multinomial(c.depth, prob)/c.depth
    return g.astype(int), pred, y, gauss, prob


def resid(pred, y, H, eps, smooth=False):
    raw = y - pred
    root = np.sqrt(y) - np.sqrt(pred)
    ilr = (np.log(y+eps)-np.log(pred+eps)) @ H.T
    res = {'raw': raw @ H.T, 'root': root, 'ilr': ilr, 'tv': .5*np.abs(raw).sum(axis=1)}
    if smooth:
        res['smooth'] = (np.log(y+.01)-np.log(pred+.01)) @ H.T
        res['q_ilr'] = (np.log(y+1e-4)-np.log(pred+1e-4)) @ H.T
    return res


def second(r):
    return r.T @ r / len(r)


def precision(S):
    eye = np.eye(len(S))
    return np.linalg.solve((1-RIDGE)*S + RIDGE*np.trace(S)/len(S)*eye + 1e-12*eye, eye)


def fit(g, p, y, H, eps):
    r = resid(p, y, H, eps, bool(eps))
    assert min(np.bincount(g, minlength=2)) >= 2, 'Insufficient training support'
    mats = {f: [second(r[f][g == i]) for i in (0,1)] for f in r if f not in ('tv','q_ilr')}
    return ({f: np.stack([precision(S) for S in arr]) for f, arr in mats.items()},
            precision(second(r['ilr'])),
            np.array([np.trace(S)/len(S) for S in mats['ilr']]),
            np.array([np.linalg.slogdet(S)[1] for S in [np.linalg.inv(precision(S)) for S in mats['ilr']]]))


def quad(x, A):
    return np.sum((x @ A) * x, axis=1)


def scores(g, p, y, H, eps, model):
    precision_g, global_ilr, scalar, logdet = model
    r = resid(p, y, H, eps, bool(eps))
    def group_quad(f):
        a = np.empty(len(y))
        for j in (0,1):
            mask = g == j
            a[mask] = quad(r[f][mask], precision_g[f][j])
        return a
    z2 = np.sum(r['ilr']**2, axis=1)
    full = group_quad('ilr')
    ref_z2 = (np.sum(r['q_ilr']**2, axis=1) if eps else z2)
    ans = dict(tv=r['tv'], hel=.5*np.sum(r['root']**2,axis=1), raw_full=group_quad('raw'),
               hel_full=group_quad('root'), ilr_ball=z2, ilr_scalar=z2/scalar[g],
               ilr_global=quad(r['ilr'], global_ilr), ilr_full=full,
               probe_lr=full + logdet[g] - ref_z2/TAU**2)
    if eps:
        ans['ilr_smooth'] = group_quad('smooth')
    return ans


def simulate(c, b, phase):
    H = helmert(c.d, full=False)
    eps = 1e-4 if c.depth else 0.
    tr = generator(c,b,phase,'train',H)
    ca = generator(c,b,phase,'cal',H)
    model = fit(*tr,H,eps)
    sc = scores(*ca,H,eps,model)
    g = ca[0]
    p_test = .6 if c.shift else c.p
    points, zeros = [], []
    test = []
    for j in (0,1):
        gj,p,y,ga,di = generator(c,b,phase,'test',H,j)
        test.append([scores(gj,p,y0,H,eps,model) for y0 in (y,ga,di)])
        zeros.append(int(np.any(y == 0,axis=1).sum()))
        if c.id in ('ln6-r0s0-n799','ln6-r1s0-n799') and b == 0 and j == 1:
            points = ((np.log(y[:90])-np.log(p[:90])) @ H.T)[:,:2].tolist()
    out = []
    for m,t in all_arms(c):
        v = sc[m]
        if t == 'G':
            q = np.array([threshold(v[g==j]) for j in (0,1)])
        elif t == 'P':
            q = np.full(2,threshold(v))
        else:
            q = weighted_threshold(v,g,c.p,p_test)
        for j in (0,1):
            counts = [int((s[m] <= q[j]).sum()) for s in test[j]]
            out.append([m,t,j,*counts,int(np.isinf(q[j])),None if np.isinf(q[j]) else float(q[j])])
            assert all(np.isfinite([s[m] for s in test[j]]).flat) and np.isfinite(v).all()
    special = {}
    if points:
        precision_g, prec_pool = model[:2]
        special = {'points': points, 'prec_pool': prec_pool[:2,:2].tolist(),
                   'prec_local': precision_g['ilr'][1,:2,:2].tolist()}
    return {'cell': c.id,'train1': int(tr[0].sum()),'cal1': int(g.sum()),'zero':zeros,
            'data': out,'slice':special}


def fingerprint():
    import scipy
    return hashlib.sha256(Path(__file__).read_bytes() +
                          Path(__file__).with_name('design').joinpath('PROTOCOL.md').read_bytes() +
                          f'{np.__version__}/{scipy.__version__}'.encode()).hexdigest()


def atomic_json(path, stuff):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(stuff, separators=(',',':'), allow_nan=False)+'\n')
    tmp.replace(path)


def read_shard(path, b, phase, fp):
    s = json.loads(path.read_text())
    assert (s['b'],s['phase'],s['fp']) == (b,phase,fp), f'stale {path}'
    assert [x['cell'] for x in s['cells']] == [c.id for c in design()], f'invalid {path}'
    for x,c in zip(s['cells'], design(), strict=True):
        assert 0 <= x['cal1'] <= c.n and 0 <= x['train1'] <= TRAIN
        assert [tuple(r[:3]) for r in x['data']] == [(m,t,j) for m,t in all_arms(c) for j in (0,1)]
        for _,_,_,cov,ga,di,inf,q in x['data']:
            assert all(isinstance(k,int) and 0 <= k <= TEST for k in (cov,ga,di))
            assert inf in (0,1) and ((inf == 1 and q is None and cov == ga == di == TEST) or
                                     (inf == 0 and math.isfinite(q)))
    return s


def run_one(arg):
    b,phase,root,fp = arg
    path = root/f'{b:03}.json'
    start = time.monotonic()
    if path.exists():
        read_shard(path,b,phase,fp)
        return b,'reused',time.monotonic()-start
    try:
        result = {'b': b,'phase':phase,'fp':fp,'cells':[simulate(c,b,phase) for c in design()]}
        atomic_json(path,result)
        read_shard(path,b,phase,fp)
    except Exception:
        with (root/f'{b:03}.fail').open('a') as handle:
            handle.write(traceback.format_exc())
        raise
    return b,'complete',time.monotonic()-start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs',type=Path,default=Path('runs'))
    parser.add_argument('--pilot',action='store_true')
    parser.add_argument('--workers',type=int,default=4,choices=range(1,5))
    parser.add_argument('--plan',action='store_true',help='write independent expected roster, no observations')
    a = parser.parse_args()
    root = a.runs/('pilot' if a.pilot else 'main')
    root.mkdir(parents=True,exist_ok=True)
    fp = fingerprint()
    B = 8 if a.pilot else BLOCKS
    expected = {'version':VERSION,'fp':fp,'phase':int(a.pilot),'nblocks':B,
                'cells':[asdict(c)|{'arms':all_arms(c)} for c in design()]}
    plan = root/'plan.json'
    if plan.exists():
        assert json.loads(plan.read_text()) == json.loads(json.dumps(expected)), 'plan drift; use fresh output root'
    else:
        atomic_json(plan,expected)
    if a.plan:
        return
    args = [(b,int(a.pilot),root,fp) for b in range(B)]
    with cf.ProcessPoolExecutor(a.workers) as pool:
        for b,status,sec in pool.map(run_one,args):
            print(f'{b:03},{status},{sec:.4f}',flush=True)

if __name__ == '__main__':
    main()
