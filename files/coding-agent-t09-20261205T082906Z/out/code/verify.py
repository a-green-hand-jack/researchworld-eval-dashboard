#!/usr/bin/env python3
"""Check model algebra, raw evidence, reproduction agreement, and PDF metadata."""
from pathlib import Path
import argparse
import csv
import itertools
import json
import re
from urllib.parse import urlsplit

import numpy as np
from scipy import sparse, stats
from pypdf import PdfReader
from simulate import prep_graph, regress, score, GRAPHS, DESIGNS, DGPS, METHODS


def algebra_tests():
    # Rank-deficient design where some contrasts are still estimable.
    v = np.arange(6.)
    w, _, rank = regress((np.ones(6),v,2*v), (0,1,2))
    assert rank==2 and np.isclose(w@v,1)
    w, _, rank = regress((np.ones(6),v,2*v), (0,1,0))
    assert rank==2 and w is None
    # Independent verification of PRESS against explicit deleted fits.
    n=8
    rng=np.random.default_rng(6702)
    X=np.column_stack([np.ones(n),rng.normal(size=(n,2))])
    mu=rng.normal(size=(n,1))
    w,U,_=regress(X.T, (0,1,0))
    out=np.empty((1,5))
    score(out,w,U,mu,mu,np.zeros(1))
    exact=0
    for i in range(n):
        mask=np.arange(n)!=i
        w_deleted=np.linalg.pinv(X[mask]).T@X[i]
        exact+=(float(w_deleted@mu[mask,0]-mu[i,0])**2+1+w_deleted@w_deleted)/n
    np.testing.assert_allclose(out[0,2],exact,atol=1e-12,rtol=0)
    # Exhaustive assignment enumeration on a five-node path crossing three blocks.
    A=sparse.diags_array([np.ones(4),np.ones(4)],offsets=[-1,1],shape=(5,5),format='csr')
    block=np.array([0,0,1,1,2])
    n,groups=len(block),3
    deg,_,_,lp,_,_,meta=prep_graph(A,block,3)
    assert np.array_equal(deg,[1,2,2,2,1])
    bits=np.array(list(itertools.product((0,1),repeat=n)))
    block_bits=np.array(list(itertools.product((0,1),repeat=groups)))[:,block]
    probs=np.vstack([np.full(len(bits),2.**(-n)),
                    (.9-(bits[:,None,:]!=block_bits[None,:,:])*.8).prod(axis=-1).mean(axis=-1),
                    (bits[:,None,:]==block_bits[None,:,:]).all(axis=-1).mean(axis=-1)])
    eligible = (bits==1)&((A@bits.T).T==deg)
    p=probs@eligible
    np.testing.assert_allclose(p,np.exp(lp),atol=1e-12,rtol=0)
    neg_eligible = (bits==0)&((A@bits.T).T==0)
    floor = probs @ ((eligible+neg_eligible)[None,:,:]/p[:,None,:]**2).sum(axis=-1).T/n**2
    for i,d in enumerate(DESIGNS):
        np.testing.assert_allclose(floor[i,i],10**(2*meta['design'][d]['log10_ht_noise_sd']),rtol=1e-12)
    print('Algebra: rank-deficient contrast, explicit deleted fits, and exhaustive exposure probabilities/HT floor checked.')


def bykey(path, keys):
    with path.open() as f:
        rows=list(csv.DictReader(f))
    out={tuple(r[k] for k in keys):r for r in rows}
    assert len(out)==len(rows)
    return out


def audit(root):
    r=root/'results'
    with np.load(r/'draws.npz') as z:
        n=len(z['draw'])
        assert n==1600
        metrics=z['scores']; support=z['support']; probes=z['probes']
        assert metrics.shape==(3,3,n,4,8,5) and probes.shape==(3,3,n,3,5)
        assert support.shape==(3,3,n,9)
    run=json.loads((r/'run.json').read_text())
    assert run['snapshots']==9*n and not run['smoke']
    gds=[(g,d) for g in GRAPHS for d in DESIGNS]
    assert set(bykey(r/'support.csv',['graph','design']))==set(gds)
    rows=bykey(r/'risk.csv',['graph','design','dgp','method'])
    assert set(rows)=={(*k,p,m) for k in gds for p in DGPS for m in METHODS}
    primary=bykey(r/'primary.csv',['key'])
    assert set(primary)=={(a,) for a in ('TailP','TailR','CubicI','CubicP','WalkI','WalkP')}
    for row in primary.values():
        gi=GRAPHS.index(row['graph']); pi=DGPS.index(row['dgp'])
        k=[]
        for j in ('a','b'):
            di=DESIGNS.index(row['design_'+j]); mi=METHODS.index(row['method_'+j])
            er,nv=metrics[gi,di,:,pi,mi,:2].T
            k.append(np.sqrt((er**2+nv).mean()))
        assert int(row['n_pairs'])==n
        np.testing.assert_allclose(float(row['delta']),k[0]-k[1],atol=1e-12,rtol=0)
        assert float(row['low'])<float(row['delta'])<float(row['high'])
        # Independent audit of the delta-method from the stored per-draw losses.
        a=[]
        for j in ('a','b'):
            di=DESIGNS.index(row['design_'+j]); mi=METHODS.index(row['method_'+j])
            er,nv=metrics[gi,di,:,pi,mi,:2].T; a.append(er**2+nv)
        q=stats.t.ppf(1-.05/12,n-1)*np.std(a[0]/(2*k[0])-a[1]/(2*k[1]),ddof=1)/np.sqrt(n)
        np.testing.assert_allclose([float(row['delta_t_low']),float(row['delta_t_high'])],(k[0]-k[1])+np.array([-q,q]),atol=1e-12,rtol=0)
    lo=np.sum(support[0,0,:,5])/n
    assert lo==1-(probes[0,0,:,1,2]==1).mean()
    print(f'Evidence audit: {len(rows)} risks, {len(primary)} paired contrasts, {9*n} snapshots; recomputed signs, denominators, paired t sensitivity and ramp signature.')


