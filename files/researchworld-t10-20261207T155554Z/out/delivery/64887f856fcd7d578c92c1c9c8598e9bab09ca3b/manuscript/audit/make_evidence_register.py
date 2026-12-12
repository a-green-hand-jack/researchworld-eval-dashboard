#!/usr/bin/env python3
"""Join manuscript claims to the released analysis rows and producing code.

Run from the repository root with Git LFS results materialized. This writes
literal anchors for the manuscript skill checkers, not paper results.
"""

import argparse
import csv
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path

ROOT = Path('experiment/results')
OUT = Path('manuscript/audit')
PRIMARY, LOCAL = 'S-CANCEL-500', 'LOCAL-HG'
PEERS = ('SRS-HG', 'SRS-HYPERMCI', 'PPI-BET', 'PPI-BET-BIN')

# Rows used directly in prose, separate from the full exhibit exports.
PUBLISHED = {
    'primary': {
        'primary_srs': ('contrasts', PRIMARY, 'SRS-HG', LOCAL),
        'primary_mci': ('contrasts', PRIMARY, 'SRS-HYPERMCI', LOCAL),
        'primary_raw': ('contrasts', PRIMARY, 'PPI-BET', LOCAL),
        'primary_bin': ('contrasts', PRIMARY, 'PPI-BET-BIN', LOCAL),
        'primary_local_coverage': ('methods', PRIMARY, LOCAL),
        'primary_bin_coverage': ('methods', PRIMARY, 'PPI-BET-BIN'),
        'null_local_coverage': ('methods', 'S-NULL-500', LOCAL),
    },
    'encoding': {
        'encoding_cancel_wald': ('contrasts', PRIMARY, 'PPI-PP-FPC', 'PPI-BIN-WALD'),
        'encoding_linear_wald': ('contrasts', 'S-LINEAR-500', 'PPI-PP-FPC', 'PPI-BIN-WALD'),
        'encoding_cancel_signal': ('cells', PRIMARY),
        'encoding_linear_signal': ('cells', 'S-LINEAR-500'),
        'encoding_exact_bet': ('contrasts', PRIMARY, 'PPI-BET', 'PPI-BET-BIN'),
    },
    'nuisance': {
        'full_on_cancel': ('contrasts', PRIMARY, 'FULL-HG', LOCAL),
        'rectangle_on_cancel': ('contrasts', PRIMARY, 'RECT-HG', LOCAL),
        'rectangle_coverage': ('methods', PRIMARY, 'RECT-HG'),
        'full_on_null': ('contrasts', 'S-NULL-500', 'FULL-HG', LOCAL),
    },
    'boundary': {
        'price_tuned_wald': ('contrasts', PRIMARY, 'STRATPPI-TUNED-WALD', LOCAL),
        'price_tuned_coverage': ('methods', PRIMARY, 'STRATPPI-TUNED-WALD'),
        'transition_mci': ('contrasts', 'S-TRANS-500', 'SRS-HYPERMCI', LOCAL),
        'rare_wald': ('methods', 'S-RARE-100', 'PPI-BIN-WALD'),
        'rare_local': ('methods', 'S-RARE-100', LOCAL),
        'rare_mci': ('contrasts', 'S-RARE-100', 'SRS-HYPERMCI', LOCAL),
        'thin_counts': ('cells', 'S-THIN-50'),
        'thin_strat_wald': ('methods', 'S-THIN-50', 'STRAT-WALD'),
        'thin_tuned_wald': ('methods', 'S-THIN-50', 'STRATPPI-TUNED-WALD'),
        'thin_mci': ('contrasts', 'S-THIN-50', 'SRS-HYPERMCI', LOCAL),
        'forest_reversal': ('contrasts', 'R-FOREST-100', 'SRS-HYPERMCI', LOCAL),
        'galaxy_reversal': ('contrasts', 'R-GALAXIES-300', 'PPI-BET', LOCAL),
        'galaxy_mci': ('contrasts', 'R-GALAXIES-300', 'SRS-HYPERMCI', LOCAL),
        'galaxy_encoding': ('contrasts', 'R-GALAXIES-300', 'PPI-BET', 'PPI-BET-BIN'),
        'galaxy_raw_coverage': ('methods', 'R-GALAXIES-300', 'PPI-BET'),
        'galaxy_bin_coverage': ('methods', 'R-GALAXIES-300', 'PPI-BET-BIN'),
    },
}
SELECTORS = {
    'contrasts': ('cell', 'method_a', 'method_b'),
    'methods': ('cell', 'method'),
    'cells': ('cell',),
}


