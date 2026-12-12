#!/usr/bin/env python3
"""Referee arithmetic on offered packed memberships, independent of the producer/reducer.

Usage: python audit/case_audit.py OFFERED_SOURCE_ROOT SCRATCH_OUTPUT
"""
import csv
from itertools import combinations, product
import io
import json
from math import ceil, log
from pathlib import Path
import sys
import tarfile

import numpy as np
from scipy.optimize import brentq
from scipy.stats import betabinom, binom, t

ROOT, OUT = (Path(s) for s in sys.argv[1:])
OUT.mkdir(parents=True, exist_ok=True)
R = ROOT / 'reproduction'
P, S, F, B, F2 = 'HX-P', 'HX-S', 'HX-F', 'HX-B', 'HX-F2'
BITS = dict(zip(('L1-P','H-P',P,'MX-P','HX-X',F,'H-S',S,B,F2), (2**j for j in range(10))))
COVER, BLIND, FAR, OVER, NEAR, COMMON = (
    'D10-P03-N399-FAR','D10-P03-N099-FAR','D10-P03-N1599-FAR',
    'D10-P03-N1599-OVERLAP','D10-P03-N1599-NEAR','D10-P20-N1599-FAR')
NS = (99,399,1599,2499)
N = {f'D{d}-P{p:02d}-N{n:03d}-{g}': 256 for d,p,n,g in product((3,10),(3,20),(99,399,1599),('NEAR','FAR'))}
N.update({'D3-P00-N399-INT':256,'D10-P00-N399-INT':256,'D10-P03-N399-OVERLAP':256,FAR:1280,OVER:768})
REAL_CELLS = [f'CIFAR10H-N{n:03d}' for n in NS]


def keys(cell):
    return [f'SYN-EVAL-{i:03d}' for i in range(N[cell])] if cell in N else ['CIFAR10H-FIXED']


def raw(cell):
    seen = set()
    with tarfile.open(R/'raw'/f'{cell}.tar.gz','r|gz') as bundle:
        for f in bundle:
            if not f.name.endswith('.npz'):
                continue
            block = Path(f.name).stem
            assert f.name == f'confirm/{cell}/{block}.npz' and block not in seen
            with np.load(io.BytesIO(bundle.extractfile(f).read()), allow_pickle=False) as z:
                meta = json.loads(z['metadata'].item())
                assert (meta['phase'], meta['cell'], meta['block']) == ('confirm',cell,block)
                seen.add(block)
                yield block, meta, z
    assert seen == set(keys(cell)), (cell,seen ^ set(keys(cell)))


def mem(z,stage,m):
    return (z[f'{stage}_mask'] & BITS[m]) != 0


def sizes(z,meta,need):
    d = meta['d']
    indices = [meta['methods'].index(m) for m in need]
    counts = []
    for k in range(1,d+1):
        bank = z[f'probe_x1_b1_k{k}'][indices]
        n = 512 if k==d else ceil(512/(d-1))
        if n % 8:
            assert not np.any(bank[..., -1] >> (n % 8))
        counts.append(np.unpackbits(bank, axis=-1, count=n, bitorder='little').mean(axis=-1))
    return {m: (counts[-1][i], np.mean([c[i] for c in counts[:-1]],axis=0))
            for i,m in enumerate(need)}


def t_interval(v,alpha):
    v = np.asarray(v)
    a = v.mean(); w = v.std(ddof=1)/len(v)**.5 * t.ppf(1-alpha/2,len(v)-1)
    return [float(x) for x in (a,a-w,a+w)]


def dump(path,obj):
    (OUT/path).write_text(json.dumps(obj,indent=2)+'\n')


def thin(path, columns):
    with (OUT/path).open('w',newline='') as f:
        w = csv.writer(f); w.writerow(columns); w.writerows(zip(*columns.values(),strict=True))


# Entire declared production roster, independent of terminal/export row count.
indexed = set()
arm_statuses = {}
with (R/'results'/'terminal.csv').open() as f:
    for row in csv.DictReader(f):
        phase, cell = row['panel'].split('/')
        k = (cell,row['case'],row['method'])
        assert phase == 'confirm' and k not in indexed
        indexed.add(k)
        arm_statuses[row['status']] = arm_statuses.get(row['status'],0)+1
wanted = {(cell,block,m) for cell in (*N,*REAL_CELLS) for block in keys(cell) for m in BITS
          if (m != B or cell in N) and (m != F2 or cell in (FAR,OVER))}