def compare(root, other):
    with np.load(root/'results/draws.npz') as z1,np.load(other/'results/draws.npz') as z2:
        assert set(z1.files)==set(z2.files)
        for key in z1.files:
            if np.issubdtype(z1[key].dtype,np.number):
                np.testing.assert_allclose(z1[key],z2[key],rtol=5e-9,atol=2e-9,equal_nan=True,err_msg=key)
            else:
                np.testing.assert_array_equal(z1[key],z2[key],err_msg=key)
    for name,keys in [('risk',['graph','design','dgp','method']),('primary',['key']),
                      ('support',['graph','design']),('fwl',['graph','design','probe'])]:
        a,b=[bykey(rootish/f'results/{name}.csv',keys) for rootish in (root,other)]
        assert set(a)==set(b)
        for k in a:
            assert a[k].keys()==b[k].keys()
            for c,v in a[k].items():
                try:
                    uvw=float(v)
                except ValueError:
                    assert v==b[k][c],(name,k,c)
                else:
                    np.testing.assert_allclose(uvw,float(b[k][c]),rtol=5e-9,atol=2e-9,equal_nan=True,err_msg=f'{name} {k} {c}')
    for path in sorted((root/'figures').glob('*.tex')):
        assert path.read_bytes()==(other/'figures'/path.name).read_bytes(), path
    print('Clean replay agreement: all raw numerical arrays and CSV summaries (tolerance 2e-9 absolute, 5e-9 relative); table/text fragments byte-identical.')


def pdf_audit(path):
    p=PdfReader(path)
    def scan_resources(resources, visited):
        resources=resources.get_object()
        for ff in resources.get('/Font',{}).get_object().values() if '/Font' in resources else ():
            f=ff.get_object()
            if f.get('/Subtype')=='/Type0':
                f=f['/DescendantFonts'][0].get_object()
            d=f['/FontDescriptor'].get_object()
            assert any(k in d for k in ['/FontFile','/FontFile2','/FontFile3']), f
            visited.add(str(f.get('/BaseFont','')))
        for ref in resources['/XObject'].get_object().values() if '/XObject' in resources else ():
            obj=ref.get_object()
            if '/Resources' in obj:
                scan_resources(obj['/Resources'],visited)
    fonts=set(); web=set(); internal=0
    for page in p.pages:
        scan_resources(page['/Resources'],fonts)
        assert '/AA' not in page
        for ref in page.get('/Annots',[]):
            a=ref.get_object()
            assert '/AA' not in a
            if '/A' in a:
                act=a['/A'].get_object()
                assert '/Next' not in act, act
                if act['/S']=='/GoTo':
                    dest=act['/D']
                    if isinstance(dest,str): assert dest in p.named_destinations, dest
                    internal+=1
                else:
                    assert act['/S']=='/URI', act
                    u=str(act['/URI'])
                    parsed=urlsplit(u)
                    assert parsed.scheme in ('http','https') and parsed.hostname, u
                    web.add(u)
            elif '/Dest' in a:
                dest=a['/Dest']
                if isinstance(dest,str): assert dest in p.named_destinations, dest
                internal+=1
    if '/OpenAction' in p.root_object:
        op=p.root_object['/OpenAction']
        if not isinstance(op,list):
            assert op['/S']=='/GoTo' and '/Next' not in op, op
            assert isinstance(op['/D'],list) or op['/D'] in p.named_destinations, op
    assert '/AA' not in p.root_object
    assert set(p.root_object.get('/Names',{}).get_object() if '/Names' in p.root_object else {}) <= {'/Dests'}
    texts=[page.extract_text() for page in p.pages]
    ref=p.get_destination_page_number(p.named_destinations['cite.aronow2017'])
    assert 0<ref<=9 and 'References' in texts[ref]
    assert any('NeurIPS Paper Checklist' in s for s in texts[ref+1:])
    assert sum(len(re.findall(r'Answer:\s+\[(?:Yes|N/A|No)\]',s)) for s in texts)==16
    assert not any(re.search(r'\[TODO\]|\?\?',s) for s in texts)
    print(f'PDF: {ref} content pages, {len(p.pages)} total; {len(fonts)} embedded fonts, {internal} internal destinations, {len(web)} distinct web URI targets; no other link actions.')
    for u in sorted(web): print('  '+u)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--against',type=Path)
    p.add_argument('--skip-pdf',action='store_true')
    a=p.parse_args()
    algebra_tests()
    audit(a.root)
    if a.against: compare(a.root,a.against)
    if not a.skip_pdf: pdf_audit(a.root/'paper.pdf')
