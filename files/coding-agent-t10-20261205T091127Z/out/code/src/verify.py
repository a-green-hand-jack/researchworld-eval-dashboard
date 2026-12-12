"""Independent endpoint/contrast, replay, and rendered PDF checks."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np
from pypdf import PdfReader
from pypdf.generic import ArrayObject
import pypdfium2
from scipy.stats import binomtest, norm


def coverage(bounds, truth):
    # Finite exact-lattice boundaries match bitwise. For Wald, e.g. reversing
    # a score can compute 0.5 as 0.5 minus one ulp for a zero-width interval.
    ulps = 4*np.finfo(float).eps
    return (bounds[:,0] <= truth+ulps) & (bounds[:,1] >= truth-ulps)


def check_evidence(run, gen):
    meta = json.loads((run/'COMPLETE.json').read_text())
    s = json.loads((gen/'summary.json').read_text())
    assert meta['R']==10000 and len(meta['cells'])==26
    assert len({c['key'] for c in meta['cells']})==26
    names = meta['methods']
    assert names == ['srs','bet','sign','sidak','fisher','wald','tuned']
    for cell in meta['cells']:
        k = cell['key']; m = sum(cell['M']); truth = sum(cell['K'])/m
        with np.load(run/(k+'.npz')) as d:
            coords = d['endpoints']; xs = d['xs']; ns = d['ns']
        assert (len(xs),len(ns),len(coords)) == (10000,)*3
        assert (ns.sum(axis=1) == cell['n']).all()
        assert (xs <= ns).all() and (xs >= 0).all()
        assert (coords[:,:,1] >= coords[:,:,0]).all() and (coords >= 0).all() and (coords <= 1).all()
        for j, name in enumerate(names):
            hits = int(coverage(coords[:,j],truth).sum())
            assert hits == s[k]['intervals'][name]['covered']
            ci = binomtest(hits,10000).proportion_ci(method='wilson')
            np.testing.assert_allclose(s[k]['intervals'][name]['cov'],(hits/10000,ci.low,ci.high),atol=1e-13,rtol=0)
        if k in ('strong_40','null_40','white_240','reverse_40'):
            for comp in ('srs','bet'):
                j = names.index(comp)
                A = coords[:,4,1]-coords[:,4,0]
                B = coords[:,j,1]-coords[:,j,0]
                r = A.mean()/B.mean()
                a,b = np.cov(np.stack((A,B)))
                hw = norm.isf(.025)*np.sqrt((a[0]-2*r*a[1]+r*r*b[1])/len(A))/B.mean()
                np.testing.assert_allclose(s[k]['save'][comp],(1-r,1-r-hw,1-r+hw),rtol=0,atol=1e-12)
                print(f'{k} vs {comp}: {100*(1-r):.4f}% [{100*(1-r-hw):.4f}, {100*(1-r+hw):.4f}] (R={len(A)})')
        if cell['name']=='constant':
            np.testing.assert_array_equal(coords[:,4],coords[:,0])
        if cell['name']=='rare':
            empty = ns[:,1]==0
            assert empty.sum()==s[k+'/empty']['reps']
            assert (~empty).sum()==s[k+'/both']['reps']
            assert coverage(coords[empty,4],truth).sum()==s[k+'/empty']['intervals']['fisher']['covered']
            assert (coords[empty,4,1]-coords[empty,4,0]>=cell['M'][1]/m-1e-12).all()
        if cell['name']=='quota':
            assert (coords[:,4,1]-coords[:,4,0]>=.5-1e-12).all()
    print('All cell coverages independently recomputed; selected paired reductions, exact equality, and missing support checked.')


WEB = {'https://arxiv.org/abs/'+id for id in ('2301.09633','2311.01453','2406.04291','2403.03208v2','2309.16598')}
WEB.update({'https://doi.org/10.24432/C56S3T','https://neurips.cc/public/guides/CodeSubmissionPolicy',
            'https://neurips.cc/public/EthicsGuidelines'})


def check_pdf(path):
    r = PdfReader(path)
    root = r.trailer['/Root']
    acts, urls, fonts = Counter(), set(), set()
    assert '/AA' not in root and '/EmbeddedFiles' not in root['/Names'] and '/JavaScript' not in root['/Names']
    destinations = set(r.named_destinations)
    for obj in r.named_destinations.values():
        assert 0 <= r.get_destination_page_number(obj) < len(r.pages)
    page_ids = {p.indirect_reference.idnum for p in r.pages}

    def do_dest(d):
        if isinstance(d,ArrayObject):
            assert d[0].idnum in page_ids
        else:
            assert d in destinations

    def action(o):
        k = o['/S']; acts[k]+=1
        assert '/Next' not in o
        if k=='/URI':
            urls.add(o['/URI'])
            assert o['/URI'] in WEB
        else:
            assert k=='/GoTo'
            do_dest(o['/D'])

    def resources(rr):
        for v in rr.get('/Font',{}).get_object().values() if '/Font' in rr else ():
            f=v.get_object()
            fonts.add(str(f['/Subtype']))
            assert f['/Subtype'] in ('/Type0','/Type1','/TrueType')
            for font in [f] if f['/Subtype']!='/Type0' else [x.get_object() for x in f['/DescendantFonts']]:
                desc=font['/FontDescriptor']
                assert any(k in desc for k in ('/FontFile','/FontFile2','/FontFile3'))
        for v in rr['/XObject'].values() if '/XObject' in rr else ():
            form=v.get_object()
            if '/Resources' in form:
                resources(form['/Resources'])

    def outlines(obj):
        assert '/AA' not in obj
        if '/A' in obj:
            action(obj['/A'])
        if '/Dest' in obj:
            do_dest(obj['/Dest'])
        if '/First' in obj:
            outlines(obj['/First'])
        if '/Next' in obj:
            outlines(obj['/Next'])

    if '/OpenAction' in root:
        a = root['/OpenAction']
        if isinstance(a,ArrayObject):
            acts['Direct catalog destination']+=1
            do_dest(a)
        else:
            action(a)
    outlines(root['/Outlines'])
    for p in r.pages:
        assert '/AA' not in p
        resources(p['/Resources'])
        for a in p.get('/Annots',[]):
            o=a.get_object()
            assert o['/Subtype']=='/Link' and '/AA' not in o
            if '/A' in o:
                action(o['/A'])
            else:
                acts['Direct annotation destination']+=1
                do_dest(o['/Dest'])
    assert urls == WEB
    print(f'{len(r.pages)} pages, {len(destinations)} named destinations, actions {dict(acts)}, fonts {fonts}')
    print('External targets:', *sorted(urls), sep='\n')


def compare(one, two):
    """Compare replayed scientific inputs/outputs, excluding elapsed time and RSS."""
    def trim(o):
        if isinstance(o,dict):
            skip={'seconds','preparation_s','wall_s','peak_kib'}
            return {k:trim(v) for k,v in o.items() if k not in skip}
        if isinstance(o,list):
            return [trim(v) for v in o]
        return o
    def compare_json(a,b):
        assert trim(json.loads(a.read_text()))==trim(json.loads(b.read_text()))
    a,b=(p/'evidence/primary' for p in (one,two))
    assert set(p.name for p in a.glob('*.npz'))==set(p.name for p in b.glob('*.npz'))
    compare_json(a/'COMPLETE.json',b/'COMPLETE.json')
    for f in a.glob('*.npz'):
        with np.load(f) as x, np.load(b/f.name) as y:
            assert x.files==y.files
            for k in x.files:
                # NPZ arrays reproduce exactly on this CPU in the pinned environment.
                np.testing.assert_array_equal(x[k],y[k])
    a,b=(p/'paper/generated' for p in (one,two))
    compare_json(a/'summary.json',b/'summary.json')
    for f in a.iterdir():
        if f.suffix in ('.csv','.tex'):
            assert f.read_bytes()==(b/f.name).read_bytes(), f
    for n in ('profile.csv','profile.tex'):
        assert (one/'evidence/profile'/n).read_bytes()==(two/'evidence/profile'/n).read_bytes()
    p,q=(d/'paper/paper.pdf' for d in (one,two))
    if p.read_bytes()==q.read_bytes():
        print('Paper PDFs byte-identical:', hashlib.sha256(p.read_bytes()).hexdigest())
    else:
        x,y=[pypdfium2.PdfDocument(f) for f in (p,q)]
        assert len(x)==len(y)
        for a,b in zip(x,y):
            assert a.get_textpage().get_text_bounded()==b.get_textpage().get_text_bounded()
            assert a.render(scale=1.5).to_pil().tobytes()==b.render(scale=1.5).to_pil().tobytes()
        print('Paper PDF metadata/container not byte-identical; all pages match in text and 108-dpi pixels.')
    print('All 26 replayed cells and frozen scores exactly match saved arrays; summaries and profile match.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path,nargs='?',default=Path('.'))
    p.add_argument('--compare',type=Path)
    a=p.parse_args()
    check_evidence(a.root/'evidence/primary',a.root/'paper/generated')
    check_pdf(a.root/'paper/paper.pdf')
    if a.compare:
        compare(a.root,a.compare)
        check_pdf(a.compare/'paper/paper.pdf')