assert indexed == wanted and arm_statuses == {'ok':80416}, (len(indexed),len(wanted),arm_statuses)

# Decode all headline and matched-shift cells, including the common-boundary contrast.
blocks = {}
vertices = {}
for cell in (COVER,BLIND,FAR,OVER,NEAR,COMMON):
    records = {}
    for k, meta, z in raw(cell):
        need = [P, S, F] + ([B] if cell == BLIND else []) + ([F2] if cell in (FAR,OVER) else [])
        group_count = int((z['cal_s'] < 10).sum())
        r = {'boundary_cal':group_count}
        planes = sizes(z,meta,need)
        support = z['test-b_s']
        assert len(support) == len(z['test-i_s']) == 1000
        for m in need:
            a0 = mem(z,'test-i',m); a1 = mem(z,'test-b',m)
            ci, cb = a0.mean(), a1.mean()
            pi = .20 if cell == COMMON else .03
            r[m] = {'C_I':ci,'C_B':cb,'C_all':(1-pi)*ci+pi*cb,
                    'V_I':planes[m][0].mean(),'V_B':planes[m][1].mean()}
            if cell == FAR:
                r[m].update(D_mix=.17*(cb-ci),D_direct=mem(z,'direct-target',m).mean()-mem(z,'direct-base',m).mean())
            if cell == NEAR:
                r[m].update(D_within_B=mem(z,'shift-b',m).mean()-cb)
            if cell in (FAR,OVER):
                r[m].update(C_k1=a1[support==1].mean(),C_k2=a1[support==2].mean())
        if cell in (FAR,OVER):
            vertices[cell] = vertices.get(cell,0)+int((support==1).sum())
        if cell == BLIND:
            j, l = meta['methods'].index(B), meta['methods'].index(P)
            pack = z['probe_x1_b1_k10']
            r['mismatch'] = int(np.count_nonzero(mem(z,'test-i',P) ^ mem(z,'test-i',B))) + int(np.bitwise_count(pack[j] ^ pack[l]).sum())
        records[k] = r
    blocks[cell] = [records[k] for k in keys(cell)]


def v(cell,m,e):
    return np.array([r[m][e] for r in blocks[cell]])


def gap(cell,a,b,e,alpha=.05):
    return t_interval(v(cell,a,e)-v(cell,b,e),alpha)


checks = []
def claim(id, cell, values, expected=None, atol=5e-5, op='mean'):
    k = keys(cell)
    path = id+'.csv'
    thin(path,{'block':k,'value':values})
    spec = dict(id=id,csv=path,key=['block'],expected_keys=[[i] for i in k],n=len(k),value='value',op=op)
    if op == 'all': spec.update(relation='==',threshold=expected)
    else: spec.update(expected=expected,atol=atol)
    checks.append(spec)


claim('rare-marginal',COVER,v(COVER,P,'C_all'),.903,.0005)
claim('every-rare-boundary-block-zero',COVER,v(COVER,P,'C_B'),0,op='all')
claim('cover-contrast',COVER,v(COVER,S,'C_B')-v(COVER,P,'C_B'),.9292)
claim('boundary-only-size',BLIND,v(BLIND,B,'V_B')-v(BLIND,P,'V_B'),.999,.0005)
claim('exact-interior-agreement',BLIND,[r['mismatch'] for r in blocks[BLIND]],0,op='all')
claim('far-s-minus-f20-boundary',FAR,v(FAR,S,'C_B')-v(FAR,F,'C_B'),.0821)
claim('overlap-vertex-s-minus-p',OVER,v(OVER,S,'C_k1')-v(OVER,P,'C_k1'),.1465)
claim('transport-pool-prevalence',FAR,v(FAR,P,'D_mix'),-.1578)
claim('transport-s-conditional',NEAR,v(NEAR,S,'D_within_B'),-.5979)
dump('claims.json',checks)

# Recompute all 24 registered components with exact cross-check of keyed stored intervals.
ests = {}
with (R/'results'/'estimates.csv').open() as f:
    for row in csv.DictReader(f):
        k = tuple(row[x] for x in ('cell','family','endpoint','method','reference'))
        assert k not in ests and row['phase']=='confirm'
        ests[k] = row
