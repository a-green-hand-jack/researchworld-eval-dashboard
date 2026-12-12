"""Independent set-based verification of the saved primary episode joins and headline claims."""
import argparse
import ast
import csv
import json
import math
from pathlib import Path
from statistics import mean, stdev
from scipy.stats import t


def read_rows(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def verify(root):
    p=read_rows(root/'real_panel.csv')
    rows=read_rows(root/'primary_episodes.csv')
    summary=json.loads((root/'real.json').read_text())['grid']['16/32']
    population=set(range(len(p)))
    hits=[{i for i,v in enumerate(p) if v['gold']==v[f'p{j}']} for j in range(16)]
    assert len(p)==512 and len(rows)==3000 and len({v['id'] for v in p})==512
    errs=[]; audit_sq=[]; reuse_sq=[]; more_sq=[]
    good=bad=audcov=badpair=claimpair=0
    for i,row in enumerate(rows):
        order=list(map(int,row['panel_indices_in_order'].split()))
        assert int(row['episode'])==i and len(set(order))==len(order)==128 and set(order)<=population
        tune=set(order[:32]); audit=set(order[32:96]); fresh=population-tune
        assert audit<=fresh and len(audit)==64 and len(fresh)==480
        totals=[len(s&tune) for s in hits]
        j=totals.index(max(totals)); assert int(row['winner'])==j
        tuned=totals[j]/32; target=len(hits[j]&fresh)/480
        assert tuned==float(row['tune']) and target==float(row['target'])
        win=hits[j]-hits[0]; loss=hits[0]-hits[j]
        tgt_delta=(len(win&fresh)-len(loss&fresh))/480
        assert tgt_delta==float(row['target_gain'])
        assert len(win&audit)==int(row['wins']) and len(loss&audit)==int(row['losses'])
        assert float(row['audit'])==len(hits[j]&audit)/64
        up=totals[j]>totals[0]
        assert up==ast.literal_eval(row['naive'])
        good+=up; bad+=up and tgt_delta<=0
        l,u=ast.literal_eval(row['ci_audit']); audcov+=l<=target<=u
        claim=ast.literal_eval(row['paired']); claimpair+=claim; badpair+=claim and tgt_delta<=0
        errs.append(tuned-target); reuse_sq.append((tuned-target)**2); audit_sq.append((float(row['audit'])-target)**2)
        s2=set(order[:40]); f2=population-s2
        m=[len(z&s2) for z in hits]; best=m.index(max(m)); a2=m[best]/40; t2=len(hits[best]&f2)/472
        assert a2==float(row['equal_tune']) and t2==float(row['equal_target'])
        more_sq.append((a2-t2)**2)
    check=summary['tune']['bias']
    e=mean(errs); d=t.ppf(.975,len(errs)-1)*stdev(errs)/math.sqrt(len(errs))
    for key,x in [('value',e),('lo',e-d),('hi',e+d)]: assert abs(check[key]-x)<1e-12
    for k,lst in [('tune',reuse_sq),('audit',audit_sq),('equal_tune',more_sq)]:
        assert abs(summary[k]['rmse']['value']-math.sqrt(mean(lst)))<1e-12
    v=summary['naive']['false_given_approval']; assert (v['k'],v['n'])==(bad,good)
    for x,k in [(summary['ci_audit']['coverage'],audcov),(summary['paired']['false_all'],badpair),
                (summary['paired']['approval'],claimpair)]: assert (x['k'],x['n'])==(k,len(rows))
    print(f'Independent set joins: {len(rows)} episodes; bias {100*e:.6f} pp; bad/approval {bad}/{good}; audit coverage {audcov}/{len(rows)}; paired false/all {badpair}/{len(rows)}.')

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('results',type=Path,nargs='?',default=Path('results')); verify(p.parse_args().results)
