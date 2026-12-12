#!/usr/bin/env python3
"""Normalize archived receipts and a separately written manuscript ledger.

Run from the delivery root with LFS objects hydrated. This verifies the common
run contract across fold receipts, not numeric solver parity (see the study's
checks) or the correctness of the proofs.
"""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
base = Path('reproduce')
config = json.loads((base / 'design/confirmation.json').read_text())

# Human transcription of the manuscript, not generated from the receipts.
expected_sequence = ['outer_fit', 'focal_inner_fits_and_selection', 'irt_inner_fit_and_calibration',
                     'predictions_on_queried_bits_only', 'predictions_sealed', 'target_truth_counts']
expected_arms = ['srs', 'aipw_equation', 'aipw_upstream_code', 'strat_mean', 'fixed_mean_diff',
                 'strat_crossfit', 'uniform_crossfit', 'anchor_weighted', 'p_irt', 'gp_irt']
expected_matched = ['same_panel_reuse_half', 'same_panel_reuse_all', 'one_way_audit', 'reverse_audit',
                    'uniform_crossfit_matched', 'strat_crossfit_adaptive', 'same_panel_reuse_half_adaptive',
                    'same_panel_reuse_all_adaptive', 'one_way_audit_adaptive', 'reverse_audit_adaptive',
                    'strat_crossfit_four']
expected_candidates = [[1.0, 0.0]] + [[a, l] for l in (.5, 1.0) for a in (1.0, .1, .01)]
locations = dict(stage_order='Evaluation design / Models and item budgets',
                 split='Appendix / Partitioning and Tuning and item selection',
                 selection='Appendix / Tuning and item selection',
                 objective='Appendix / Representative panels (IRT update count and dimension)',
                 inference='Evaluation design / Comparators and Estimator / Comparisons that keep the panel fixed',
                 budget='Evaluation design / Models and item budgets',
                 evaluation='Evaluation design / Uncertainty and decision margins; Appendix / Sizing the replay experiment')

exec_rows, ledger = [], []
for panel, benchmarks in config['benchmarks'].items():
    with ZipFile(base / 'ledgers' / (panel + '.zip')) as z:
        for bench in benchmarks:
            for j in config['folds'][panel]:
                record = f'{panel}/{bench}/fold{j}/audit.json'
                a = json.loads(z.read(record))
                ks = [str(k) for k in a['budgets']]
                split = a['source_reads']
                actual_grid = {k: [x['candidates'] for x in a['selected']['focal'][k]] for k in ks}
                actual_draws = {k: [x['source_validation_predictions'] // len(split['outer_fit'])
                                    for x in a['selected']['focal'][k]] for k in ks}
                for k in ks:
                    assert all(x['source_validation_predictions'] % len(split['outer_fit']) == 0
                               for x in a['selected']['focal'][k]), record
                for site in split['inner_focal']:
                    assert set(site['fit']).isdisjoint(site['select']), record
                    assert set(site['fit']) | set(site['select']) == set(split['outer_fit']), record
                assert set(split['outer_fit']).isdisjoint(a['target_reads']), record
                assert a['panel'] == panel and a['bench'] == bench and a['fold'] == j, record
                actual = dict(stage_order=a['read_sequence'],
                              split={'focal_inner_folds': len(split['inner_focal'])},
                              selection={'grids': actual_grid, 'draws': actual_draws},
                              objective={'irt_updates': [a['irt_full']['epochs'], a['irt_cal_fit']['epochs']],
                                         'irt_dims': [a['irt_full']['dims'], a['irt_cal_fit']['dims']]},
                              inference={k: sorted(a['arms'][k]) for k in ks},
                              budget=a['budgets'], evaluation=a['n_replays'])
                kspec = ('20', '50', '100')
                is_publisher = panel == 'publisher_openllm'
                manuscript = dict(stage_order=expected_sequence, split={'focal_inner_folds': 3},
                                  selection={'grids': {k: [expected_candidates] * 2 for k in kspec},
                                             'draws': {k: [8, 8] for k in kspec}},
                                  objective={'irt_updates': [2000, 2000], 'irt_dims': [10, 10]},
                                  inference={k: sorted(expected_arms + (expected_matched if is_publisher and k == '50' else []))
                                             for k in kspec},
                                  budget=[20, 50, 100],
                                  evaluation={k: 1439 if is_publisher and k == '50' else 128 for k in kspec})
                rid = f'{panel}/{bench}/fold{j}'
                exec_rows.append(dict(run_id=rid, variant=panel, settings=actual))
                for fld, val in manuscript.items():
                    ledger.append(dict(run_id=rid, variant=panel, field=fld, status='executed', value=val,
                                       source=f'ledgers/{panel}.zip!{record}', location=locations[fld]))

for name, obj in [('executed_methods', exec_rows), ('documented_methods', ledger)]:
    (out / (name + '.json')).write_text(json.dumps(obj, indent=2) + '\n')
