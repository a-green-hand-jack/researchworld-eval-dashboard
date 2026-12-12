#!/usr/bin/env python3
"""Price the cache in the informative/stable positive control at fixed total caps."""

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.stats import beta, t

from prepare_audit_table import exact_stats, file_sha, VALUE_COLS
from prepare_same_winner import ensure, close, load_json
from render_audit_table import tex
from render_proxy import choose, check_delta


ARMS = {
    ('warm', 'B-PLAN'): ('Planned, cache on hand', 'joint'),
    ('cold', 'B-PLAN'): ('Planned, build cache', 'joint'),
    ('none', 'B-FRESH'): ('Paired SRS', ('signed', 'split')),
    ('warm_scalar', 'B-SCALAR'): ('SRS, scalar on hand', 'single'),
    ('cold_scalar', 'B-SCALAR'): ('SRS, build scalar', 'single'),
    ('none', 'B-ABS'): ('Winner-only SRS', None),
}
COLUMNS = [('m', 'questions'), ('calls', 'calls'), ('accuracy_rmse', 'pp'), ('gain_rmse', 'pp'),
           ('gain_coverage', '%'), ('gain_width', 'pp')]
ACTIONS = [('correct_promote_given_actionable', 'promote', True),
           ('false_decline_given_actionable', 'decline', True),
           ('unresolved_given_actionable', 'unresolved', True),
           ('false_promote_given_null', 'promote', False),
           ('correct_decline_given_null', 'decline', False),
           ('unresolved_given_null', 'unresolved', False)]


def fragment(table, headline, rows, *, show_cap=True):
    lines = [r'\begingroup', r'\setlength{\tabcolsep}{4pt}', r'\renewcommand{\arraystretch}{1.11}',
             rf'\begin{{tabular*}}{{\linewidth}}{{@{{}}l@{{\extracolsep{{\fill}}}}{"r" * 6}@{{}}}}',
             r'\toprule', *headline]
    expected, visible = [], []
    for cap, methods in rows.items():
        lines.append(r'\midrule')
        if show_cap:
            lines.append(rf'\multicolumn{{7}}{{@{{}}l}}{{\textit{{Total cap: {cap:,} queries}}}} \\')
        for key, name, cells in methods:
            where = f'{cap}/{key}'
            bits = []
            for col, unit, value, used, status, check, N in cells:
                digits = 0 if unit in ('questions', 'trials') else 2
                token = '' if value is None else f'{value:.{digits}f}'
                printed = (r'$<0.01$' if digits and value and float(token) == 0 else token) if token else (
                    'no budget' if status == 'not_attempted' else 'N/A')
                bits.append(printed)
                common = dict(table=table, row=where, column=col, unit=unit, status=status,
                              planned=N, used=used, digits=digits)
                expected.append(common | {'value': check})
                visible.append(common | {'value': token, 'printed': printed})
            if all(x == 'no budget' for x in bits) or all(x == 'N/A' for x in bits):
                reason = 'Unavailable: build exceeds cap' if bits[0] == 'no budget' else 'Not applicable: accuracy only'
                for j, c in enumerate(visible[-len(cells):]):
                    c['printed'] = reason if j == 0 else ''
                lines += [tex(name) + r' & \multicolumn{6}{l}{' + reason + r'} \\']
            else:
                lines += [' & '.join([tex(name), *bits]) + r' \\']
    lines += [r'\bottomrule', r'\end{tabular*}', r'\endgroup']
    return '\n'.join(lines) + '\n', expected, visible


def metric_cells(summary, rows, insufficient):
    N = len(rows)
    if insufficient:
        return [(key, u, None, 0, 'not_attempted', None, N) for key, u in COLUMNS]
    d, a = summary['D_F'], summary['A_F']
    stats = exact_stats(rows)
    total = math.fsum(x['total_calls'] for x in rows) / N
    checked = {'m': (N, summary['m']), 'calls': (N, total)} | stats
    source = dict(m=(N, summary['m']), calls=(N, summary['total_calls']['mean']),
                  accuracy_rmse=(a['paired_truth_and_point_n'], a['rmse_pp']),
                  gain_rmse=(d['paired_truth_and_point_n'], d['rmse_pp']),
                  gain_width=(d['width_pp']['n'], d['width_pp']['mean']),
                  gain_coverage=(d['coverage']['n'], (100*d['coverage']['rate']) if d['coverage']['n'] else None))
    cells = []
    for key, unit in COLUMNS:
        n, v = source[key]
        n_ref, v_ref = checked[key]
        ensure(n == n_ref, f'{key}: scope differs in total-call cell')
        if n:
            close(v, v_ref, key)
        else:
            ensure(v is None and v_ref is None and summary['method'] == 'B-ABS', f'{key}: unexpected empty result')
        cells.append((key, unit, v, n, 'observed' if n else 'ineligible', v_ref, N))
    return cells


