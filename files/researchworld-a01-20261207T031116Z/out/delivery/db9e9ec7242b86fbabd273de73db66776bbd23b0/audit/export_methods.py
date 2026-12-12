"""Normalize resolved panel and control settings for the manuscript parity check.

Run from the paper root. Numeric settings come from verified results. Operator
names summarize the fixed functions cited in documented_methods.json; the
independent text-to-code check remains necessary for those operators.
"""
import argparse
import json
from pathlib import Path

from export_claims import checked_json, one


def export(root):
    scenarios = checked_json(root / 'scenario_audit', 'scenario_summary.json')
    output = []
    for board in ('helm113', 'ollv2'):
        p = checked_json(root / 'primary' / board)
        c = checked_json(root / 'control' / board)
        paired = p['paired']['median_mean']['pair']
        s = scenarios[board]
        cl = [x for x in c['rows'] if x['scope'] == 'joint_three_rule']
        assert len(p['source']['source_eligibility_exclusions']) == 0
        assert p['source']['source_rows'] - len(p['roster_exclusions']) == p['n']
        assert p['crossed_gap']['diagonal_disagreements'] == 0
        assert not any(r['unresolved'] for r in p['full_grid'])
        observed_depth = max(row['draws'] for row in cl if row['mode'] != 'exhaustive') if board == 'helm113' else 0
        output.append(dict(run_id=board, variant='signed score-space audit', settings=dict(
            stage_order=['authenticate sources', 'filter source scores', 'set scoring roster',
                         'convert to integer lattice', 'solve on scoring roster',
                         'summarize by reporting cohort', 'independently replay'],
            split=dict(scoring_roster=p['n'], tasks=p['d'], mean_median_challengers=paired['n'],
                       common_three_challengers=one(p['full_grid'], scope='joint_three_rule', rule='mean', dose=0)['n'],
                       snapshot=p['source']['release'], rows_flagged_and_excluded=len(p['roster_exclusions'])),
            selection=dict(method_fitting=False, full_information=True,
                           secondary='initial native mean top decile including cutoff ties'),
            objective=dict(endpoint=p['endpoint'], lattice_denominator=p['score_denominator'],
                           rounding='half-even once', score_changes='one row; selected coordinates saturated',
                           rules=list(p['baseline_winners'])),
            inference=dict(frontier='exact fixed-snapshot decisions', unique_first_initial_exclusions='reporting only',
                           uniform='all subsets' if observed_depth == 0 else 'all subsets at breadth one; shared subset draws at quarter breadth',
                           quarter_breadth_median='hypergeometric' if observed_depth else 'all subsets',
                           quarter_breadth_mean='certified draw-invariant' if observed_depth else 'all subsets'),
            budget=dict(primary_dose_pp=p['dose_values'], max_breadth=p['d'],
                        limited_dose_pp=sorted({z['dose'] for z in paired['cells']}), limited_breadths=paired['breadths'],
                        uniform_dose_pp=sorted({z['dose'] for z in cl}), uniform_breadths=sorted({z['breadth'] for z in cl}),
                        monte_carlo_draws=observed_depth, **({'seed': c['seed'], 'generator': c['rng']} if observed_depth else {})),
            evaluation=dict(primary='paired median vs mean; both directions required in each snapshot',
                            minimum_each_direction=paired['target_union']['at_least_five_percent'],
                            paired_magnitude='finite certified minima only; median minus mean',
                            control_uncertainty='pointwise conditional Monte Carlo error only' if observed_depth else 'no sampling error under enumeration',
                            scenarios=sorted(set(s) - {'primary'})),
        )))
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results', type=Path, default=Path('analysis/results'))
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    args.out.write_text(json.dumps(export(args.results), indent=2) + '\n')


if __name__ == '__main__':
    main()
