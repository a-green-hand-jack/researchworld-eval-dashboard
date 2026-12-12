"""Read back paired influence-witness coverage under common edit and evaluation limits."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

from .reduce import write_csv
from .run import BASE, read

LIMIT = 128  # conceptual profile evaluations; not new fits or wall seconds


def derive(results):
    cases = [c for c in read(results/'cases.jsonl.gz') if
             (c['sample'],c['rep'],c['variant'],c['ridge'],c['regime'],c['mask'],c['stratum'])==
             ('native',0,'primary',BASE,'arena','all','hard')]
    N, = {c['fit_rows'] for c in cases}
    assert len(cases)==len({(c['model_i'],c['model_j']) for c in cases})
    rows, summary = [],[]
    for anchor,k in [('absolute_50',50),('fit_1pct_floor',N//100)]:
        counts=Counter()
        for c in cases:
            r=dict(anchor=anchor,k=k,effort_limit=LIMIT,model_i=c['model_i'],model_j=c['model_j'],
                   named_order=c['named_order'],upper_model=c['upper_model'],lower_model=c['lower_model'],
                   fit_rows=N,eligible_rows=c['editable_rows'],L_analytic=c['L_analytic'])
            for m in ('static','adaptive'):
                b=c['methods'][m]
                assert b['tested']==b['refits']+b['reused']
                u=b['U']
                if u is not None:
                    # Both paths stop at the first verified crossing. Static scans
                    # strictly increasing prefixes; adaptive's forced D prefix
                    # cannot cross on a hard case (D < L_q), then grows by one.
                    assert b['status']=='witness' and b['max_tested_k']==u==b['witness']['k']
                    assert b['witness']['gap'] < -b['witness']['gap_error'] and b['tested']>0
                r.update({f'{m}_first_U':u,f'{m}_tested':b['tested'],f'{m}_refits':b['refits'],
                          f'{m}_reused':b['reused'],f'{m}_status':b['status'],
                          f'{m}_max_tested_k':b['max_tested_k'],
                          f'{m}_qualifies':u is not None and u<=k and b['tested']<=LIMIT})
            h,s=r['static_qualifies'],r['adaptive_qualifies']
            r['joint_state']='both' if h and s else 'static_only' if h else 'adaptive_only' if s else 'neither'
            counts[r['joint_state']]+=1
            rows.append(r)
        assert sum(counts.values())==len(cases)
        summary.append(dict(anchor=anchor,k=k,effort_limit=LIMIT,fit_rows=N,case_count=len(cases),
                            **{v:counts[v] for v in ('both','static_only','adaptive_only','neither')}))
    return rows,summary


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('results'))
    p.add_argument('--out',type=Path,default=Path('supplement'))
    a=p.parse_args(); a.out.mkdir(parents=True,exist_ok=True)
    cases,summary=derive(a.results)
    write_csv(a.out/'paired_effort_cases.csv',cases)
    write_csv(a.out/'paired_effort_summary.csv',summary)
    print(summary)


if __name__=='__main__':
    main()
