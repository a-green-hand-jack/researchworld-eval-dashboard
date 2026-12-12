#!/usr/bin/env python3
"""Check exact PDF page/exhibit presence and PDF actions. Render audit is separate."""
import json
import hashlib
from pathlib import Path
import re
import fitz

ROOT=Path(__file__).resolve().parents[1]

def check(root=ROOT):
    paper=root/'paper'; p=paper/'main.pdf'; out=root/'results'/'view_audit'; out.mkdir(parents=True,exist_ok=True)
    revision=hashlib.sha256(p.read_bytes()).hexdigest()
    doc=fitz.open(p); texts=[page.get_text() for page in doc]
    ref=next(i for i,t in enumerate(texts,1) if t.splitlines()[0]=='References')
    appendix=next(i for i,t in enumerate(texts,1) if 'Archive support' in t and t.splitlines()[0]=='A')
    checklist=next(i for i,t in enumerate(texts,1) if t.splitlines()[0]=='NeurIPS Paper Checklist')
    assert ref-1<=9 and ref<appendix<checklist
    bold=''.join(texts[checklist-1:]); assert 'Declaration of LLM usage' in bold and '[TODO]' not in bold
    sources=['main.tex','abstract_result.tex','intro_result.tex','results_text.tex','discussion_result.tex','checklist.tex']
    style=open(paper/'build'/'main.log').read()
    assert not re.search(r'Overfull|(?:LaTeX|Package natbib) Warning:.*(?:undefined|multiply defined)',style)
    assets={
        'Figure 1':('fig:flow','flow.pdf'), 'Figure 2':('fig:forest','forest.pdf'),
        'Figure 3':('fig:curves','curves.pdf'), 'Table 1':('tab:main','main_table.tex'),
        'Table 2':('tab:data','data_table.tex'), 'Table 3':('tab:secondary','secondary_table.tex'),
        'Table 4':('tab:stress','stress_table.tex'), 'Table 5':('tab:sens','sensitivity_table.tex'),
    }
    n=len(doc); ex=[]
    layout={'total_pages':n,'cap':9,'blocks':[dict(id='main',kind='body',counted=True,start=1,end=ref-1),
             dict(id='bibliography',kind='references',counted=False,start=ref,end=appendix-1),
             dict(id='appendix',kind='supplement',counted=False,start=appendix,end=checklist-1),
             dict(id='checklist',kind='declarations',counted=False,start=checklist,end=n)]}
    for flag,(label,path) in assets.items():
        pages=[i for i,t in enumerate(texts,1) if flag+':' in t]
        assert len(pages)==1
        page=pages[0]; kind=flag.split()[0].lower()
        ex.append(dict(label=label,kind=kind,assets=['generated/'+path],page=page,section='main' if page<ref else 'back',
                       count=False,uncertainty=label in ('fig:forest','fig:curves')))
        layout['blocks'].append(dict(id=label,kind=kind,counted=page<ref,start=page,end=page))
    allowed=[]
    for page in doc:
        for link in page.get_links():
            annot=doc.xref_object(link['xref'])
            if '/S /GoTo' in annot: continue
            assert '/S /URI' in annot and link['kind']==fitz.LINK_URI
            u=link['uri']; assert u.startswith(('https://neurips.cc/','https://arxiv.org/abs/','https://huggingface.co/spaces/'))
            allowed.append(u)
    manifest=dict(revision=revision,pdf='main.pdf',sources=sources,main_last_page=ref-1,page_count=n,exhibits=ex)
    for f,d in [('proof_inventory',manifest),('rendered_pages',layout),('links',sorted(set(allowed)))]:
        (out/f'{f}.json').write_text(json.dumps(d,indent=2)+'\n')
    print('PDF',revision,':',ref-1,'content pages of',n,'total and',len(ex),'placed exhibits')
    print('Caption pages:',', '.join(f"{e['label']}={e['page']}" for e in ex))

if __name__=='__main__': check()
