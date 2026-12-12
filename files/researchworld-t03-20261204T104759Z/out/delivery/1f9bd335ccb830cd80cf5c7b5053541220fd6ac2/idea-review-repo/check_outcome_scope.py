"""Check membership and coverage interpretations with the delivered per-request records.

Run: python check_outcome_scope.py /path/to/paper-repo/analysis/raw
"""
from pathlib import Path
import sys

import pandas as pd


def main(raw):
    cells = ('acs_rf', 'acs_boost', 'acs_mlp', 'german_rf', 'german_boost')
    cols = ['case', 'repeat', 'method', 'p', 'wrong_signed', 'wrong_unsigned', 'emittable']
    req, signed_only, both_wrong, non_emissions = 0, 0, 0, 0
    verifier_diff = 0
    for cell in cells:
        run = pd.read_parquet(raw / 'test' / f'{cell}_runs.parquet', columns=cols)
        ev = run.loc[run.repeat.between(8, 15)]
        wrong_s, wrong_u = ev.wrong_signed, ev.wrong_unsigned
        assert (wrong_u <= wrong_s).all()
        req += len(ev)
        signed_only += (wrong_s & ~wrong_u).sum()
        both_wrong += (wrong_s & wrong_u).sum()
        non_emissions += (~ev.emittable).sum()
        policy = pd.read_parquet(raw / 'per_case' / f'{cell}_policy_decisions.parquet')
        assert policy.repeat.between(8, 15).all()
        verifier_diff += (policy.gh_membership != policy.gh_signed).sum()
        if cell == 'acs_boost':
            focal = ev[(ev.method == 'antithetic') & (ev.p == 8)]
            focal_pol = policy[(policy.method == 'antithetic') & (policy.p == 8)]
            tagged = focal.merge(focal_pol, on=['case', 'repeat', 'method', 'p'], validate='one_to_one')
            assert len(tagged) == len(focal) == len(focal_pol)
            for pol in ('split_half', 'contrast'):
                wrong = (tagged[pol] & tagged.wrong_signed).sum()
                displayed = tagged[pol].sum()
                print(f'{pol}: {wrong} wrong and {displayed-wrong} correct displays of {len(tagged)} attempts')
            pivot = pd.crosstab([tagged.split_half, tagged.contrast], tagged.wrong_signed)
            print('Focal paired acceptance vs wrong proposal, same draw and candidate:')
            print(pivot.to_string())
    print(f'Across {req} primary evaluation attempts: {both_wrong} wrong membership and signed, '
          f'{signed_only} sign-only failures, {non_emissions} non-emissions.')
    print(f'Verifier policies differed on {verifier_diff} primary evaluation attempts.')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
