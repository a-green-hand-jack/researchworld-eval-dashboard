"""Reduce exact case decisions over cuts, independent of display adapters."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
from statistics import median

from .census import CAPS, CLASSES, RULES, has, jsonl_writer, read_jsonl, widths
from .sources import dump

PATTERNS = ('both','mean_only','median_only','neither')
BRANCHES = ('visible_at_a_fixed_cell','not_visible_but_onset_at_most_20pp','onset_over_20pp')


def flag(a,b):
    return 'both' if a and b else 'mean_only' if a else 'median_only' if b else 'neither'


def view(case,ks,endpoint):
    seen = dict.fromkeys(RULES,False)
    for cut in case['cuts']:
        for k in ks:
            a,b=(has(k,cut[endpoint][r]['min_k']) for r in RULES)
            seen['mean'] |= a and not b
            seen['median'] |= b and not a
    return seen


def record(key,case,ks):
    assert case['status']=='exact' and tuple(F(c['cap_exact']) for c in case['cuts'])==CAPS
    v,w=(view(case,ks,endpoint) for endpoint in ('margin','sole'))
    row=dict(id=key,near_top=case['near_top'],ungridded_margin_class=case['class'],
             margin_grid_pattern=flag(*[v[r] for r in RULES]),sole_grid_pattern=flag(*[w[r] for r in RULES]))
    onset = {}
    for r in RULES:
        d = case['directions'][r]
        a = min((F(x['lo']) for x in d['intervals']),default=None)
        if a is None:
            assert not v[r] and d['max_width_exact'] is None
            onset[r]=dict(onset=None,branch_status='no_direction',max_span=None)
            continue
        upper = max(CAPS)
        assert not v[r] or a<=upper
        branch = BRANCHES[0] if v[r] else BRANCHES[1] if a<=upper else BRANCHES[2]
        onset[r] = dict(onset=str(a),branch_status=branch,max_span=d['max_width_exact'])
    row['margin_directions']=onset
    return row


def summary(rows,name):
    rec=dict(cohort=name,n=len(rows))
    for e in ('margin','sole'):
        cnt=Counter(r[e+'_grid_pattern'] for r in rows)
        rec[e+'_grid']={v:cnt[v] for v in PATTERNS}
    cross=Counter((r['ungridded_margin_class'],r['margin_grid_pattern']) for r in rows)
    rec['margin_grid_by_ungridded_margin_class']={c:{v:cross[c,v] for v in PATTERNS} for c in CLASSES}
    rev = [r for r in rows if r['ungridded_margin_class']=='reversal']
    ct=Counter(sum(F(r['margin_directions'][a]['max_span'])>F(1,1000) for a in RULES) for r in rev)
    pv=Counter(r['margin_grid_pattern'] for r in rev)
    br=Counter(tuple(r['margin_directions'][a]['branch_status'] for a in RULES) for r in rev)
    rec['among_exact_margin_reversals']=dict(n=len(rev),
        width_over_0_1pp={'both':ct[2],'one':ct[1],'neither':ct[0]},
        direction_seen_at_any_margin_cut={v:pv[v] for v in PATTERNS},
        median_width_pp={a:str(median([100*F(r['margin_directions'][a]['max_span']) for r in rev])) if rev else None for a in RULES},
        joint_branch_status_counts=[dict(mean=a,median=b,n=br[a,b]) for a in BRANCHES for b in BRANCHES],
        branch_marginals={side:{b:sum(r['margin_directions'][side]['branch_status']==b for r in rev) for b in BRANCHES} for side in RULES})
    assert sum(rec['margin_grid'].values())==sum(rec['sole_grid'].values())==len(rows)
    assert sum(br.values())==len(rev)
    assert rec['margin_grid']['both']==pv['both']
    return rec


def run(root, exhibit=None):
    exp=json.loads(exhibit.read_text()) if exhibit else None
    panels={}
    for p in ('helm','hf'):
        roster=read_jsonl(root/f'{p}-roster.jsonl.gz')
        cases=read_jsonl(root/f'{p}-cases.jsonl.gz')
        meta=json.loads((root/f'{p}-summary.json').read_text())
        ks=widths(meta['m']); assert ks==meta['cut_widths']
        assert cases.keys()=={k for k,r in roster.items() if r['pair_target']}
        rows=[record(k,v,ks) for k,v in cases.items()]
        with jsonl_writer(root/f'{p}-grid-visibility-cases.jsonl.gz') as add:
            for row in rows:
                assert row['near_top']==roster[row['id']]['near_top']
                add(row)
        rec={c:summary([r for r in rows if c=='full' or r['near_top']],c) for c in ('full','near_top')}
        panels[p]=dict(cohorts=rec,cap_cuts_pp=meta['cut_caps_pp'],width_cuts=ks,margin_pp=meta['margin_pp'])
        if exp:
            for c,r in rec.items():
                cert=r['among_exact_margin_reversals']
                figure=exp[p]['cohorts'][c]['reversals']
                assert all(figure[k]==cert[k] for k in figure),(p,c,figure,cert)
    dump(root/'grid-visibility.json',panels)
    print('checked case-level margin and strict grid visibility, joint widths, and exact branch onsets' +
          ('; all exhibit joint reductions agree' if exp else ''),flush=True)


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('--primary',type=Path,required=True)
    ap.add_argument('--compare-exhibit',type=Path)
    a=ap.parse_args()
    run(a.primary,a.compare_exhibit)
