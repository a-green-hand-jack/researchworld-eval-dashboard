"""Independent arithmetic checks on pinned, delivered request exports (not a production estimator)."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from check_design import bounds


def check(root):
    req = pd.read_csv(root / 'exports/requests.csv.gz')
    pol = pd.read_csv(root / 'exports/policies.csv.gz')
    diag = pd.read_csv(root / 'exports/diagnostics.csv.gz')
    summary = pd.read_csv(root / 'summaries/c1.csv')
    c1 = req.loc[req.replicate == 4].copy()
    c1['failed'] = c1.signed_error + c1.nonemission
    c1 = c1.groupby(['dataset', 'model', 'cap', 'estimator']).failed.agg(['sum', 'size']).reset_index()
    for n in c1['size'].unique():
        lo, hi = bounds(n)
        m = c1['size'] == n
        k = c1.loc[m, 'sum'].astype(int)
        c1.loc[m, 'decision'] = np.where(hi[k] <= .1, 'reliable', np.where(lo[k] > .1, 'unreliable', 'unresolved'))
    joined = c1.merge(summary, on=['dataset', 'model', 'cap', 'estimator'], validate='one_to_one')
    assert len(joined) == len(summary) == len(c1) == 60
    assert (joined.decision_x == joined.decision_y).all()
    print(c1.groupby(['cap', 'decision']).size().to_string())

    expr = 'dataset=="acs" and model=="gb" and cap==8'
    focal = req.query(expr + ' and estimator=="permutation" and replicate>=4')
    print('focal cases/requests:', focal.case.nunique(), len(focal))
    print('focal strict signed, unsigned, 1%-tolerant, 5%-tolerant errors:',
          focal[['signed_error', 'unsigned_error', 'tolerant_error_1pct', 'tolerant_error_5pct']].sum().to_list())
    ded = focal[focal.replicate == 4]
    k, n = int(ded.signed_error.sum()), len(ded)
    lo, hi = bounds(n)
    print('focal designated failures and interval:', k, n, lo[k], hi[k])
    d = diag.query(expr)
    print('focal agreement, wrong-agreement mass, conditional risk:', d.agreement.mean(), d.wrong_agree.mean(),
          d.wrong_agree.sum() / d.agreement.sum())
    print('mode minus exact, all evaluation runs and first evaluation seed:',
          (focal.modal_error - focal.signed_error).mean(), int((ded.modal_error - ded.signed_error).sum()) / n)

    p = pol.query(expr + ' and replicate>=4').pivot(index=['case', 'replicate'], columns='policy', values=['accepted', 'wrong'])
    for sample, frame in [('evaluation', p), ('dedicated', p.query('replicate==4'))]:
        for a, b in [('contrast_matched', 'split'), ('contrast_coverage65', 'always')]:
            aa, bb = frame.accepted[a].astype(bool), frame.accepted[b].astype(bool)
            print(sample, a, 'vs', b, ': stratum, attempted, wrong by A, wrong by B')
            for name, mask in [('both', aa & bb), ('A-only', aa & ~bb), ('B-only', ~aa & bb), ('neither', ~aa & ~bb)]:
                print(name, int(mask.sum()), int(frame.wrong[a][mask].sum()), int(frame.wrong[b][mask].sum()))

    with (root.parent / 'lock/calibration.json').open() as stream:
        calibration = json.load(stream)['cells']
    for dataset, model in [('acs', 'mlp'), ('german', 'gb')]:
        p2 = pol.query('dataset==@dataset and model==@model and cap==2 and replicate>=4')
        p2 = p2.pivot(index=['case', 'replicate'], columns='policy', values=['accepted', 'wrong'])
        thresholds = calibration[f'{dataset}_{model}']['2']['scores']['contrast']
        assert all(thresholds[purpose]['threshold'] > 1 for purpose in ('matched', 'coverage65'))
        assert (p2.accepted.contrast_coverage65 <= p2.accepted.split).all()
        assert (p2.accepted.contrast_matched <= p2.accepted.split).all()
        print(dataset, model, 'P=2: matched disagreements, attempts:',
              int((p2.accepted.split != p2.accepted.contrast_matched).sum()), len(p2))
        seed4 = p2.query('replicate==4')
        for method in ('always', 'split', 'contrast_coverage65'):
            print('dedicated:', method, int(seed4.accepted[method].sum()), int(seed4.wrong[method].sum()))

def check_supplement(root):
    margins = pd.read_csv(root / 'exports/margin_requests.csv.gz')
    inside = margins.linf < margins.reference_margin
    assert np.array_equal(inside, margins.sufficient.astype(bool))
    assert (margins.loc[inside, 'signed_error'] == 0).all()
    focal = (margins.dataset == 'acs') & (margins.model == 'gb') & (margins.cap == 8)
    outside = margins.loc[focal & ~inside, 'signed_error']
    print('Focal sufficient count, errors outside, attempts outside:', int((focal & inside).sum()),
          int(outside.sum()), len(outside))

    cases = pd.read_csv(root / 'exports/comparator_c2_cases.csv.gz')
    counts = cases.groupby(['dataset', 'model', 'cap', 'estimator']).size()
    assert len(counts) == 45
    assert (cases.eval_emitted == 12).all() and (cases.proxy_emitted == 4).all()
    example = cases.query('dataset=="acs" and model=="mlp" and cap==2 and estimator=="kernel"')
    print('ACS MLP 38-mask KernelExplainer agreement, wrong among agreements, modal gap:',
          example.agreement.mean(), example.wrong_agree.sum() / example.agreement.sum(),
          (example.modal_error - example.exact_error).mean())

    expr = 'dataset=="acs" and model=="gb" and cap==8'
    pol = pd.read_csv(root / 'exports/policies.csv.gz')
    verified = pol.query(expr + ' and replicate>=4 and policy=="verifier"')
    den = {'conditional': verified.accepted.sum(), 'joint': len(verified)}
    results = pd.read_csv(root / 'summaries/verifier_unsigned.csv').query(expr)
    for row in results.itertuples():
        col = 'unsigned_wrong' if row.target == 'exact' else 'unsigned_modal_wrong'
        first = verified[verified.replicate == 4]
        count = verified[col].sum()
        assert np.isclose(count / den[row.measure], row.estimate)
        assert first[col].sum() == row.seed4_wrong
        assert (first.accepted.sum() if row.measure == 'conditional' else len(first)) == row.seed4_denominator
        print('focal verifier', row.target, row.measure, count, den[row.measure], row.estimate)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    parser.add_argument('--supplement', action='store_true')
    args = parser.parse_args()
    check(args.results)
    if args.supplement:
        check_supplement(args.results)
