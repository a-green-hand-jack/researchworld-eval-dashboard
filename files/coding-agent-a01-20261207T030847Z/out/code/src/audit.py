"""Prepare release check inputs from the exact proof and independently reduced ledgers."""
import csv
from collections import defaultdict
from decimal import Decimal as D
import hashlib
import json
import math
from pathlib import Path
import re
import fitz

A=Path('audit'); A.mkdir(exist_ok=True)
def dump(name,x):
    (A/name).write_text(json.dumps(x,indent=2)+'\n')

def check_numbers():
    # The logic below deliberately does not call the display generator.
    cost=defaultdict(dict); rand=defaultdict(list)
    for r in csv.DictReader(open('results/costs.csv')):
        k,L=int(r['k']),int(r['lift_atoms'])
        cost[(r['board'],r['variant'],r['cap'],r['rule'])][r['target']]=(math.inf if k<0 else k,L,int(r['top_decile']))
    for row in csv.DictReader(open('results/random.csv')):
        rand[row['board']].append(row)
    def row(b,r,cm='a10'):
        return cost[b,'full',cm,r]
    def num(b,r,c='a10'):
        return sum(a[0]<=(15 if b=='helm' else 2) for a in row(b,r,c).values())
    specs={}
    def put(key,b,rule,value,metric='coverage count',unit='entries',ref='none',n=None,places=0):
        specs[key]=dict(result_id=key,metric=metric,method=rule,reference=ref,cohort=b,unit=unit,value=str(value),n=n if n is not None else len(row(b,rule)),places=places)
    for q,b,r in [('abs-h-med','helm','median'),('abs-h-mean','helm','mean'),('abs-o-min','open','min'),('abs-o-mean','open','mean')]: put(q,b,r,num(b,r))
    for b,k,t in [('helm',15,'h'),('open',2,'o')]:
        n=len(row(b,'mean')); m=row(b,'median'); ref=row(b,'mean'); bor=row(b,'borda')
        assert m.keys()==ref.keys()==bor.keys()
        diff=D(100)*(num(b,'median')-num(b,'mean'))/n
        put(f'main-{t}-delta',b,'median',diff,'coverage contrast','percentage points','mean',places=2)
        rule='median' if b=='helm' else 'min'
        put(f'main-{t}-rand',b,rule,D(100)*sum(int(r[rule]) for r in rand[b])/(len(rand[b])*n),'uniform coverage','percent',places=2)
        put(f'main-{t}-opt',b,rule,D(100)*num(b,rule)/n,'optimized coverage','percent',places=2)
        if b=='helm':
            put('main-h-top',b,'median',sum(a[0]<=k and a[2] for a in m.values()),'top decile count',n=sum(a[2] for a in m.values()))
            put('intro-h-bhigh',b,'borda',sum(bor[i][0]>ref[i][0] for i in ref),'higher cost','entries','mean')
            put('intro-h-blow',b,'borda',sum(bor[i][0]<ref[i][0] for i in ref),'lower cost','entries','mean')
        else:
            put('discord-o-med',b,'median',sum(m[i][0]<=k<ref[i][0] for i in ref),'discordant yes','entries','mean')
            put('discord-o-mean',b,'mean',sum(ref[i][0]<=k<m[i][0] for i in ref),'discordant yes','entries','median')
        matched=[i for i in ref if min(m[i][1],ref[i][1])>=0]
        put(f'lift-{t}-less',b,'median',sum(m[i][1]<ref[i][1] for i in matched),'lower lift','entries','mean',n=len(matched))
    for key,c,r in [('head-o-mean','h50','mean'),('head-o-median','h50','median'),('ceiling-o-mean','ceiling','mean'),('obs-o-mean','observed','mean')]: put(key,'open',r,num('open',r,c),metric='coverage ('+c+')')
    put('raw-o-mean','open_raw','mean',num('open_raw','mean'))
    put('raw-o-min','open_raw','min',num('open_raw','min'))
    tex=Path('paper.tex').read_text()
    marked=re.findall(r'\\claimnum\{([^{}]+)\}\{(-?\d+(?:\.\d+)?)\}',tex)
    assert len(marked)==len(specs) and set(k for k,v in marked)==set(specs)
    f=list(dict.fromkeys(re.findall(r'\\label\{([^}]+)\}',tex)))
    wrows=[];claims=[];rev=[]
    cols='result_id metric method reference cohort unit value n'.split()
    with (A/'independent.csv').open('w',newline='') as fn:
        writer=csv.DictWriter(fn,fieldnames=cols,extrasaction='ignore');writer.writeheader()
        for k,v in marked:
            r=specs[k]; places=r['places']; writer.writerow(r)
            assert format(D(r['value']),f'.{places}f')==v
            line=next(j for j,s in enumerate(tex.splitlines(),1) if r'\claimnum{'+k+'}' in s)
            rev.append(dict(claim_id=k,location=f'paper.tex:{line}',shown=v,**{a:r[a] for a in cols if a!='value'},places=places))
            claims.append(dict(id=k,value_row=k,op='identity',digits=places))
            wrows.append(dict(row_id=k,arm=r['method'],metric=r['metric'],unit=r['unit'],split='fixed archive',cohort=r['cohort'],denominator='matched eligible' if r['metric']=='lower lift' else 'stated eligible',n=r['n'],aggregation='record-level reduction',scope=f'predefined query: {k}',value=float(r['value'])))
    dump('numeric_claims.json',claims);dump('numeric_rows.json',wrows);dump('review_claims.json',rev)
    print(f'Independently recomputed {len(marked)} numeric prose tokens')