registered = {}
def verify(cell, family, endpoint, method, ref, alpha):
    series = v(cell,method,endpoint) if not ref else v(cell,method,endpoint)-v(cell,ref,endpoint)
    got = t_interval(series,alpha)
    row = ests[(cell,family,endpoint,method,ref)]
    assert int(row['n_used']) == len(series) and int(row['n_incomplete']) == 0
    np.testing.assert_allclose(got, [float(row[k]) for k in ('point','lower','upper')], rtol=0,atol=2e-14)
    registered['/'.join((cell,family,endpoint,method,ref))] = got
    return got
verify(COVER,'C-COVER','C_B',S,P,.025)
verify(BLIND,'C-BLIND','V_B',B,P,.025)
judgments = {}
for cell in (FAR,OVER):
    a = .05/22
    comparators = (F,) if cell==FAR else (F,P)
    floor = {}
    for m in (S,*comparators):
        bounds = [verify(cell,'C-CHOICE',e,m,'',a) for e in ('C_I','C_B')]
        floor[m] = 'fails' if any(b[2]<.88 for b in bounds) else ('meets' if all(b[1]>.88 for b in bounds) else 'uncertain')
    for m in comparators:
        ci,cb,vi,vb = [verify(cell,'C-CHOICE',e,S,m,a) for e in ('C_I','C_B','V_I','V_B')]
        equiv = lambda e: e[1]>=-.02 and e[2]<=.02
        comp = floor[m]==floor[S]=='meets' and equiv(ci) and equiv(cb)
        small = lambda a,b: ((a[2]<-.02 and b[2]<=.01) or (b[2]<-.02 and a[2]<=.01))
        no_effect = comp and not small(vi,vb) and not small([-vi[0],-vi[2],-vi[1]],[-vb[0],-vb[2],-vb[1]]) and equiv(vi) and equiv(vb)
        judgments[f'{cell}/{m}'] = [floor[S],floor[m],comp,no_effect]
assert len(registered)==24
assert list(judgments.values()) == [['meets','fails',False,False],['meets','meets',False,False],['meets','meets',True,True]]

# Check fixed benchmark rows and outcomes at every reported calibration slice from raw shards.
registry = {}
with (R/'results'/'image_registry.csv').open() as f:
    for row in csv.DictReader(f):
        registry.setdefault((row['phase'],row['stage']),[]).append((int(row['stage_index']),int(row['image_id'])))
roles = {}
for key, rows in registry.items():
    ordered = sorted(rows)
    assert [i for i,_ in ordered] == list(range(len(rows)))
    roles[key] = np.array([i for _,i in ordered])
perm = np.random.default_rng(20261027).permutation(10000)
for stage, lo, hi in [('fit',0,400),('score',400,600),('cal',600,1300),('test',1300,1500)]:
    np.testing.assert_array_equal(roles['pilot',stage],perm[lo:hi])
for stage, lo, hi in [('fit',1500,4000),('score',4000,5000),('cal',5000,7500),('test',7500,10000)]:
    np.testing.assert_array_equal(roles['confirm',stage],perm[lo:hi])
partition = {'pilot':{key:val for (ph,key),val in roles.items() if ph=='pilot'}}
image_results = {}
for n, cell in zip(NS,REAL_CELLS):
    for _, meta, z in raw(cell):
        cal, test, supp = z['cal_id'], z['test-real_id'], z['test-real_s']
        np.testing.assert_array_equal(cal,perm[5000:5000+n])
        np.testing.assert_array_equal(test,perm[7500:])
        np.testing.assert_array_equal(test,z['probe_x1_id'])
        partition[cell] = {'fit':roles['confirm','fit'],'score':roles['confirm','score'],'cal':cal,'test':test}
        size = sizes(z,meta,(P,S,F))
        selector = {'C_all':supp>0,'C_g1':supp==1,'C_g23':(supp==2)|(supp==3),'C_g4plus':supp>=4}
        selector.update({f'C_k{k}':supp==k for k in range(1,11)})
        images = {m: {e:mem(z,'test-real',m)[sel].astype(int) for e,sel in selector.items()} for m in (P,S,F)}
        summaries = {}
        for m in (P,S,F):
            images[m].update(dict(zip(('V_I','V_B'),size[m])))
            for e, vals in images[m].items():
                # For exact-k, only the point is used in the manuscript.
                row=ests[(cell,'C-REAL',e,m,'')]
                assert int(row['n_used']) == len(vals)
                np.testing.assert_allclose(float(row['point']),vals.mean(),atol=2e-14,rtol=0)
        for a,b in ((S,P),(S,F),(F,P)):
            summaries[f'{a}-{b}']={}
            for e in ('C_all','C_g1','C_g23','C_g4plus','V_I','V_B'):
                d = images[a][e]-images[b][e]
                row=ests[(cell,'C-REAL',e,a,b)]
                assert int(row['n_used']) == len(d)
                got = t_interval(d,.05)
                if np.all(d==d[0]):
                    assert row['lower']==row['upper']==''
                    got = [got[0],None,None]
                else:
                    np.testing.assert_allclose(got,[float(row[k]) for k in ('point','lower','upper')],rtol=0,atol=2e-14)
                summaries[f'{a}-{b}'][e]=got
        cal_s = z['cal_s']
        image_results[cell] = {'cal_counts':[int((cal_s==1).sum()),int(((cal_s==2)|(cal_s==3)).sum()),int((cal_s>=4).sum())],
                               'test_counts_exact':np.bincount(supp,minlength=11)[1:].tolist(),'pairs':summaries}