def actions(summary, rows, rule, insufficient, Ns):
    act = choose(summary['actions'], rule=rule) if rule else None
    cells = []
    for metric, name, truth in ACTIONS:
        N = Ns[truth]
        if not rule or insufficient:
            cells.append((metric, 'trials', None, 0, 'not_attempted' if insufficient else 'ineligible', None, N))
            continue
        observed = [r[rule] for r in rows if r['actionable'] is truth]
        ref = observed.count(name)
        n = len(observed)
        ensure(all(a in ('promote', 'decline', 'unresolved') for a in observed) and n == N,
               'incomplete action support on expected complete workflow')
        ensure(act[metric]['k'] == ref and act[metric]['n'] == n, f'{metric}: action count mismatch')
        cells.append((metric, 'trials', act[metric]['k'], n, 'observed', ref, N))
    return cells


def action_differences(matched, left, right):
    rule = matched['baseline_rule']
    paired = sorted(zip(left, right, strict=True), key=lambda p:p[0]['search_draw'])
    expected_metrics = matched['conditional_action_differences_pp']
    verified = {}
    for metric, action, truth in ACTIONS:
        mask = [(a, b) for a, b in paired if a['actionable'] is truth]
        a = np.array([l['joint'] == action for l, _ in mask], dtype=int)
        b = np.array([r[rule] == action for _, r in mask], dtype=int)
        d = a-b
        n = len(d)
        n1, n2 = int(np.count_nonzero(d == 1)), int(np.count_nonzero(d == -1))
        mean, mcse = 100*float(d.mean()), 100*float(d.std(ddof=1)/np.sqrt(n))
        if n1 + n2 < 20 or n < 100:
            def cp(k):
                return (0 if k == 0 else beta.ppf(.0125, k, n-k+1),
                        1 if k == n else beta.ppf(.9875, k+1, n-k))
            lo1, hi1 = cp(n1)
            lo2, hi2 = cp(n2)
            lo, hi = 100*(lo1-hi2), 100*(hi1-lo2)
            interval = 'paired_CP_Bonferroni_sparse'
        else:
            half = float(t.ppf(.975, n-1))*mcse
            lo, hi = mean-half, mean+half
            interval = 'paired_t_MC'
        source = expected_metrics[metric]
        expected = dict(n=n, first_only=n1, second_only=n2, interval=interval)
        ensure(all(source[k] == v for k, v in expected.items()), f'{metric}: {rule} interval support')
        for k, v in dict(mean=mean, mcse=mcse, lo95=lo, hi95=hi).items():
            close(v, source[k], f'{metric}: {rule} paired {k}')
        verified[metric] = dict(expected, mean=mean, mcse=mcse, lo95=lo, hi95=hi,
                                planned_promote=int(a.sum()), paired_promote=int(b.sum()))
    return verified


def contrast_fragment(rows, Ns):
    stem = 'proxy_cost_promotion'
    lines = [r'\begingroup', r'\setlength{\tabcolsep}{4pt}', r'\renewcommand{\arraystretch}{1.11}',
             r'\begin{tabular*}{\linewidth}{@{}l@{\extracolsep{\fill}}lrrr@{}}', r'\toprule',
             rf'& & \multicolumn{{3}}{{c}}{{Correct promotions: gain $>2$ pp ($n={Ns[True]:,}$)}} \\',
             r'\cmidrule(l){3-5}',
             r'Cache (call cap) & Paired SRS rule & Joint & Paired & $\Delta$ (pp) [95\% CI] \\', r'\midrule']
    expected, observed = [], []
    previous = None
    for match, source, checked in rows:
        cap, cache, rule = match['focal_cap_calls'], match['focal_cache'], match['baseline_rule']
        label = ('On hand' if cache == 'warm' else 'Build charged') + f' ({cap:,})'
        rule_label = {'signed': 'Signed-count', 'split': 'Component-wise'}[rule]
        if previous is not None and previous != (cap,cache):
            lines.append(r'\addlinespace')
        if previous == (cap,cache):
            label = ''
        previous = cap,cache
        bits = []
        for key in ('planned_promote', 'paired_promote', 'mean', 'lo95', 'hi95'):
            n = Ns[True]
            digits = 0 if key.endswith('_promote') else 2
            token = f'{source[key]:.{digits}f}'
            printed = (f'${source[key]:+.2f}$' if digits else token)
            common = dict(table=stem, row=f'{cap}/{cache}/{rule}', column=key, planned=n, used=n,
                          unit='pp' if digits else 'trials', status='observed', digits=digits)
            expected.append(common | dict(value=checked[key]))
            observed.append(common | dict(value=token, printed=printed))
            bits.append(printed)
        lines.append(f'{label} & {rule_label} & {bits[0]} & {bits[1]} & '
                     f'{bits[2]} [{bits[3]}, {bits[4]}]' + r' \\')
    lines.extend([r'\bottomrule', r'\end{tabular*}', r'\endgroup'])
    return '\n'.join(lines) + '\n', expected, observed


