"""Check the delivered proof, recalculate primary contrasts, and compare a replay."""
import argparse
from collections import Counter
import csv
import hashlib
from pathlib import Path
import re

import numpy as np
from numpy.testing import assert_allclose
from pypdf import PdfReader
from threadpoolctl import threadpool_limits

from run import OPEN, FOLDS


def contrast_check(root):
    raw = root/'results/raw'; records={}
    for d in OPEN:
        blocks=[]
        for fold in range(FOLDS):
            with np.load(raw/f'org-{d}-{fold}.npz') as z:
                names=list(z['methods_32']); true=z['truth']; y=z['pred_32']
                ae=100*np.abs(y-true)
                diff=ae[:,[names.index('audited')],:]-ae[:,[names.index(m) for m in ('greedy','strat','aipw')],:]
                blocks.append((z['groups'],z['ids'],diff))
        records[d]= ([a for b in blocks for a in b[0]], [a for b in blocks for a in b[1]],
                      np.concatenate([b[2] for b in blocks],axis=2))
    logs=list(csv.DictReader((root/'results/summary/primary.csv').open()))
    estimate_draw=np.mean([x[2].mean(axis=2) for x in records.values()],axis=0)
    for tag,col,seed in [('namespace',0,818373),('row_id',1,818372)]:
        entities=sorted({name for x in records.values() for name in x[col]}); index={n:i for i,n in enumerate(entities)}
        W=np.random.default_rng(seed).multinomial(len(entities),[1/len(entities)]*len(entities),size=10000)
        estimates=[]
        for record in records.values():
            member=np.array([index[k] for k in record[col]]); loss=record[2].mean(axis=0)
            numerator=np.stack([np.bincount(member,weights=L,minlength=len(entities)) for L in loss]).T
            denominator=np.bincount(member,minlength=len(entities)); estimate=(W@numerator)/(W@denominator)[:,None]
            estimates.append(estimate)
        lo,hi=np.quantile(np.mean(estimates,axis=0),[1/120,119/120],axis=0)
        for i,m in enumerate(('greedy','strat','aipw')):
            obs,=[r for r in logs if r['unit']==tag and r['reference']==m]
            assert (int(obs['units']),int(obs['targets']),int(obs['benchmarks']),int(obs['panel_draws'])) == (
                len(entities),sum(r[2].shape[2] for r in records.values()),len(OPEN),len(estimate_draw))
            exp=[estimate_draw[:,i].mean(),lo[i],hi[i],estimate_draw[:,i].std(ddof=1)/8]
            assert_allclose([float(obs[k]) for k in ('estimate','lower','upper','mcse')],exp,atol=1e-12,rtol=0)
            assert lo[i]>.5 and obs['decision']=='audited materially worse'
    print('Recomputed all primary contrasts and both bootstrap variants from row-and-draw records.')


def proof(path):
    r=PdfReader(path)
    actions=Counter(); fonts=set()
    first_ref=first_check=None; text=[]
    def check_resources(resources):
        for v in resources.get('/Font',{}).get_object().values() if hasattr(resources.get('/Font',{}),'get_object') else ():
            ob=v.get_object(); font=ob['/BaseFont']; fonts.add(str(font))
            for leaf in ob.get('/DescendantFonts',[ob]):
                leaf=leaf.get_object(); ds=leaf.get('/FontDescriptor',{}); ds=ds.get_object() if hasattr(ds,'get_object') else ds
                assert any(k in ds for k in ('/FontFile','/FontFile2','/FontFile3')) or '/CharProcs' in leaf,(font,ds)
        xo=resources.get('/XObject')
        if xo is not None:
            for v in xo.get_object().values():
                ob=v.get_object()
                if '/Resources' in ob: check_resources(ob['/Resources'])
    for i,p in enumerate(r.pages,1):
        t=p.extract_text(); text.append(t)
        if re.search(r'^References\s*\d*\s*$',t,re.M) and first_ref is None: first_ref=i
        if 'NeurIPS Paper Checklist' in t: first_check=i
        check_resources(p['/Resources'])
        for link in p.get('/Annots',[]):
            ann=link.get_object(); a=ann.get('/A')
            if a is not None:
                kind=a['/S']; actions[str(kind)]+=1
                if kind=='/URI': assert a['/URI'].startswith('https://'),a
                elif kind=='/GoTo': assert not isinstance(a['/D'], str) or a['/D'] in r.named_destinations, a
                else: raise ValueError(a)
            if '/Dest' in ann:
                actions['/Dest']+=1; d=ann['/Dest']; assert not isinstance(d,str) or d in r.named_destinations,d
    # Place the references on their own page to measure main-text length unambiguously.
    assert first_ref and first_ref<=10 and first_check>first_ref,(first_ref,first_check)
    assert '??' not in ''.join(text) and '[TODO]' not in ''.join(text)
    print('PDF',len(text),'pages; main text',first_ref-1,'pages; checklist begins on page',first_check,
          '; font subsets',len(fonts),'; annotations',dict(actions),'; SHA256',hashlib.sha256(path.read_bytes()).hexdigest())


def compare(root,replay):
    rel=Path('results/raw'); a={p.name for p in (root/rel).glob('*.npz')}; b={p.name for p in (replay/rel).glob('*.npz')}
    assert len(a)==105 and a==b
    n=0; largest=0
    for name in sorted(a):
        with np.load(root/rel/name) as lhs,np.load(replay/rel/name) as rhs:
            assert lhs.files==rhs.files
            for k in lhs.files:
                x,y=lhs[k],rhs[k]
                if x.dtype.kind=='f':
                    assert_allclose(x,y,rtol=0,atol=1e-10)
                    largest=max(largest,np.max(np.abs(x-y)))
                else: assert np.array_equal(x,y),(name,k)
                n+=1
    for x in sorted((root/'results/summary').glob('*.csv')):
        with x.open() as f,(replay/'results/summary'/x.name).open() as g:
            da=list(csv.DictReader(f)); db=list(csv.DictReader(g)); assert len(da)==len(db)
            for r,s in zip(da,db):
                assert r.keys()==s.keys()
                for k,v in r.items():
                    try: u=float(v)
                    except ValueError: assert v==s[k],(x.name,k,v,s[k])
                    else: assert_allclose(u,float(s[k]),rtol=0,atol=1e-9)
    # Elapsed time and RSS macros are deliberately not compared.
    for source in (root/'paper/generated').glob('*.tex'):
        if source.name!='numbers.tex':
            assert source.read_bytes()==(replay/'paper/generated'/source.name).read_bytes(),source
    print('Independent replay:',len(a),'matched shards;',n,'arrays; largest absolute floating gap',largest,
          '; all summary CSVs and table fragments match at documented tolerances.')


def main():
    cli=argparse.ArgumentParser(description=__doc__); cli.add_argument('--root',type=Path,default=Path('.'))
    cli.add_argument('--replay',type=Path); cli.add_argument('--no-pdf',action='store_true'); a=cli.parse_args()
    with threadpool_limits(limits=1):
        contrast_check(a.root)
        if not a.no_pdf: proof(a.root/'paper/main.pdf')
        if a.replay: compare(a.root,a.replay)


if __name__=='__main__': main()