with (OUT/'roles.csv').open('w',newline='') as f:
    w=csv.writer(f); w.writerow(('fold','role','row_id','group_id'))
    for fold,parts in partition.items():
        for role, ids in parts.items():
            w.writerows((fold,role,i,i) for i in ids)
dump('partitions.json',{'folds':{'pilot':dict(zip(('fit','score','cal','test'),(400,200,700,200))),
                                **{c:dict(zip(('fit','score','cal','test'),(2500,1000,n,2500))) for n,c in zip(NS,REAL_CELLS)}},
                        'row_disjoint':list(combinations(('fit','score','cal','test'),2)), 'group_disjoint':[]})

# Independent PB convolution and bounded KL inversion for sparse tails and C-BLIND.
# Use polynomial multiplication and binomial CDFs; no production intervals imported.
split = {}
bcal = np.array([r['boundary_cal'] for r in blocks[FAR]])
for e, m in [('C_B',bcal),('C_I',1599-bcal)]:
    r = (9*(m+1)+9)//10
    prob = betabinom.cdf(849,1000,r,m+1-r)
    density = np.array([1.])
    for p in prob:
        density = np.convolve(density,[1-p,p])
    split[e] = {'observed':int((v(FAR,S,e)<.85).sum()),'predicted':float(prob.sum()),
                'prediction_limits':np.searchsorted(density.cumsum(),[.025,.975]).tolist()}
assert split['C_B']['observed']==117 and split['C_B']['prediction_limits']==[97,137]
assert split['C_I']['observed']==0 and split['C_I']['prediction_limits']==[0,1]
blind=v(BLIND,B,'V_B')-v(BLIND,P,'V_B')
p=float(((1+blind)/2).mean())
kl=lambda q:p*log(p/q)+(1-p)*log((1-p)/(1-q))
kl_lower = 2*brentq(lambda q:kl(q)-log(80)/len(blind),1e-9,p)-1
assert round(kl_lower*100,2)==96.19
assert all(binom.cdf(8,n-1,pi)>.05>=binom.cdf(8,n,pi) for n,pi in ((478,.03),(69,.20)))
assert int((blind>=.99).sum())==255

# Reconcile the ordinary grid at the summary stage, keeping ranges across cell means.
ordinary = {k for k in N if k.endswith(('NEAR','FAR'))}
grid = {}
for prev in ('03','20'):
    per = sorted(k for k in ordinary if f'P{prev}' in k)
    assert len(per)==12
    grid[prev]={}
    for m in (P,F,S,'L1-P','MX-P','H-P','HX-X'):
        means = [float(ests[k,'descriptive','C_B',m,'']['point']) for k in per]
        grid[prev][m]=[min(means),max(means)]
dump('independent.json', dict(roster=arm_statuses,registered=registered,judgments=judgments,
  vertex_counts=vertices,vertex_coverage={cell:{m:float(v(cell,m,'C_k1').mean()) for m in (S,P)} for cell in vertices},
  overlap_size_two=gap(OVER,S,P,'C_k2'),common_far={e:gap(COMMON,S,F,e) for e in ('C_B','V_B')},
  pointwise_mixture_p=t_interval(v(FAR,P,'D_direct')-v(FAR,P,'D_mix'),.05),
  near_swap_s=t_interval(v(NEAR,S,'D_within_B'),.05),
  split=split,blind={'bound':kl_lower,'min':float(blind.min()),'above_99':int((blind>=.99).sum())},
  image_results=image_results,grid=grid))
print(f'Independent audit: {sum(map(len, blocks.values()))} decoded synthetic blocks; four fixed CIFAR slices; 24 registered interval components; {len(wanted)} terminal keys.')