def write_json(file, data):
    (OUT / file).write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def pp(value):
    return str((100 * Decimal(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def add_path(fn):
    return f'experiment/auditstudy/{fn}.py'


def confirmed(statement, *sources):
    return {'status': 'confirmed', 'statement': statement,
            'evidence': [{'path': p, 'contains': s} for p, s in sources]}


def verify_primary_draws():
    """Independently reduce the four headline differences from all ordered audit records."""
    import numpy as np
    from scipy.stats import t

    config = json.loads(Path('experiment/config/final.json').read_text())
    paths = sorted((ROOT / 'draws' / PRIMARY).glob('*.npz'))
    widths, rep, hits = [], [], []
    for file in paths:
        with np.load(file, allow_pickle=False) as shard:
            assert shard['fingerprint'].item() == config['fingerprint'] and int(shard['truth']) == 2500
            lo, hi = shard['fit'][:, :, 0], shard['fit'][:, :, 1]
            widths.append((hi - lo) / 5000)
            rep.append(shard['rep'])
            hits.append((lo[:, 0] <= 2500) & (hi[:, 0] >= 2500))
    assert np.array_equal(np.concatenate(rep), np.arange(config['counts'][PRIMARY]))
    assert np.concatenate(hits).sum() == 3884
    widths = np.vstack(widths)
    for peer in json.loads((ROOT / 'decision.json').read_text())['contrasts']:
        d = widths[:, config['methods'].index(peer['method_a'])] - widths[:, 0]
        center = float(d.mean())
        half = t.ppf(.975, len(d) - 1) * d.std(ddof=1) / np.sqrt(len(d))
        upper = t.ppf(.9875, len(d) - 1) * d.std(ddof=1) / np.sqrt(len(d))
        assert np.allclose([center, center - half, center + half, center + upper],
                           [peer[k] for k in ('mean_diff', 'lo95', 'hi95', 'upper98p75')],
                           atol=1e-14, rtol=0), peer['method_a']
    print('Verified every primary replicate ID, coverage count, paired mean and both MC limit types.')


def evidence_register():
    data = {}
    for tab, cols in SELECTORS.items():
        with (ROOT / f'{tab}.csv').open() as f:
            rows = list(csv.DictReader(f))
        data[tab] = {tuple(row[c] for c in cols): row for row in rows}
        assert len(data[tab]) == len(rows), f'duplicate keys in {tab}'
    assert {t: len(rows) for t, rows in data.items()} == {'cells': 16, 'methods': 192, 'contrasts': 208}
    assert all(r['actual_draws'] == '4000' for r in data['cells'].values())
    assert all(r['n_pairs'] == '4000' for r in data['contrasts'].values())
    p = [data['contrasts'][(PRIMARY, peer, LOCAL)] for peer in PEERS]
    assert all(float(r['lo95']) > .005 for r in p)
    assert len([r for r in data['methods'].values() if r['formula_class'] == 'exact']) == 112
    assert all(r['numerical_widening_possible_count'] == r['full_fallback_count'] == '0'
               for r in data['methods'].values() if r['formula_class'] == 'exact')
    decision = json.loads((ROOT / 'decision.json').read_text())
    assert decision['all_four_material_gain'] and decision['robust_to_possible_ideal_width_changes']
    gal = data['contrasts'][('R-GALAXIES-300', 'PPI-BET', LOCAL)]
    site_groups = (
        ('primary_range', f'{pp(min(Decimal(r["mean_diff"]) for r in p))}--{pp(max(Decimal(r["mean_diff"]) for r in p))}',
         'cancellation with 500 labels', 'contrasts.csv: range of mean_diff for the four primary exact peers',
         {'abstract_range': 'paper', 'results_range': 'results'}),
        ('same_bin', pp(p[3]['mean_diff']), 'cancellation with 500 labels',
         'contrasts.csv: S-CANCEL-500,PPI-BET-BIN,LOCAL-HG mean_diff', {'intro_bin': 'introduction', 'results_bin': 'results'}),
        ('galaxy_raw', pp(-Decimal(gal['mean_diff'])), 'galaxies with 300 labels',
         'contrasts.csv: R-GALAXIES-300,PPI-BET,LOCAL-HG, negative of mean_diff', {'abstract_galaxy': 'paper', 'results_galaxy': 'results'}),
    )
    export, sites = [], []
    for claim, shown, scope, locator, uses in site_groups:
        export.append(dict(claim_id=claim, display=shown, unit='pp', scope=scope, source_ref=f'{ROOT}/{locator}'))
        sites.extend(dict(claim_id=claim, site=site, path=f'manuscript/{name}.tex') for site, name in uses.items())
    write_json('headline-values.json', export)
    write_json('claim-sites.json', {'exports': [str(OUT / 'headline-values.json')], 'sites': sites})

    comparisons = {
        'primary': ('Certified exact peer branches at fixed audit and nominal level.',
                    (add_path('run'), 'l,u,f = bet.bet_fit(M,ft,y,self.bininfo)'),
                    (add_path('hypermci'), 'for K in range(M+1)'), (f'{ROOT}/decision.json', '"all_four_material_gain": true')),
        'encoding': ('Raw and binned Wald alter only the auxiliary input; the betting pair uses the same betting rule.',
                     (add_path('run'), 'l,u,theta,f = wald.wald(M,bf,y,*self.statsb,2)'),
                     (add_path('analyze'), 'assert np.isfinite(pt).all()')),
        'nuisance': ('Full and localized HG have the same statistic; box and threshold differ; rectangle projects marginal intervals.',
                     (add_path('hg'), 'box = (0,M0,0,M1)'), (add_path('hg'), 'cutoff = .0225'),
                     (add_path('hg'), 'marginal_interval(M1,m1,x1,.0125)')),
        'boundary': ('All approximate failures and exact comparisons use shared audit keys and common feasibility.',
                     (add_path('run'), 'wald.strat(M0,M1,s,y,b,*self.stats2'),
                     (add_path('wald'), 'theta,f|WALD_FALLBACK')),
    }
    shared = {
        'inputs': confirmed('Pinned frames and binary gold schema.', (add_path('data'), 'if y.shape != (M,) or s.shape != (M,)'),
                            (add_path('data'), 'frame_sha256')),
        'split': confirmed('One ordered SRS audit per replicate in each frame; all arms share the same masked labels.',
                           (add_path('data'), 'choice(M,n,replace=False,shuffle=True)'),
                           (add_path('run'), 'panel.work(idx,y[idx],i)')),
        'transform': confirmed('Fixed score-only cut; no outcome enters bin assignment.', (add_path('data'), 'np.argmin(abs(2*n.cumsum()[:-1]-len(s)))')),
        'objective': confirmed('Score finite-frame prevalence; width is endpoint difference divided by frame size.',
                               (add_path('run'), 'truth = int(y.sum())'), (add_path('analyze'), 'w=(d[\'fit\'][:,:,1]-d[\'fit\'][:,:,0])/M')),
        'execution': confirmed('Sealed confirmatory code, seed namespace, inputs, table hashes and caps.',
                               ('experiment/config/final.json', 'confirm-ordered-srs-v2'),
                               (add_path('run'), 'runtime or code does not match frozen producer')),
        'evaluation': confirmed('Paired differences, all-draw coverage and both tails, and MC intervals from verified keys.',
                                (add_path('analyze'), 'D=w[:,a]-w[:,b]'), (add_path('analyze'), 'lo,hi=wilson(count,N)'),
                                (add_path('analyze'), 'np.testing.assert_array_equal(d[\'idx\'],expected_ids)')),
        'resources': confirmed('Measured four-CPU confirmation and separate three-CPU replay; not a speed comparison.',
                               (f'{ROOT}/validation/EXECUTION.md', 'resource elapsed 239.505 s on 4 CPUs')),
    }
    families = []
    for key, group in PUBLISHED.items():
        result = []
        for rid, (table, *selector) in group.items():
            row = data[table][tuple(selector)]
            if table == 'contrasts':
                prefix = ','.join([*selector, row['positive_means'], row['n_pairs'], row['paired_draw_id']]) + ','
            elif table == 'methods':
                prefix = ','.join([*selector, row['formula_class'], row['draws'], row['mean_width']]) + ','
            else:
                prefix = ','.join([*selector, row['M'], row['n'], row['K'], row['prevalence'], row['planned_draws'], row['actual_draws']]) + ','
            result.append(dict(id=rid, path=f'{ROOT}/{table}.csv', contains=prefix))
        families.append(dict(id=key, results=result, stages={**shared, 'comparator': confirmed(*comparisons[key])}))
    write_json('published-rows.json', [rid for group in PUBLISHED.values() for rid in group])
    write_json('method-trace.json', dict(mode='executed', families=families))
    print('Verified protected decision, numerical flags and denominators; wrote numeric and method anchors.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-draws', action='store_true', help='independently reduce the primary LFS shards')
    args = parser.parse_args()
    evidence_register()
    if args.verify_draws:
        verify_primary_draws()
