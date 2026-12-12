#!/usr/bin/env python3
"""Independent R1 companion/optional R2 rendered-link check. No author imports.

Usage: check_radius_repair.py PAPER_SOURCE_ROOT [SYSTEM_PDF]
Requires pandas, PyArrow and (for SYSTEM_PDF) PyMuPDF.
"""
import json
import math
from pathlib import Path
import sys

import pandas as pd

root = Path(sys.argv[1]); result = root/'experiments/results'
comp = json.loads((result/'radius_sensitivity.json').read_text())
lock = json.loads((result/'lock.json').read_text())
summary = json.loads((result/'summary.json').read_text())
assert comp['fingerprint'] == lock['fingerprint'] == summary['fingerprint']
assert comp['confidence_level_pointwise_per_cell'] == .95 and comp['practical_margin'] == .10
assert comp['repeats_per_group'] == lock['identity']['repeat'] == 16
cols = ['dataset','model','cap','method','case','record_id','repeat','signed','rho','valid','known','lock_fingerprint']
frame = pd.read_parquet(result/'trials_scored.parquet',columns=cols)
assert frame.lock_fingerprint.eq(lock['fingerprint']).all()
selector = (frame.cap == 128) & (frame.method == 'KERNEL') & (frame.model != 'LR')
frame = frame[selector]
expected = {}
for t in lock['identity']['tasks']:
    key = t['dataset'],t['model']
    if key[1] == 'LR': continue
    row_keys = {(r['group_id'],r['record_id'],s) for r in t['cases'] for s in range(16)}
    prev = expected.setdefault(key,set())
    assert not prev.intersection(row_keys)
    prev.update(row_keys)
assert set(expected) == {('GC','GBT'),('ACS','GBT'),('ACS','MLP'),('PD','GBT'),('PD','MLP')}

# Invert binomial-feature KL at the two one-sided cutoffs by explicit bisection.
# Use the analytical endpoint forms to independently test calibrated width at all-zero strata.
def kl_interval(c, n, tail):
    if c == 0:
        return 0., -math.expm1(math.log(tail)/n)
    if c == 1:
        return math.exp(math.log(tail)/n), 1.
    loglim = -math.log(tail)
    def kl(x):
        return c*math.log(c/x) + (1-c)*math.log((1-c)/(1-x))
    roots=[]
    for a,b,lower in [(0.,c,True),(c,1.,False)]:
        for _ in range(70):
            x = a+(b-a)/2
            if x in (a,b): break
            if (n*kl(x) > loglim) == lower: a=x
            else: b=x
        roots.append((a+b)/2)
    return tuple(roots)

def close(a,b):
    assert math.isclose(a,b,abs_tol=2e-11,rel_tol=0),(a,b)

def decision(lo,hi):
    return 'supports_practical_gap' if lo >= .1 else 'rules_out_practical_gap' if hi < .1 else 'unresolved'

rows = {(r['dataset'],r['model']):r for r in comp['rows']}
original = {(r['dataset'],r['model']):r for r in summary['gap']}
assert len(rows)==len(comp['rows'])==5 and set(rows)==set(original)==set(expected)
print('dataset fit fragile/intermediate/separated failures (group counts); shift pp; group-draw pp; fixed-roster pp')
for key, f in frame.groupby(['dataset','model']):
    assert set(f[['case','record_id','repeat']].itertuples(index=False,name=None)) == expected[key]
    assert len(f)==len(expected[key]) and f.known.eq(True).all()
    assert f.signed.isin([0.,1.]).all() and f.rho.notna().all()
    g = f.groupby('case').agg(rlo=('rho','min'), rhi=('rho','max'), s=('signed','sum'), v=('valid','sum'))
    assert g.rlo.eq(g.rhi).all()
    assert (0 <= g.s).all() and (g.s <= g.v).all() and (g.v <= 16).all()
    mask = [g.rlo <= .025, (g.rlo > .025) & (g.rlo <= .10), g.rlo > .10]
    obs = rows[key]
    assert obs['cap']==128 and obs['method']=='KERNEL' and obs['stratum_floor']==20
    counts,ests,limits = [],[],[]
    for label,m,tail in zip(['fragile','intermediate','separated'],mask,[.0125,.025,.0125]):
        n = int(m.sum()); k = int((16-g.s[m]).sum()); nonret=int((16-g.v[m]).sum())
        counts.append((k,n)); est = k/(16*n); ests.append(est)
        a,b = kl_interval(est,n,tail); limits.append((a,b))
        h=obs['strata'][label]
        assert (h['n_groups'],h['n_calls'],h['signed_mismatches'],h['nonreturns'])==(n,16*n,k-nonret,nonret)
        close(h['signed_failure_rate'],est); close(h['group_draw']['tail_level'],tail)
        close(h['group_draw']['lo'],a); close(h['group_draw']['hi'],b)
    ok=min(counts[0][1],counts[2][1])>=20
    assert obs['stratum_floor_met']==ok and ok
    shift=ests[0]-ests[2]
    close(obs['estimate'],shift); close(original[key]['difference']['estimate'],shift)
    gd=(limits[0][0]-limits[2][1],limits[0][1]-limits[2][0])
    # Direct bound on the signed shift, with distinct weights for the two group sizes.
    eps=math.sqrt((1/counts[0][1]+1/counts[2][1])/32*math.log(40))
    fr=(max(-1,shift-eps),min(1,shift+eps))
    for name,(lo,hi) in [('group_draw',gd),('fixed_roster',fr)]:
        rr=obs[name]
        close(rr['lo'],lo); close(rr['hi'],hi); assert rr['decision']==decision(lo,hi)
    assert obs['locked_bootstrap_provenance_only']=={**original[key]['difference'], 'decision':original[key]['decision']}
    print(*key, counts, f'{100*shift:+.2f}', tuple(round(100*x,2) for x in gd), tuple(round(100*x,2) for x in fr))
assert sum(len(k) for k in expected.values())==20928
assert {k for k,r in rows.items() if r['group_draw']['decision']=='supports_practical_gap'}=={('ACS','MLP')}
assert {k for k,r in rows.items() if r['fixed_roster']['decision']=='supports_practical_gap'}=={('ACS','MLP'),('PD','MLP'),('GC','GBT')}

if len(sys.argv)>2:
    import pymupdf
    pdf=pymupdf.open(sys.argv[2])
    actions = [l for pg in pdf for l in pg.get_links()]
    assert not any(l['kind']==pymupdf.LINK_LAUNCH or 'paperswithcode.com/datasets' in l.get('uri','') for l in actions)
    assert any('paperswithcode.com/datasets' in pg.get_text() for pg in pdf)
    links=[l['uri'] for l in actions if 'openml.org' in l.get('uri','')]
    assert links and set(links)=={'https://www.openml.org/api/v1/json/data/37'}
    print('R2 PDF annotation checks passed; verify the OpenML JSON destination and acquisition path separately.')
