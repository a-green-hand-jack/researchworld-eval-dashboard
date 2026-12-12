"""Read back primary evidence and validate its display keys and paired counts."""
from argparse import ArgumentParser
from fractions import Fraction as F
import json
from pathlib import Path

from .census import CAPS, RULES, read_jsonl, summarize
from .frontier import compare


def check(output):
    for panel in ('helm','hf'):
        summary = json.loads((output/f'{panel}-summary.json').read_text())
        roster = read_jsonl(output/f'{panel}-roster.jsonl.gz')
        cases = read_jsonl(output/f'{panel}-cases.jsonl.gz')
        assert len(roster)==summary['eligible_n']
        assert len(cases)==summary['paired_n']
        assert cases.keys()=={k for k,r in roster.items() if r['pair_target']}
        assert sum(r['near_top'] for r in roster.values())==summary['near_top_n']
        m = summary['m']
        for k,row in cases.items():
            r = roster[k]
            assert row['panel']==summary['panel']==r['panel']
            assert row['baseline_mean_rank']==r['baseline_mean_rank']
            assert row['near_top']==r['near_top']==(r['baseline_mean_rank']<=r['rank_cutoff'])
            assert row['status']=='exact'
            f = [[None if z is None else F(z) for z in row['fronts'][rule]] for rule in RULES]
            assert all(len(z)==m+1 for z in f)
            result,intervals = compare(*f)
            assert result==row['class']
            for rule,d in intervals.items():
                packed = row['directions'][rule]
                exact = d['max_width']
                assert packed['max_width_exact']==(str(exact) if exact is not None else None)
                assert packed['max_width_pp']==(float(exact*100) if exact is not None else None)
                assert (packed['thin'],packed['singleton_only'],packed['has_singleton']) == (d['thin'],d['singleton_only'],d['has_singleton'])
                assert [(a['k'],F(a['lo']),None if a['hi_included'] else F(a['hi'])) for a in packed['intervals']]==d['intervals']
            assert tuple(F(x['cap_exact']) for x in row['cuts'])==CAPS
            for cut in row['cuts']:
                for rule,inv in zip(RULES,f):
                    n, ns, nt = (cut[a][rule]['min_k'] for a in ('margin','sole','shared_or_better'))
                    assert (m+1 if nt is None else nt) <= (m+1 if ns is None else ns) <= (m+1 if n is None else n)
                    assert n==next((k for k,z in enumerate(inv) if z is not None and z<=F(cut['cap_exact'])),None)
        for s in summary['subsets']:
            assert s['cohort'] in ('full','near_top')
            chosen = [r for r in cases.values() if s['cohort']=='full' or r['near_top']]
            assert summarize(chosen,m,s['cohort'])==s
            grid = s['grid']
            assert len({(g['k'],g['cap_exact'],g['endpoint']) for g in grid})==len(grid)
        print(f'{panel}: verified {len(cases)} unique paired cases joined to {len(roster)} roster keys and all grid totals')


if __name__=='__main__':
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('--results',type=Path,required=True)
    check(ap.parse_args().results)