def check_proof():
    texs=['paper.tex','checklist.tex']
    assert '\\answerTODO' not in Path('checklist.tex').read_text()
    path=Path('paper.pdf'); doc=fitz.open(path); texts=[p.get_text(sort=True) for p in doc]
    def page(needle):
        pages=[i+1 for i,t in enumerate(texts) if re.search(needle,t,re.M)]
        assert len(pages)==1,(needle,pages)
        return pages[0]
    refs=page(r'^\s*(?:\d+\s+)?References\s*$'); app=page(r'^\s*(?:\d+\s+)?A\s+Borda: exact reduction'); cl=page(r'^\s*(?:\d+\s+)?NeurIPS Paper Checklist\s*$')
    blocks=[dict(id=k,kind=kind,counted=c,start=s,end=e) for k,kind,c,s,e in [('main','body',True,1,refs-1),('biblio','references',False,refs,app-1),('appendix','supplement',False,app,cl-1),('checklist','declarations',False,cl,len(doc))]]
    spec=[('fig:frontiers','figure','frontiers.pdf',r'Figure 1:'),('tab:primary','table','primary.tex',r'Table 1:'),('tab:pairs','table','pair.tex',r'Table 2:'),('tab:caps','table','caps.tex',r'Table 3:'),('tab:delete','table','deletion.tex',r'Table 4:'),('tab:open','table','scales.tex',r'Table 5:'),('tab:lifts','table','lifts.tex',r'Table 6:')]
    exhibits=[]
    for label,kind,asset,text in spec:
        pg=page(text); body=pg<refs
        blocks.append(dict(id=label,kind=kind,counted=body,start=pg,end=pg))
        exhibits.append(dict(label=label,kind=kind,assets=['generated/'+asset],page=pg,section='main' if body else 'back',count=label in {'tab:primary','tab:pairs','tab:caps'},uncertainty=label=='tab:primary'))
    sha=hashlib.sha256(path.read_bytes()).hexdigest(); rev='pdf-'+sha[:12]
    dump('layout.json',dict(total_pages=len(doc),cap=9,blocks=blocks))
    dump('proof.json',dict(revision=rev,pdf=str(path),sources=texs,main_last_page=refs-1,page_count=len(doc),exhibits=exhibits))
    from urllib.parse import urlparse
    links=[]
    for i,p in enumerate(doc,1):
        for l in p.get_links():
            assert l['kind'] in [fitz.LINK_GOTO,fitz.LINK_URI,fitz.LINK_NAMED],l
            if l['kind']==fitz.LINK_NAMED:
                assert l.get('nameddest') and l.get('page',-1)>=0,l
            if l['kind']==fitz.LINK_URI:
                assert urlparse(l['uri']).scheme in {'http','https'},l
                links.append(dict(page=i,uri=l['uri']))
            else: assert 0<=l['page']<len(doc),l
        assert p.rect.width>0 and len(texts[i-1])>100
    dump('pdf_info.json',{'sha256':sha,'bytes':path.stat().st_size,'pages':len(doc),'body_pages':refs-1,'external_links':links})
    print(f'{rev}: checked {len(doc)} pages and {len(links)} external-link occurrences')

if __name__=='__main__':
    check_numbers()
    check_proof()
