#!/usr/bin/env python3
"""Select matched R-MAIN search and cached-audit methods, with parity checks."""

import argparse
import csv
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

import pyarrow.parquet as pq

from prepare_same_winner import ensure, close, load_json


SEARCH_FILE = 'r_search_reports.parquet'
AUDIT_FILE = 'r_audit_draws.parquet'
SEARCH_METHODS = {
    'B-REUSE': 'Search-score reuse', 'B-BBC': 'Out-of-bag selection replay',
    'B-MAX': 'Simultaneous projection', 'B-MAX-BOUNDED': 'Bounded projection',
}
WARM_METHODS = {
    'B-CACHE-RAW': 'Winner-only simple random sample', 'B-CACHE': 'Simple random sample difference',
    'B-PROP': 'Proportional stratification', 'B-PLAN': 'Search-planned stratification',
}
VALUE_COLS = ['winner', 'target_a', 'target_d', 'gain_count_F', 'N']
COL_UNITS = {'accuracy_rmse': 'pp', 'gain_rmse': 'pp', 'gain_coverage': '%', 'gain_width': 'pp'}


def file_sha(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def exact_stats(rows):
    def rmse(vals):
        return math.sqrt(math.fsum(error**2 for error in vals) / len(vals)) if vals else None
    errors = {}
    for x in 'ad':
        errors[x] = [100 * (r['est_' + x] - r['target_' + x]) for r in rows
                     if r['est_' + x] is not None and r['target_' + x] is not None]
    widths = []
    covers = []
    for r in rows:
        lo, hi = r['d_lo'], r['d_hi']
        if lo is not None and hi is not None:
            ensure(lo <= hi, f'reversed interval on draw {r["search_draw"]}')
            widths.append(100 * (hi - lo))
            if r['target_d'] is not None:
                covers.append(lo - 1e-13 <= r['target_d'] <= hi + 1e-13)
    return {
        'accuracy_rmse': (len(errors['a']), rmse(errors['a'])),
        'gain_rmse': (len(errors['d']), rmse(errors['d'])),
        'gain_coverage': (len(covers), 100 * (sum(covers) / len(covers)) if covers else None),
        'gain_width': (len(widths), math.fsum(widths) / len(widths) if widths else None),
    }


def metric_cells(cell, table_row, checked, source_key):
    summary = cell['D_F']
    cover = summary['coverage']
    width = summary['width_pp']
    summaries = {
        'accuracy_rmse': (cell['A_F']['paired_truth_and_point_n'], cell['A_F']['rmse_pp']),
        'gain_rmse': (summary['paired_truth_and_point_n'], summary['rmse_pp']),
        'gain_coverage': (cover['n'], 100 * cover['rate'] if cover['rate'] is not None else None),
        'gain_width': (width['n'], width['mean']),
    }
    if cover['n']:
        close(cover['rate'], cover['k'] / cover['n'], f'{table_row} coverage ratio')
    cells, expected = {}, []
    for col, (n, value) in summaries.items():
        independent_n, independent_value = checked[col]
        ensure(independent_n == n, f'{table_row}:{col}: support does not reproduce from draws')
        reason = ''
        if n:
            close(value, independent_value, f'{table_row}:{col}')
            status = 'observed'
        else:
            ensure(value is None and independent_value is None, f'{table_row}:{col}: value despite zero support')
            status = 'undefined'
            reason = 'No jointly defined truth and estimate/interval, or no defined interval for width'
        cells[col] = dict(unit=COL_UNITS[col], status=status, value=value, used=n, reason=reason,
                          source=f'{source_key}/{col}', planned=cell['draws'],
                          attempted=cell['draws'], eligible=cell['draws'])
        expected.append(dict(table='matched-audit', row=table_row, column=col, unit=COL_UNITS[col],
                             status=status, value=independent_value, used=independent_n, planned=cell['draws']))
    return cells, expected


def prepare(summary, raw_search, raw_warm, *, n, K, m, draws, revision):
    options = [
        ('search', SEARCH_METHODS, raw_search, 'none', 0, 0,
         'Search only; no fresh calls. Coverage on F is diagnostic.'),
        ('matched_m', WARM_METHODS, raw_warm, 'warm', m, m,
         f'Itemwise incumbent available; up to {m} fresh winner calls.'),
    ]
    sections, expected, records = [], [], []
    reference_roster = None
    for slice_key, labels, raw, cache, max_calls, winner_calls, section_title in options:
        out = []
        for key, row_label in labels.items():
            selector = dict(cell='R-MAIN', regime='real', n=n, K=K, slice=slice_key, cap_calls=max_calls,
                            cache=cache, method=key, m=winner_calls)
            items = [c for c in summary['cells'] if all(c.get(k) == v for k, v in selector.items())]
            ensure(len(items) == 1, f'missing or duplicate summary selector: {selector}')
            cell = items[0]
            rows = sorted((r for r in raw if r['method'] == key), key=lambda r: r['search_draw'])
            ensure([r['search_draw'] for r in rows] == list(range(draws)) and cell['draws'] == draws,
                   f'{key}: draw roster mismatch')
            if slice_key == 'matched_m':
                ensure(all((r['slice'], r['cache'], r['cap_calls'], r['m']) ==
                           (slice_key, cache, max_calls, winner_calls) and r['build_calls'] == 0 and
                           0 <= r['actual_calls'] == r['total_calls'] <= max_calls for r in rows),
                       f'{key}: wrong information or query-budget contract')
            else:
                ensure(all(r['actual_calls'] == 0 and r['m'] == 0 for r in rows), f'{key}: not search only')
            roster = [tuple(r[col] for col in VALUE_COLS) for r in rows]
            if reference_roster is None:
                reference_roster = roster
            ensure(roster == reference_roster, f'{key}: matched winner or truth drift')
            ensure(Counter(r['status'] for r in rows) == Counter(cell['status_counts']),
                   f'{key}: arm status counts not reproduced')
            close(math.fsum(r['actual_calls'] for r in rows) / draws, cell['actual_new_calls']['mean'],
                  f'{key}: mean new calls')
            source_key = 'artifacts/methods_real/summary.json:cells/' + '/'.join(map(str, selector.values()))
            cells, counts = metric_cells(cell, f'{slice_key}/{key}', exact_stats(rows), source_key)
            expected.extend(counts)
            records.append({'selector': selector, 'source_key': source_key, 'summary': cell})
            out.append(dict(id=key, title=row_label, cells=cells))
        sections.append(dict(id=slice_key, title=section_title, rows=out))
    return dict(schema='audit-table/v1', table='matched-audit', source_revision=revision,
                sections=sections), expected, records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifacts', type=Path, required=True)
    parser.add_argument('--analysis-revision', required=True)
    parser.add_argument('--out', type=Path, required=True)
    a = parser.parse_args()
    real = a.artifacts / 'real'
    method = a.artifacts / 'methods_real' / 'summary.json'
    summary = load_json(method)
    gap = load_json(real / 'r_gap_summary.json')
    audit = load_json(real / 'r_audit_manifest.json')
    search = load_json(real / 'r_search_reports_manifest.json')
    plan = gap['settings']
    n, K, draws = plan['main_n'], plan['main_K'], plan['audit_draws']
    ensure(gap['source'] == audit['source'] == search['source'], 'cross-result scoring fingerprint mismatch')
    ensure(audit['draws'] == search['def']['main_draws'] == draws, 'cross-result draw count mismatch')
    budget, = (v for k, v in audit['settings'] if k == 'R-MAIN')
    hashes = {name: file_sha(real / name) for name in (AUDIT_FILE, SEARCH_FILE)}
    for name, digest in hashes.items():
        ensure(summary['hashes'][name] == digest, f'method summary hash mismatch: {name}')
    common = [('cell', '=', 'R-MAIN'), ('n', '=', n), ('K', '=', K)]
    raw_search = pq.read_table(real / SEARCH_FILE, filters=common).to_pylist()
    raw_warm = pq.read_table(real / AUDIT_FILE, filters=common + [('slice', '=', 'matched_m'),
                             ('cache', '=', 'warm'), ('cap_calls', '=', budget), ('m', '=', budget)]).to_pylist()
    norm, expected, records = prepare(summary, raw_search, raw_warm, n=n, K=K, m=budget,
                                      draws=draws, revision=a.analysis_revision)
    a.out.mkdir(parents=True, exist_ok=True)
    provenance = dict(scoring_fingerprint=gap['source'], sha256=hashes | {str(method.name): file_sha(method)},
                      regime='real', n=n, K=K, draws=draws, fresh_query_cap=budget, cells=records,
                      result_revision=a.analysis_revision, producer='exp.reduce.group_summary/value_stats')
    for suffix, data in [('input', norm), ('source', provenance)]:
        (a.out / f'matched_audit.{suffix}.json').write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')
    with (a.out / 'matched_audit.expected.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(expected[0]))
        writer.writeheader()
        writer.writerows(expected)


if __name__ == '__main__':
    main()
