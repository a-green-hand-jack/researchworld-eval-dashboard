"""Countercheck saved claims from source matrices, and inspect the offered PDF."""
import argparse
from collections import Counter
import csv
import hashlib
from itertools import combinations
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
from pypdf import PdfReader

from acquire import ROOT, ensure_inputs
from analyze import helm, openllm

NAMES = ['mean', 'median', 'quartile']
EPS_VERIFY = 1e-12


def score(x, rule):
    # Separate implementation from the production solver.
    if rule == 'mean':
        return x.sum(axis=-1) / x.shape[-1]
    divisor = 2 if rule == 'median' else 4
    j = (x.shape[-1] - 1) // divisor
    return np.sort(x, axis=-1)[...,j]


def load_csv(file):
    with file.open(newline='') as f:
        return list(csv.DictReader(f))


def bounds(x, rows, rule):
    base = score(x, rule)
    return np.array([np.max(np.delete(base, i))+0.001 for i in rows])


def independent_results(out):
    ensure_inputs(False)
    target = load_csv(out/'targets.csv')
    main = load_csv(out/'headline.csv')
    checks = {}
    for board, builder in [('helm',helm),('openllm',openllm)]:
        x, ids, *_ = builder()
        d = x.shape[1]
        b = (d+3)//4
        # Independently recompute the target cohort on this complete board.
        can_target = np.ones(len(x), dtype=bool)
        for r in NAMES:
            z = score(x,r)
            can_target &= (z < z.max() - EPS_VERIFY)
        eligible = sorted(np.flatnonzero(can_target), key=lambda i:(-score(x[i], 'mean'), i))
        rows = np.array(eligible)
        baseline = {}
        for r in NAMES:
            saved = [s for s in target if s['board']==board and s['rule']==r]
            assert [s['target'] for s in saved]==[ids[i] for i in rows]
            t = bounds(x, rows, r)
            z = x[rows]
            if board=='openllm':
                # Actual board: exhaust every size-b subset, no frontier formulas.
                candidate_scores = []
                for layout in combinations(range(d), b):
                    edited = z.copy()
                    for j in layout:
                        edited[:,j] = np.clip(edited[:,j]+.1, 0, 1)
                    candidate_scores.append(score(edited,r))
                passes = np.asarray(candidate_scores) >= t - EPS_VERIFY
                can = passes.any(axis=0)
                other = [s for s in main if s['board']==board and s['rule']==r][0]
                assert abs(float(other['random_mean_fraction']) - passes[:,:20].mean()) < 1e-13
            else:
                capped = np.minimum(z+.1, 1.)
                can = []
                for zz, hh, tt in zip(z, capped, t):
                    # For each real row either construct a passing edit or audit
                    # an upper bound that no at-most-b subset can exceed.
                    if r=='mean':
                        best = sorted(range(d), key=lambda k: hh[k]-zz[k], reverse=True)[:b]
                    else:
                        best = [k for k in range(d) if zz[k] < tt and hh[k] >= tt][:b]
                    y = zz.copy()
                    y[best] = hh[best]
                    can.append(score(y,r) >= tt-EPS_VERIFY)
                can = np.array(can)
            assert np.array_equal(can, [int(s['success']) for s in saved])
            baseline[r] = can[:20]
        for row in [r for r in main if r['board']==board]:
            r = row['rule']
            assert int(row['first'])==baseline[r].sum()
            if r!='mean':
                plus = (baseline[r] & ~baseline['mean']).sum()
                minus = (~baseline[r] & baseline['mean']).sum()
                assert (int(row['plus']), int(row['minus'])) == (plus,minus)
                assert (plus-minus)/20 == float(row['rule_minus_mean_fraction']) or abs((plus-minus)/20 - float(row['rule_minus_mean_fraction']))<1e-13
        checks[board] = {'targets_verified': len(rows), 'primary_wins': {r:int(baseline[r].sum()) for r in NAMES},
                         'method': 'all actual size-b task sets' if board=='openllm' else 'constructed optimum / coordinate bound'}
    return checks


def proof(pdf, aux=None, log=None):
    r = PdfReader(pdf, strict=True)
    root = r.trailer['/Root']
    assert '/OpenAction' not in root or root['/OpenAction'].get_object().get('/S') in (None, '/GoTo')
    assert '/AA' not in root
    links, urls, fonts = Counter(), set(), set()
    named = r.named_destinations

    def resources(obj):
        obj = obj.get_object()
        for f in obj.get('/Font', {}).get_object().values() if '/Font' in obj else []:
            font = f.get_object()
            subtype = font.get('/Subtype')
            assert subtype != '/Type3'
            fonts.add(str(font.get('/BaseFont')))
            ff = font['/DescendantFonts'][0].get_object() if subtype=='/Type0' else font
            info = ff['/FontDescriptor'].get_object()
            assert any(k in info for k in ['/FontFile','/FontFile2','/FontFile3']),font
        for x in obj.get('/XObject', {}).get_object().values() if '/XObject' in obj else []:
            y = x.get_object()
            if '/Resources' in y:
                resources(y['/Resources'])

    for page in r.pages:
        resources(page['/Resources'])
        for a in page.get('/Annots', []):
            obj = a.get_object()
            assert obj['/Subtype']=='/Link' and '/AA' not in obj
            if '/A' in obj:
                act = obj['/A'].get_object()
                s = str(act['/S'])
                assert '/Next' not in act
                links[s] += 1
                if s=='/URI':
                    u = str(act['/URI'])
                    assert urlsplit(u).scheme in ('http','https') and urlsplit(u).netloc, act
                    urls.add(u)
                elif s=='/GoTo':
                    assert isinstance(act['/D'], list) or str(act['/D']) in named
                else:
                    raise AssertionError(f'Unexpected PDF action: {act}')
            else:
                assert '/Dest' in obj
                links['direct_destination'] += 1
    report = {'sha256': hashlib.sha256(pdf.read_bytes()).hexdigest(), 'pages': len(r.pages),
              'link_counts': links, 'external_urls': sorted(urls), 'embedded_fonts': sorted(fonts)}
    if aux is not None:
        s = aux.read_text()
        end = int(re.search(r'\\newlabel\{end:main\}\{\{[^}]+\}\{(\d+)\}',s)[1])
        assert 0 < end <= 9
        report['last_main_page'] = end
    if log is not None:
        assert not re.search(r'^(!|Overfull|LaTeX Warning:|Package .* Warning:)',log.read_text(),re.M)
    return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--results', action='store_true')
    ap.add_argument('--out', type=Path, default=ROOT/'outputs')
    ap.add_argument('--pdf', type=Path, default=ROOT/'paper'/'paper.pdf')
    ap.add_argument('--built', action='store_true', help='also check current .aux and .log')
    args = ap.parse_args()
    result = {'pdf': proof(args.pdf, args.pdf.with_suffix('.aux') if args.built else None,
                           args.pdf.with_suffix('.log') if args.built else None)}
    if args.results:
        result['countercheck'] = independent_results(args.out)
    print(json.dumps(result, indent=2))