def write_fragment(out, stem, fragment_tex, expected, observed):
    (out / f'{stem}.tex').write_text(fragment_tex)
    for stage, ledger in [('expected', expected), ('observed', observed)]:
        for d in sorted({r['digits'] for r in ledger}):
            block = [r for r in ledger if r['digits'] == d]
            with (out / f'{stem}.{stage}.{d}.csv').open('w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=list(block[0]))
                writer.writeheader()
                writer.writerows(block)


def build(artifacts, revision, out):
    summary_path = artifacts / 'methods_synthetic/summary.json'
    raw_path = artifacts / 'synthetic/s_proxy_helpful_stable.parquet'
    meta = load_json(artifacts / 'synthetic/s_proxy_helpful_stable.json')
    summary = load_json(summary_path)
    digest = file_sha(raw_path)
    ensure(digest == summary['hashes'][raw_path.name] == meta['hashes'][raw_path.name], 'proxy cost provenance mismatch')
    m, draws = meta['main_audit_m'], meta['draws']
    Nset = pq.read_table(raw_path, columns=['N']).column('N').unique().to_pylist()
    N, = Nset
    metrics, decisions, provenance, contrasts, promotion_rows = {}, {}, [], [], []
    first_truth = None
    Ns = None
    for cap in (m, N+m):
        metrics[cap], decisions[cap] = [], []
        parquet = pq.read_table(raw_path, filters=[('slice', '=', 'frontier'), ('cap_calls', '=', cap)]).to_pylist()
        for (cache, method), (label, decision_rule) in ARMS.items():
            arm = sorted((r for r in parquet if (r['cache'], r['method']) == (cache, method)), key=lambda r:r['search_draw'])
            ensure([r['search_draw'] for r in arm] == list(range(draws)), 'budget missing supported roster')
            truth = [tuple(r[col] for col in VALUE_COLS + ['actionable']) for r in arm]
            if first_truth is None:
                first_truth = truth
                Ns = {v: sum(r['actionable'] is v for r in arm) for v in (True, False)}
                ensure(sum(Ns.values()) == draws, 'unknown selected-winner truth in complete generator')
            ensure(first_truth == truth, 'winner or truth drift across budget/method')
            cell = choose(summary['cells'], cell=meta['cell'], regime='helpful_stable', slice='frontier', cap_calls=cap,
                          cache=cache, method=method, m=arm[0]['m'])
            insufficient = arm[0]['m'] is None
            for r in arm:
                ensure(r['m'] == cell['m'] and r['total_calls'] == r['build_calls']+r['actual_calls'] <= cap,
                       'charge/cap mismatch')
                ensure(r['status'] == ('unavailable' if insufficient else 'ok'), 'unsupported partial frontier cell')
                ensure(r['build_calls'] == (N if cache.startswith('cold') and not insufficient else 0), 'build price mismatch')
            tag = f'{cache}/{method}'
            metrics[cap].append((tag, label, metric_cells(cell, arm, insufficient)))
            if method == 'B-FRESH':
                for rule, rule_label in zip(decision_rule, ('signed', 'component'), strict=True):
                    decisions[cap].append((f'{tag}/{rule}', f'{label}, {rule_label}',
                                           actions(cell, arm, rule, insufficient, Ns)))
            else:
                decisions[cap].append((tag, label, actions(cell, arm, decision_rule, insufficient, Ns)))
            provenance.append(cell)
        # Compare warm and cold with the same uncached samples at the high cap;
        # the low cap supplies a separate, noncensus warm slice only.
        for focal_cache in (('warm',) if cap == m else ('warm','cold')):
            left = sorted((r for r in parquet if r['cache'] == focal_cache and r['method'] == 'B-PLAN'),
                          key=lambda r:r['search_draw'])
            right = sorted((r for r in parquet if r['method'] == 'B-FRESH' and r['cache'] == 'none'),
                           key=lambda r:r['search_draw'])
            def squared_error(records):
                return np.array([(100*(r['est_d']-r['target_d']))**2 for r in records])
            def promote_count(method, cache, rule, metric):
                src = choose(provenance, method=method, cache=cache, cap_calls=cap)
                return choose(src['actions'], rule=rule)[metric]['k']
            for rule in ('signed', 'split'):
                matched = choose(summary['paired'], regime='helpful_stable', cell=meta['cell'], slice='frontier',
                                 focal='B-PLAN', baseline='B-FRESH', focal_cache=focal_cache,
                                 baseline_cache='none', focal_cap_calls=cap, baseline_cap_calls=cap,
                                 focal_m=left[0]['m'], baseline_m=right[0]['m'], n=left[0]['n'], K=left[0]['K'],
                                 focal_rule='joint', baseline_rule=rule)
                ensure(matched['draws'] == len(left) == len(right) == draws, f'cap {cap}: unmatched draw support')
                verified = action_differences(matched, left, right)
                metric = 'correct_promote_given_actionable'
                count_keys = ('planned_promote','paired_promote')
                counts = dict(zip(count_keys, (promote_count('B-PLAN', focal_cache, 'joint', metric),
                                              promote_count('B-FRESH', 'none', rule, metric))))
                ensure(all(verified[metric][k] == v for k, v in counts.items()), 'paired promotion counts disagree')
                promotion_rows.append((matched, matched['conditional_action_differences_pp'][metric] | counts,
                                       verified[metric]))
                if rule == 'signed':
                    check_delta(matched['D_F'], squared_error(right), squared_error(left),
                                f'cap {cap}/{focal_cache} paired SRS minus planned', draws)
                else:
                    ensure('A_F' not in matched and 'D_F' not in matched,
                           'rule-only contrast must not add a second RMSE result')
                contrasts.append(matched)
    h1 = [r'& & & \multicolumn{2}{c}{RMSE (pp)} & \multicolumn{2}{c}{Gain interval} \\',
          r'\cmidrule(lr){4-5}\cmidrule(l){6-7}',
          r'Workflow & $m$ & Mean calls & Acc. & Gain & Cov. (\%) & Width (pp) \\']
    h2 = [rf'& \multicolumn{{3}}{{c}}{{Gain $>2$ pp ($n={Ns[True]:,}$)}} & '
          rf'\multicolumn{{3}}{{c}}{{Gain $\le 2$ pp ($n={Ns[False]:,}$)}} \\',
          r'\cmidrule(lr){2-4}\cmidrule(l){5-7}',
          r'Workflow & Promote & Decline & Unres. & Promote & Decline & Unres. \\']
    out.mkdir(parents=True, exist_ok=True)
    for stem, hdr, rows in [('proxy_cost', h1, metrics), ('proxy_cost_actions', h2, decisions)]:
        write_fragment(out, stem, *fragment(stem, hdr, rows))
    write_fragment(out, 'proxy_cost_promotion', *contrast_fragment(promotion_rows, Ns))
    highlight = {N+m: [r for r in metrics[N+m] if r[0] in ('warm/B-PLAN','cold/B-PLAN','none/B-FRESH')]}
    write_fragment(out, 'proxy_cost_fixed', *fragment('proxy_cost_fixed', h1, highlight, show_cap=False))
    (out / 'proxy_cost.source.json').write_text(json.dumps(dict(
        result_revision=revision, source_path=str(summary_path.relative_to(artifacts)),
        source_sha256=file_sha(summary_path), case_sha256=digest,
        regime='helpful_stable', draws=draws, N=N, matched_m=m, budget_caps=[m, N+m],
        truth_actionable=Ns[True], truth_nonactionable=Ns[False], cells=provenance,
        paired_at_caps=contrasts), indent=2, allow_nan=False)+'\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifacts', type=Path, required=True)
    p.add_argument('--analysis-revision', required=True)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    build(args.artifacts, args.analysis_revision, args.out)


if __name__ == '__main__':
    main()
