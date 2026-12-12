"""Secondary paired audit: risk conditional on rerun agreement minus one-call risk.

This compares selective error rates for different denominators/workloads, not
same-cap policies and not a causal effect of acquiring an extra explanation.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from audit.outcomes import with_interval
from audit.summarize import bootstrap


def summarise(source, out):
    params = json.loads((source / 'summary.json').read_text())
    stage = params['stage']
    counts = pd.read_parquet(source / 'case_counts.parquet')
    rows = []
    for (cell, estimator, k), frame in counts.groupby(['cell', 'estimator', 'k']):
        g = frame.sort_values('position')
        dataset = cell.split('-')[0]
        n = len(g)
        w = bootstrap(stage, dataset, n, params['design']['bootstrap_reps'])
        wa, na, wb, nb = (g[c].to_numpy() for c in ('wrong_agreeing_pairs', 'agreeing_pairs', 'wrong', 'display'))
        avg = lambda a, b: np.divide(a, b, out=np.full(a.shape, np.nan), where=b > 0)
        boot = avg(w @ wa, w @ na) - avg(w @ wb, w @ nb)
        totals = {c: int(g[c].sum()) for c in ('wrong_agreeing_pairs', 'agreeing_pairs', 'wrong', 'display')}
        nums = [(x.sum(), y.sum()) for x, y in [(wa, na), (wb, nb)]]
        point = float(nums[0][0] / nums[0][1] - nums[1][0] / nums[1][1]) if min(x[1] for x in nums) else None
        compare = with_interval(point, None, None, int((nb > 0).sum()), boot)
        rows.append(dict(cell=cell, estimator=estimator, k=int(k),
                         estimate=compare, case_support_one_call=int((nb > 0).sum()),
                         case_support_agreement=int((na > 0).sum()), **totals,
                         any_wrong_cases=int((g.wrong > 0).sum()),
                         all_wrong_cases=int((g.wrong == g.scheduled).sum()),
                         any_nondisplay_cases=int((g.nondisplay > 0).sum()),
                         unique_cases=int((g.exact_status == 'unique').sum()),
                         tied_cases=int((g.exact_status == 'tied').sum()),
                         null_cases=int((g.exact_status == 'null').sum())))
    out.write_text(json.dumps(dict(stage=stage, contrast='wrong among agreeing pairs minus wrong among displays',
                                   interpretation='different workloads and coverage; not a same-cap policy contrast',
                                   cells=rows), indent=2, allow_nan=False) + '\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('out', type=Path)
    a = p.parse_args()
    with threadpool_limits(1):
        summarise(a.source, a.out)


if __name__ == '__main__':
    main()
