"""Compare a replay to the released result files and check PDF delivery properties."""
import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import re

KEYS = {
    'audit': 'dataset ridge a b fraction', 'box_audit': 'dataset a b fraction',
    'box_endpoints': 'dataset endpoint', 'brackets': 'dataset ridge a b',
    'datasets': 'dataset ridge', 'dose_summary': 'dataset fraction endpoint',
    'human_panel_redraws': 'trial dataset', 'mt_paired_random': 'fraction endpoint',
    'question_bootstrap': 'trial', 'random_summary': 'dataset fraction endpoint',
    'random_trials': 'dataset fraction trial', 'scores': 'dataset ridge rank',
}


def keyed_csv(path, keys):
    with path.open(newline='') as h:
        r = csv.DictReader(h)
        out = {}
        for row in r:
            k = tuple(row[col] for col in keys.split())
            assert None not in row and k not in out, (path, k)
            out[k] = row
    return out, r.fieldnames


def replay(ref, other):
    for item, keys in KEYS.items():
        a, cols = keyed_csv(ref / (item + '.csv'), keys)
        b, cols_b = keyed_csv(other / (item + '.csv'), keys)
        assert cols==cols_b and a.keys()==b.keys(), item
        for k, ra in a.items():
            rb = b[k]
            for col, x in ra.items():
                y = rb[col]
                if x==y:
                    continue
                assert not (re.fullmatch(r'[-+]?\d+',x) and re.fullmatch(r'[-+]?\d+',y)), (item,k,col,x,y)
                try:
                    close = math.isclose(float(x), float(y), rel_tol=2e-10, abs_tol=2e-10)
                except ValueError:
                    close = False
                assert close, (item,k,col,x,y)
        print(f'{item}: compared {len(a)} keyed rows')
    assert json.loads((ref/'data_flow.json').read_text())==json.loads((other/'data_flow.json').read_text())
    print('Stable numerical outputs match (integer counts exact; float abs/rel tolerance 2e-10).')


def pdf(path):
    from pypdf import PdfReader
    r = PdfReader(path)
    texts = [pg.extract_text() for pg in r.pages]
    ref, = [i for i,t in enumerate(texts) if re.search(r'^\s*References\s*\d*$', t, re.M)]
    assert 0 < ref <= 9, ref
    ck, = [i for i,t in enumerate(texts) if 'NeurIPS Paper Checklist' in t]
    assert ck > ref and sum(t.count('Answer:') for t in texts[ck:]) >= 16
    for t in texts:
        assert '[TODO]' not in t and '??' not in t and len(t) > 100
    root = r.trailer['/Root']
    if '/OpenAction' in root:
        action = root['/OpenAction'].get_object()
        assert not hasattr(action, 'get') or (action.get('/S') == '/GoTo' and '/Next' not in action)
    name_tree = root.get('/Names')
    if name_tree:
        assert '/JavaScript' not in name_tree.get_object() and '/EmbeddedFiles' not in name_tree.get_object()
    fonts, actions, seen = set(), Counter(), set()
    def examine(resource):
        resource = resource.get_object()
        for f in resource.get('/Font', {}).get_object().values() if '/Font' in resource else []:
            f = f.get_object(); name = f['/BaseFont']; fonts.add(name)
            fs = [ff.get_object() for ff in f.get('/DescendantFonts', [])] or [f]
            for child in fs:
                assert child.get('/Subtype') != '/Type3', name
                fd = child.get('/FontDescriptor')
                assert fd and any(key in fd.get_object() for key in ('/FontFile','/FontFile2','/FontFile3')), name
        for x in resource.get('/XObject', {}).get_object().values() if '/XObject' in resource else []:
            if x.idnum in seen:
                continue
            seen.add(x.idnum)
            x = x.get_object()
            if '/Resources' in x:
                examine(x['/Resources'])
    nd = r.named_destinations
    for p in r.pages:
        examine(p['/Resources'])
        assert '/AA' not in p
        for a in p.get('/Annots', []):
            a = a.get_object()
            assert a.get('/Subtype') == '/Link' and '/AA' not in a
            if '/A' in a:
                d = a['/A'].get_object()
                assert '/Next' not in d
                s = d['/S']; actions[s] += 1
                if s == '/URI':
                    assert re.match(r'https://(?:arxiv\.org|github\.com|neurips\.cc)/',d['/URI']), d
                elif s == '/GoTo':
                    dest = d['/D']
                    assert not isinstance(dest,str) or dest in nd, d
                else:
                    raise AssertionError(d)
            elif '/Dest' in a:
                dest = a['/Dest']
                assert not isinstance(dest,str) or dest in nd, dest
            else:
                raise AssertionError(a)
    assert fonts and actions['/URI']
    print(f'PDF: {ref} main-text pages; {len(r.pages)} total; {len(fonts)} embedded fonts; links {dict(actions)}.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compare', nargs=2, type=Path, metavar=('REFERENCE','REPLAY'))
    p.add_argument('--pdf', type=Path)
    args = p.parse_args()
    assert args.compare or args.pdf
    if args.compare:
        replay(*args.compare)
    if args.pdf:
        pdf(args.pdf)
