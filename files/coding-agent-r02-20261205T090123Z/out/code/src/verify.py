"""Independent lower-level evidence and PDF checks; does not call the reducer."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from math import comb, exp, sqrt
from pathlib import Path
from statistics import mean, stdev
from urllib.parse import urlsplit

import numpy as np
from scipy.stats import t


def read_cases(root):
    note=json.loads((root/'COMPLETE.json').read_text())
    assert note['cases_sha256']==hashlib.sha256((root/'cases.npz').read_bytes()).hexdigest()
    assert note['reps']==256 and note['seed']==971381 and note['audit']==32
    with np.load(root/'cases.npz',allow_pickle=False) as f:
        return note,dict(f)


def csv_row(path, **key):
    with path.open() as f:
        rows=[x for x in csv.DictReader(f) if all(x[k]==v for k,v in key.items())]
    assert len(rows)==1 and rows[0]['batches']=='256'
    return rows[0]


def paired(values, row):
    n=len(values)
    m=mean(values)
    e=t.ppf(.975,n-1)*stdev(values)/sqrt(n)
    for k,a in zip(('est','lo','hi'),(m,m-e,m+e)):
        assert abs(float(row[k])-a)<1e-12
    return tuple(round(float(x*100),5) for x in (m,m-e,m+e))


def evidence(root, other=None):
    meta,z=read_cases(root)
    i=meta['populations'].index('L-edge')
    a=meta['scores'].index('Aitchison')
    b=meta['scores'].index('Area oracle')
    # Independent rank/threshold check on the full saved rare cohort and explicit
    # rep-index difference for the main contrast, including possible infinities.
    counts=z['counts'][i,:,0,1]
    observed=sum(int(c)<9 for c in counts)
    assert observed==sum(np.isinf(z['q'][i,:,0,1,1,a]))
    row=csv_row(root/'reliability.csv',pop='L-edge',n='100',score='Aitchison',cal='stratified',group='rare',metric='full')
    assert observed==int(row['events'])
    analytic=sum(comb(100,x)*.1**x*.9**(100-x) for x in range(9))
    assert abs(float(row['theory'])-analytic)<1e-12
    print('L-edge n=100 full simplex:',observed,'/ 256; exact probability:',analytic)
    for p in ('L-edge','L-equal'):
        j=meta['populations'].index(p)
        cov=z['coverage'][j]
        d=[float(cov[r,1,1,1,a]-cov[r,1,0,1,a]) for r in range(256)]
        row=csv_row(root/'delta.csv',pop=p,n='1000',score='Aitchison',group='rare')
        print(p,'Aitchison rare coverage gain (pp; estimate/lower/upper):',paired(d,row))
    # Closed-form individual content in this Gaussian ILR regime. The mean error
    # tolerance is specified in pp; not an identity for the CDF quadrature.
    expected=mean(1-exp(-float(q)**2/(2*.45**2)) for q in z['q'][i,:,1,0,1,a])
    found=mean(z['coverage'][i,:,1,0,1,a])
    assert abs(expected-found)<.001
    print('L-edge n=1000 pooled rare Aitchison mean content (grid, exact at saved radii):',found,expected)
    for f,ref in enumerate(meta['refs']):
        d=[float(z['matched_mass'][i,r,1,a,f]-z['matched_mass'][i,r,1,b,f]) for r in range(256)]
        row=csv_row(root/'shape_diff.csv',pop='L-edge',group='rare',ref=ref,a='Aitchison',b='Area oracle')
        est=paired(d,row)
        assert (est[1]>0 if f==0 else est[2]<0)
        print('L-edge rare matched size difference',ref,'(pp; estimate/lower/upper):',est)
    if other is not None:
        _,z2=read_cases(other)
        assert z.keys()==z2.keys()
        for k in z:
            np.testing.assert_array_equal(z[k],z2[k],err_msg=k)
        for p in root.glob('*.csv'):
            assert p.read_bytes()==(other/p.name).read_bytes(), p.name
        print('Full rerun matched every saved array and CSV exactly.')


def pdf_check(path):
    from pypdf import PdfReader
    r=PdfReader(path)
    named=r.named_destinations
    page_ids={p.indirect_reference.idnum for p in r.pages}
    for d in named.values():
        assert d.page.idnum in page_ids
    acts=Counter()
    urls=set()
    def dest(d):
        if isinstance(d,str):
            assert d in named, d
        else:
            assert d[0].idnum in page_ids, d
    def action(a):
        kind=a['/S']; acts[kind]+=1
        assert '/Next' not in a, a
        if kind=='/GoTo':
            dest(a['/D'])
        elif kind=='/URI':
            url=a['/URI']; u=urlsplit(url)
            assert u.scheme=='https' and u.netloc in ('arxiv.org','doi.org','neurips.cc'), url
            urls.add(url)
        else:
            raise AssertionError(f'unexpected PDF action {a}')
    o=r.trailer['/Root']
    assert '/AA' not in o and set(o.get('/Names',{})) <= {'/Dests'}
    if '/OpenAction' in o:
        action(o['/OpenAction'])
    for p in r.pages:
        assert '/AA' not in p
        for z in p.get('/Annots',[]):
            an=z.get_object()
            assert an['/Subtype']=='/Link' and '/AA' not in an
            if '/A' in an:
                action(an['/A'])
            else:
                dest(an['/Dest']); acts['direct']+=1
    def outline(obj):
        while obj is not None:
            d=obj.get_object()
            assert '/AA' not in d
            if '/A' in d:
                action(d['/A'])
            else:
                dest(d['/Dest']); acts['direct']+=1
            outline(d.get('/First'))
            obj=d.get('/Next')
    if '/Outlines' in o:
        outline(o['/Outlines'].get('/First'))
    pages=[p.extract_text() for p in r.pages]
    contents=next(i for i,p in enumerate(pages) if 'References' in p)
    assert contents<=9 and contents>0
    joined='\n'.join(pages)
    for name in ('NeurIPS Paper Checklist', 'Strict ordering in the near-face', 'Mean achieved coverage',
                 'Matched-content mass difference', 'Rare-group reliability', 'Numerical audit'):
        assert name in joined, name
    assert 'TODO' not in joined and '??' not in joined
    print(f'PDF: {len(pages)} total pages, {contents} main pages; {len(named)} named destinations; actions {dict(acts)}')
    print('External actions:'); print('\n'.join(sorted(urls)))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cases',type=Path,default=Path('runs/confirm'))
    ap.add_argument('--replay',type=Path)
    ap.add_argument('--pdf',type=Path,default=Path('paper/main.pdf'))
    a=ap.parse_args()
    evidence(a.cases,a.replay)
    pdf_check(a.pdf)


if __name__=='__main__':
    main()
