"""Check the offered PDF itself; optionally provide raster pages for human inspection."""
from collections import Counter
from pathlib import Path
import argparse
import re
import pymupdf as fitz


def inspect(pdf, raster=None):
    d=fitz.open(pdf)
    texts=[p.get_text(sort=True) for p in d]
    refs=[i for i,s in enumerate(texts) if re.search(r'^\s*(?:\d+\s+)?References\s*$',s,re.M)]
    if not refs:
        refs=[i for i,s in enumerate(texts) if 'References' in s and 'Inference on Winners' in s]
    assert len(refs)==1 and 0<refs[0]<=9, refs
    assert all(abs(p.rect.width-612)<1 and abs(p.rect.height-792)<1 for p in d)
    art='\n'.join(texts)
    required=['A Score Is Not an Audit','NeurIPS Paper Checklist','Exact inference details',
              'Mechanism and power', 'Disagr.', 'Positive detected', 'Reuse, simultaneous']
    for token in required: assert token in art, token
    for i in range(1,5): assert f'Table {i}:' in art, i
    assert 'Figure 1:' in art and 'TODO' not in art
    types=Counter(); uris=set(); destinations=d.resolve_names()
    for i,p in enumerate(d):
        for lnk in p.get_links():
            kind=lnk['kind']; types[kind]+=1
            assert p.rect.contains(lnk['from']), (i+1,lnk)
            if kind==fitz.LINK_GOTO:
                assert 0<=lnk['page']<len(d), (i+1,lnk)
            elif kind==fitz.LINK_NAMED and lnk.get('nameddest') in destinations:
                target=destinations[lnk['nameddest']]
                assert target['page']==lnk['page'] and 0<=lnk['page']<len(d), (i+1,lnk,target)
            elif kind==fitz.LINK_URI:
                uri=lnk['uri']; assert uri.startswith(('https://','http://')), (i+1,lnk)
                uris.add(uri)
            else:
                raise AssertionError(f'Unexpected action on p. {i+1}: {lnk}')
        if raster:
            raster.mkdir(exist_ok=True,parents=True)
            p.get_pixmap(matrix=fitz.Matrix(1.2,1.2),alpha=False).save(raster/f'page-{i+1:02d}.png')
    print(f'{pdf}: {refs[0]} content pages, {len(d)} total, US Letter; actions {dict(types)}')
    for u in sorted(uris): print(u)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('pdf',type=Path); p.add_argument('--raster',type=Path); a=p.parse_args();
    inspect(a.pdf,a.raster)
