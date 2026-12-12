"""Check display inventory, page limit and link actions in the exact integrated PDF."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import re
from urllib.parse import urlparse

import fitz
from pypdf import PdfReader
from pypdf.generic import ArrayObject, DictionaryObject


def verify(path):
    checked=PdfReader(path)
    named=checked.named_destinations
    for name,d in named.items():
        assert 0 <= checked.get_destination_page_number(d) < len(checked.pages), name
    root=checked.trailer['/Root']
    assert '/AA' not in root
    if '/Names' in root:
        assert set(root['/Names']) == {'/Dests'}
    counts=Counter()
    doc_open=root.get('/OpenAction')
    if doc_open is not None:
        act=doc_open.get_object()
        if isinstance(act,DictionaryObject):
            assert act['/S']=='/GoTo'
            act=act['/D']
        # Opening Fit view must navigate to a page in this document.
        assert isinstance(act,ArrayObject) and any(act[0]==p.indirect_reference for p in checked.pages)
        counts['document opening GoTo']+=1
    web=set()
    for n,p in enumerate(checked.pages):
        assert '/AA' not in p
        for h in p.get('/Annots', []):
            a=h.get_object()
            assert a.get('/Subtype')=='/Link' and '/AA' not in a
            k=a.get('/A')
            if k is None:
                assert str(a['/Dest']) in named
                counts['direct destination']+=1
            elif k['/S']=='/GoTo':
                assert str(k['/D']) in named
                counts['internal GoTo']+=1
            elif k['/S']=='/URI':
                uri=str(k['/URI'])
                assert urlparse(uri).scheme=='https'
                web.add(uri)
                counts['HTTPS URI']+=1
            else:
                raise ValueError(f'Unexpected action type on page {n+1}: {k}')
        p_rect=p.mediabox
        assert tuple(map(float,p_rect))==(0.,0.,612.,792.), p_rect
    with fitz.open(path) as pdf:
        txt=[p.get_text() for p in pdf]
        result=next(i for i,t in enumerate(txt,1) if '\nReferences\n' in t)
        impact=next(i for i,t in enumerate(txt,1) if '\nImpact Statement\n' in t)
        assert impact<=8 and result>=impact
        pattern=r'(?:^|\n)(Table [1-7]|Figure 1)\.\s'
        displays=[(m,i) for i,t in enumerate(txt,1) for m in re.findall(pattern,t)]
        assert set(m for m,i in displays)=={'Figure 1', *(f'Table {i}' for i in range(1,8))} and len(displays)==8, displays
        for p in pdf:
            # Check typographic elements are on page; intentionally ignore margin line numbers.
            for words in p.get_text('words'):
                r=fitz.Rect(words[:4])
                assert r in p.rect, (p.number,words)
    print(f'{path}: {len(checked.pages)} pages; impact/refs begin pp. {impact}/{result}; display pages {displays}')
    print(f'All {len(named)} named destinations resolve; {dict(counts)}; no file or unexpected link actions.')
    for target in sorted(web):
        print(target)


if __name__=='__main__':
    a=ArgumentParser()
    a.add_argument('pdf',type=Path)
    verify(a.parse_args().pdf)
