#!/usr/bin/env python3
"""Inspect the exact PDF's page budget, displays and permitted link actions."""
import argparse
from collections import Counter
from pathlib import Path
import re
from urllib.parse import urlparse
import fitz


def preflight(path, against):
    doc = fitz.open(path)
    txt = [p.get_text() for p in doc]
    assert all(p.rect.width == 612 and p.rect.height == 792 for p in doc)
    contents = '\n'.join(txt)
    refs = next(i for i,p in enumerate(txt) if p.splitlines()[0] == 'References')
    assert refs <= 9 and 'Conclusion' in txt[refs-1]
    for name, n in [('Table',6),('Figure',2)]:
        for i in range(1,n+1):
            assert re.search(rf'(?m)^{name} {i}:', contents), (name,i)
    checklist = next(i for i,p in enumerate(txt) if p.splitlines()[0] == 'NeurIPS Paper Checklist')
    assert checklist > refs and contents.count('Justification:')==16 and 'answerTODO' not in contents
    links = Counter()
    destinations = doc.resolve_names()
    all_uris = set()
    for page in doc:
        for d in page.get_links():
            if d['kind']==fitz.LINK_URI:
                url = urlparse(d['uri'])
                assert url.scheme=='https' and url.hostname in {'arxiv.org','www.jmlr.org','github.com','huggingface.co','neurips.cc'}, d
                all_uris.add(d['uri'])
            elif d['kind']==fitz.LINK_NAMED:
                assert d['nameddest'] in destinations and 0<=destinations[d['nameddest']]['page']<len(doc), d
                assert doc.xref_get_key(d['xref'], 'A/S')[1]=='/GoTo', d
            elif d['kind']==fitz.LINK_GOTO:
                assert 0<=d['page']<len(doc), d
            else:
                raise AssertionError(f'unexpected link: {d}')
            links[d['kind']] += 1
        assert all(a.type[1] not in ('FileAttachment', 'Screen', 'RichMedia') for a in (page.annots() or []))
    assert doc.embfile_count()==0
    action_type, action = doc.xref_get_key(doc.pdf_catalog(), 'OpenAction')
    if action_type != 'null':
        assert action_type == 'xref'
        xref = int(action.split()[0])
        assert doc.xref_get_key(xref, 'S')[1] == '/GoTo'
        dest_type, dest = doc.xref_get_key(xref, 'D')
        page_ref = re.match(r'\[\s*(\d+)\s+0\s+R\b', dest)
        assert dest_type == 'array' and page_ref and int(page_ref[1]) in {p.xref for p in doc}
    assert doc.xref_get_key(doc.pdf_catalog(), 'AA')[0]=='null'
    print(f'{path}: {refs} main pages, {len(doc)} total; 6 tables, 2 figures, 16 answers; {sum(links.values())} valid links ({len(all_uris)} distinct external targets)')
    if against:
        a = fitz.open(against)
        assert txt == [p.get_text() for p in a]
        for p,q in zip(doc,a):
            assert p.get_pixmap(alpha=False).samples == q.get_pixmap(alpha=False).samples, p.number
        print(f'Text and rendered pages match {against}')
    print('\n'.join(sorted(all_uris)))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pdf', type=Path)
    p.add_argument('--against', type=Path)
    a = p.parse_args()
    preflight(a.pdf,a.against)
