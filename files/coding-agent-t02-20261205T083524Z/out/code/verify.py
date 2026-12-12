"""Independently check headline estimates, optional single-seed retraining, and PDF proof."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import csv
import json
from pathlib import Path
import re
from urllib.parse import urlparse

from pypdf import PdfReader
from scipy.stats import binomtest


def endpoint(rows, column, denominator, pct=98, persist=3):
    streak=0
    for i,row in enumerate(rows):
        streak=streak+1 if 100*row[column]>=pct*denominator else 0
        if streak==persist:
            return rows[i-persist+1][0]
    return None


def read_trace(p):
    r=json.loads(p.read_text()); h=r['history']
    f=endpoint(h,1,r['n_train']); g=endpoint(h,2,r['n_test'])
    return r, f, g, f is not None and g is not None and g-f>=100


def audit_numeric(root, generated):
    allkeys={}
    for stage,prefix in [('eval',''),('group','group_')]:
        raw={}
        for p in (root/stage).glob('*.json'):
            r,f,g,d=read_trace(p); c=r['config']
            k=(c.get('features','trainable'),c['labels'],c['fraction'],c['decay'],c['width'],c['seed'])
            assert k not in raw
            raw[k]=(r,f,g,d)
        assert len(raw)==(400 if stage=='eval' else 80)
        allkeys[stage]=raw
        tab={}
        for (features,labels,cov,decay,width,seed),(r,f,g,d) in raw.items():
            ck=('frozen' if features=='frozen' else labels,cov,decay,width)
            terminal=100*r['history'][-1][2]>=98*r['n_test']
            tab[ck]=[sum(x) for x in zip(tab.get(ck,[0]*5),[1,f is not None,g is not None,d,terminal])]
        with (generated/(prefix+'cells.csv')).open() as fh:
            for r in csv.DictReader(fh):
                k=r['arm'],float(r['fraction']),float(r['decay']),int(r['width'])
                assert tab.pop(k)==[int(r[s]) for s in ['n_seeds','fit_n','generalized_n','delayed_n','terminal_n']]
        assert not tab
        with (generated/(prefix+'contrasts.csv')).open() as fh:
            contrasts={r['name']:r for r in csv.DictReader(fh)}
        totals={}
        for cov in (.55,.8):
            x=[int(raw['trainable','rule',cov,.8,192,s][2] is not None)-int(raw['trainable','rule',cov,.8,16,s][2] is not None)
               for s in range(101,121)]
            counts=Counter(x); n=len(x)
            p=binomtest(counts[1],n).proportion_ci(.9875); m=binomtest(counts[-1],n).proportion_ci(.9875)
            totals[cov]=(sum(x)/n,p.low-m.high,p.high-m.low)
        high,low=totals[.8],totals[.55]
        totals['interaction']=(high[0]-low[0],high[1]-low[2],high[2]-low[1])
        for cov,vals in totals.items():
            rr=contrasts[f'G_{cov}']
            assert int(rr['n'])==20 and all(abs(float(rr[k])-v)<1e-10 for k,v in zip(('estimate','exact_sim_lo','exact_sim_hi'),vals))
        assert high[1]>.2 and totals['interaction'][1]>.2
        print(stage,'G effects (estimate, exact lower, exact upper):',totals)
    raw=allkeys['eval']
    with (generated/'contrasts.csv').open() as fh:
        contrasts={r['name']:r for r in csv.DictReader(fh)}
    for label in ('rule','shuffle'):
        for cov in (.55,.8):
            diffs=[]
            for s in range(101,121):
                n,w=[raw['trainable',label,cov,.8,ww,s][1] for ww in (16,192)]
                diffs.append((2500 if w is None else w)-(2500 if n is None else n))
            rr=contrasts[f'fit_{label}_{cov}']
            assert max(diffs)<-20 and sum(diffs)/len(diffs)==float(rr['estimate'])
    print('All cell event counts and headline paired effects verified independently from trace counts.')


def audit_proof(path,compare=None):
    r=PdfReader(path); fonts=set(); nonweb=Counter(); web=Counter(); texts=[]
    def deref(obj):
        return obj.get_object()
    def resources(res):
        res=deref(res)
        for ff in deref(res.get('/Font',{})).values() if '/Font' in res else []:
            f=deref(ff); typ=f['/Subtype']; name=f['/BaseFont']; fonts.add((name,typ))
            assert typ!='/Type3',name
            for face in f.get('/DescendantFonts',[f]):
                d=deref(face).get('/FontDescriptor')
                assert d and any(k in deref(d) for k in ['/FontFile','/FontFile2','/FontFile3']),name
        for x in deref(res['/XObject']).values() if '/XObject' in res else []:
            x=deref(x)
            if x['/Subtype']=='/Form' and '/Resources' in x:
                resources(x['/Resources'])
    for p in r.pages:
        assert list(p.mediabox)==[0,0,612,792]
        texts.append(p.extract_text())
        resources(p['/Resources'])
        assert not p.get('/AA')
        for ref in p.get('/Annots',[]):
            ann=deref(ref); a=ann.get('/A'); assert not ann.get('/AA')
            if a:
                assert not a.get('/Next'); action=a['/S']
                if action=='/URI':
                    u=urlparse(str(a['/URI'])); assert u.scheme in ('http','https') and u.netloc,a
                    web[str(a['/URI'])]+=1
                else:
                    assert action=='/GoTo' and str(a.get('/D')) in r.named_destinations,a
                    nonweb[action]+=1
            else:
                assert ann.get('/Dest'),ann
                nonweb['direct destination']+=1
    root=r.trailer['/Root']; assert not root.get('/AA')
    opened=root.get('/OpenAction')
    if opened:
        assert opened['/S']=='/GoTo' and len(opened['/D'])>=2 and opened['/D'][0].get_object()['/Type']=='/Page'
        nonweb['initial page view']+=1
    assert set(root['/Names'])=={'/Dests'}
    references=next(i for i,s in enumerate(texts) if re.search(r'^References',s,re.M))
    assert 1<=references<=9 and any('NeurIPS Paper Checklist' in s for s in texts)
    assert sum(s.count('Answer: [Yes]')+s.count('Answer: [No]')+s.count('Answer: [N/A]') for s in texts)==16
    if compare:
        assert texts==[p.extract_text() for p in PdfReader(compare).pages]
    print(f'Proof: {references} content pages, {len(r.pages)} total, {len(fonts)} embedded font subsets, {sum(web.values())} HTTPS link rectangles, {dict(nonweb)}.')


def check_fresh(root, work, c_stage):
    from train import path_for,run
    cfg,stage=c_stage
    orig=json.loads(path_for(root/stage,cfg).read_text())
    new=run(cfg,path_for(work/stage,cfg))
    for k in orig:
        if k not in ('cpu_s','elapsed_s','rss_kib'):
            assert new[k]==orig[k], (cfg,k)
    return stage


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('results'))
    p.add_argument('--generated',type=Path,default=Path('paper/generated'))
    p.add_argument('--pdf',type=Path,default=Path('paper/main.pdf')); p.add_argument('--compare-pdf',type=Path)
    p.add_argument('--retrain',type=Path,help='write a fresh seed-101 run per cell to a new directory')
    a=p.parse_args()
    audit_numeric(a.root,a.generated); audit_proof(a.pdf,a.compare_pdf)
    if a.retrain:
        from batch import grid
        a.retrain.mkdir(parents=True,exist_ok=False)
        cfgs=[(c,stage) for stage in ('eval','group') for c in grid(stage) if c['seed']==101]
        with ProcessPoolExecutor(max_workers=4) as pool:
            counts=Counter(pool.map(partial(check_fresh,a.root,a.retrain),cfgs))
        print('Exactly matched all non-resource fields on independent seed-101 retraining:',dict(counts))

if __name__=='__main__':
    main()
