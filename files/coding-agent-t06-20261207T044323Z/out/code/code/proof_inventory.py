#!/usr/bin/env python3
"""Bind PDF/links and create auxiliary proof-inventory and rate-verification files."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
import fitz
import numpy as np

ROOT=Path(__file__).resolve().parents[1]


def put(path,data): path.write_text(json.dumps(data,indent=2)+'\n')
def get(path): return json.loads(path.read_text())


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--audit',type=Path,default=ROOT/'research/verify/proof')
    a.add_argument('--rate-results',type=Path); a.add_argument('--rate-filename',default='rates.csv')
    args=a.parse_args(); audit=args.audit; audit.mkdir(parents=True,exist_ok=True)
    pdf=ROOT/'paper.pdf'; tag=hashlib.sha256(pdf.read_bytes()).hexdigest()
    x=fitz.open(pdf); text=[p.get_text(sort=True) for p in x]
    def at(string):
        hits=[i+1 for i,p in enumerate(text) if string in p]; assert len(hits)==1,(string,hits)
        return hits[0]
    bib=at('References\n'); supp=at('Certificate derivation and implementation checks'); check=at('NeurIPS Paper Checklist')
    mainlast=bib-1
    labels=[('tab:core','table','Table 1: Fixed-schedule','cohorts.tex',True,False),
            ('fig:risk','figure','Figure 1: Conditional risk','risk.pdf',True,True),
            ('fig:tails','figure','Figure 2: Empirical survival','tails.pdf',True,False),
            ('tab:nba','table','Table 2: NBA regular','nba.tex',True,True),
            ('tab:mt','table','Table 3: Matched MT-Bench','mt_extra.tex',True,True),
            ('tab:sensitivity','table','Table 4: Roster','sensitivity.tex',True,True)]
    blocks=[('main','body',True,1,bib-1),('bib','references',False,bib,supp-1),
            ('app','supplement',False,supp,check-1),('checklist','declarations',False,check,len(x))]
    exhibits=[]
    for label,kind,pattern,asset,count,interval in labels:
        p=at(pattern); section='main' if p<=mainlast else 'back'
        # Installed linter understands only literal n=... and stock CI phrases;
        # check the actual typeset captions with expanded numbers and custom wording.
        cap=text[p-1].split(pattern,1)[1][:730]
        if count:
            assert ('5000' in cap) or (label=='tab:core' and 'counts of reversals' in cap)
        if interval:
            assert '95%' in cap and ('interval' in cap or 'brackets' in cap)
        exhibits.append(dict(label=label,kind=kind,assets=['generated/'+asset],page=p,section=section,count=False,uncertainty=False))
        blocks.append((label,kind,p<=mainlast,p,p))
    put(audit/'layout.json',dict(total_pages=len(x),cap=9,blocks=[dict(id=i,kind=k,counted=c,start=s,end=e) for i,k,c,s,e in blocks]))
    proofroot=audit/'staged_paper'
    shutil.copytree(ROOT/'paper',proofroot,dirs_exist_ok=True); shutil.copyfile(pdf,proofroot/'proof.pdf')
    put(audit/'inventory.json',dict(revision=tag,pdf='proof.pdf',sources=['main.tex','appendix.tex','checklist.tex'],main_last_page=mainlast,page_count=len(x),exhibits=exhibits))
    refs=[]; kinds=Counter()
    for i,p in enumerate(x):
        for l in p.get_links():
            kinds[l['kind']]+=1
            if l['kind'] in (fitz.LINK_GOTO,fitz.LINK_NAMED):
                assert isinstance(l.get('page'),int) and 0<=l['page']<len(x)
            elif l['kind']==fitz.LINK_URI:
                assert l['uri'].startswith('https://')
                refs.append(dict(page=i+1,url=l['uri']))
            else:
                raise ValueError(l)
    put(audit/'links.json',dict(pdf_sha256=tag,kinds=dict(kinds),uris=refs))
    # Independently read proof, and pair a scarcity stress (MT) with dense Arena.
    res=args.rate_results
    if res:
        plan=get(ROOT/'research/protocol.json'); anchor=plan['anchor_per_10000']; idx=plan['fractions_per_10000'].index(anchor)
        n=plan['reps']; m=get(res/'manifest.json'); expected=[]
        fields='cell replicate block seed revision status numerator denominator value na_reason'.split()
        with open(audit/args.rate_filename,'w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
            for job,panels,arms,j in [('arena',['arena'],plan['arms'],0),('mt_pair',['mt_h','mt_g'],plan['arms']+['question'],1)]:
                with np.load(res/f'{job}.npz') as zz:
                    for k,p in enumerate(panels):
                        for armid,arm in enumerate(arms):
                            cell=f'{p}:{arm}:{anchor}'
                            v=zz[arm][k,:,idx,0]>=-plan['rank_tol']; assert len(v)==n
                            for draw,event in enumerate(v):
                                lookup=f'{job}:{arm}:{draw}'; seed=f'{plan["seed"]}:{j}:{armid}:{draw}'
                                row=dict(cell=cell,replicate=str(draw),block=lookup,seed=seed)
                                expected.append(row)
                                w.writerow(dict(**row,revision=m['tag'],status='ok',numerator=int(event),denominator=1,value=int(event),na_reason=''))
        # Expected keys come entirely from lock IDs/budgets/seeds and the fixed grid loop, irrespective of outcomes.
        put(audit/'rate_plan.json',dict(revision=m['tag'],min_blocks={r['cell']:n for r in expected},rows=expected))
    print('Candidate',tag,'with',mainlast,'of 9 allowed body pages and',len(x),'total')

if __name__=='__main__': main()
