"""Generate paper displays from the validated analysis result ledgers only."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import numpy as np
import pandas as pd

from extra_tables import bootstrap_tex, discordance_tex, methods_tex
from matched import MatchedDecision, matched_audit_pdf, matched_selection_tex
from native import AtBudget, NativeAuditPanel, NativeDecision, native_audit_pdf, native_priority_tex
from stochastic import (Audit, BudgetPoint, NativePanel, TrialSummary, native_random_counts_tex,
                        render_native_random)
from style import LogicalBand
from table_text import tex_text

NATIVE = {"arena": "Arena crowd", "mt_human": "MT-Bench human", "mt_gpt": "MT-Bench GPT-4 judge"}
GRID_STATE = {"certified": Audit.CERTIFIED, "witnessed": Audit.WITNESS, "unresolved": Audit.UNRESOLVED}
UNIQUE = {"strict_preserved", "tie_or_overtake_witnessed", "unresolved"}
OTHER_BASELINE = {"tie", "tied", "ambiguous"}
DRAW0 = 0
RIDGE = 1.0


class Results:
    """Collect the hashes of files actually consumed for reproducible provenance."""

    def __init__(self, root: Path):
        self.root = root
        self.digests = {}
        self._cache = {}

    def load(self, relative: str):
        if relative not in self._cache:
            p = self.root / relative
            with p.open('rb') as f:
                self.digests[relative] = __import__('hashlib').file_digest(f, 'sha256').hexdigest()
            if p.suffix == '.parquet':
                self._cache[relative] = pd.read_parquet(p)
            elif p.suffix == '.json':
                self._cache[relative] = json.loads(p.read_bytes())
            else:
                raise ValueError(f'Unrecognized result file: {p}')
        return self._cache[relative]

    def audit(self, part, name):
        return self.load(f'audit/{part}/{name}.parquet')

    def mc(self, name):
        return self.load(f'uncertainty/{name}/mc_summary.parquet')


def _maybe_int(x):
    if pd.isna(x):
        return None
    if int(x) != x:
        raise ValueError(f'Expected integer count, got {x}')
    return int(x)


def _rows(frame):
    return frame.to_dict(orient='records')


def _keyed(frame, key):
    records = _rows(frame)
    by_key = {tuple(r[k] for k in key): r for r in records}
    if len(by_key) != len(records):
        raise ValueError(f'Non-unique result key {key}')
    return by_key


def _strict_label(row):
    base = row['baseline_status']
    if base == 'strict':
        return None
    if base in ('tie', 'tied'):
        return 'Baseline tie'
    if base == 'ambiguous':
        return 'Ambiguous\nbaseline'
    raise ValueError(f'Unexpected baseline status: {base}')


def _audit_state(name):
    if name in OTHER_BASELINE:
        return None
    return GRID_STATE[name]


def _main_cases(frame):
    return frame[(frame['ridge'] == RIDGE) & (frame['draw'] == DRAW0)
                 & (frame['design'] == 'native') & (frame['permission'] == 'unrestricted')]


def _nice_name(model):
    # Compact aliases, preserving distinguishing version tokens. The appendix
    # writes a checked mapping back to the original model IDs.
    replacements = {
        'gpt-4': 'GPT-4', 'claude-v1': 'Claude-v1', 'gpt-3.5-turbo': 'GPT-3.5',
        'llama-13b': 'LLaMA-13B', 'alpaca-13b': 'Alpaca-13B', 'vicuna-13b': 'Vicuna-13B',
        'vicuna-13b-v1.2': 'Vicuna-v1.2',
        'gpt-4-0125-preview': 'GPT-4 0125p', 'gpt-4-1106-preview': 'GPT-4 1106p',
        'gpt-4-0314': 'GPT-4 0314', 'gpt-4-0613': 'GPT-4 0613',
        'claude-3-opus-20240229': 'Claude 3 Opus', 'claude-3-sonnet-20240229': 'Claude 3 Sonnet',
        'claude-3-haiku-20240307': 'Claude 3 Haiku', 'gpt-4-turbo-2024-04-09': 'GPT-4 Turbo Apr09',
        'gemini-1.5-pro-api-0409-preview': 'Gemini 1.5 Pro 0409p',
    }
    return replacements.get(model, model)


def _validate_aliases(ids):
    ids = set(ids)
    if len(ids) != len({_nice_name(model) for model in ids}):
        raise ValueError('Two model identities have the same display name')


def _driver_text(row):
    def label(cell):
        names = cell.split('|')
        more = f' +{len(names)-1}' if len(names) > 1 else ''
        return _nice_name(names[0]) + more

    lo, hi = row.get('strict_l_challengers'), row.get('strict_u_challengers')
    if pd.isna(lo) and pd.isna(hi):
        return ()
    if not pd.isna(lo) and not pd.isna(hi) and lo == hi:
        return ('Both bounds: ' + label(lo),)
    fields = [('Lower: ', lo), ('Upper: ', hi)]
    return tuple(prefix + label(cell) for prefix, cell in fields if not pd.isna(cell))


def _priority(grid, denom):
    cols = [denom // 200, denom // 100]
    by_nominal = defaultdict(list)
    for row in grid:
        for nominal in str(row['nominal_p_units']).split('|'):
            by_nominal[int(nominal)].append(row)
    output = []
    for q in cols:
        [record] = by_nominal[q]
        expected = int(record['n']) * q // denom
        if expected != record['k']:
            raise ValueError('Reported integer budget disagrees with nominal grid')
        state = _audit_state(record['strict_status'])
        uniqueness = record['uniqueness_status']
        if state is not None and uniqueness not in UNIQUE:
            raise ValueError(f'Unrecognized uniqueness status: {uniqueness}')
        tie = bool(record['exact_tie_attainable'])
        output.append(AtBudget(expected, state, uniqueness, tie))
    return tuple(output)


def _native_decision(row, label, grid, denom, drivers=()):
    band = None
    reason = _strict_label(row)
    if reason is None:
        lo, hi = _maybe_int(row['strict_l']), _maybe_int(row['strict_u'])
        if lo is None:
            if not row['strict_impossible'] or hi is not None:
                raise ValueError('Missing strict lower bound without impossibility proof')
            reason = 'Impossible'
        else:
            if row['strict_upper_status'] != ('censored' if hi is None else 'verified'):
                raise ValueError('Strict endpoint status mismatch')
            band = LogicalBand(lo, hi)
    return NativeDecision(label, int(row['n']), band, reason, drivers, _priority(grid, denom))


def _tabular(cols, headings):
    return [rf'\begin{{tabular}}{{@{{}}{cols}@{{}}}}', r'\toprule',
            ' & '.join(headings) + r' \\', r'\midrule']


def _finish(lines):
    return '\n'.join([*lines, r'\bottomrule', r'\end{tabular}']) + '\n'


def render_native(results, out):
    frames = {table: _main_cases(results.audit('native', table)) for table in (
        'winner', 'winner_grid', 'pairs', 'pair_grid', 'scores')}
    run = results.load('audit/native/run.json')
    denom = run['grid_fraction_denominator']
    by_winner = _keyed(frames['winner'], ('schedule',))
    _validate_aliases(frames['scores']['model'])
    panels = []
    for schedule, title in NATIVE.items():
        w = by_winner[(schedule,)]
        base = w['baseline_winner']
        label = ('Winner: ' + _nice_name(base)) if not pd.isna(base) else 'First place'
        winner_grid = _rows(frames['winner_grid'][frames['winner_grid']['schedule'] == schedule])
        winner = _native_decision(w, label, winner_grid, denom, _driver_text(w))
        fg = frames['pair_grid']
        sub = frames['pairs'][frames['pairs']['schedule'] == schedule]
        scores = _rows(frames['scores'][frames['scores']['schedule'] == schedule])
        rank = {r['model']: r['row_order'] for r in scores}
        pairs = sorted((r for r in _rows(sub) if r['is_top5_adjacent']),
                       key=lambda p: min(rank[p['model_x']], rank[p['model_y']]))
        if len(pairs) != min(5, len(rank)) - 1:
            raise ValueError(f'Incomplete native adjacent coverage for {schedule}')
        expected = {m for m in rank if m != base} if w['baseline_status'] == 'strict' else set()
        if {r['challenger'] for r in _rows(sub) if r['is_winner_challenger']} != expected:
            raise ValueError(f'Incomplete native winner challenger coverage for {schedule}')
        adj = []
        for row in pairs:
            x, y = row['model_x'], row['model_y']
            pg = _rows(fg[(fg['schedule'] == schedule) & (fg['model_x'] == x) & (fg['model_y'] == y)])
            if row['baseline_status'] == 'strict':
                label = f"{_nice_name(row['leader'])} > {_nice_name(row['challenger'])}"
            else:
                label = f'{_nice_name(x)} / {_nice_name(y)}'
            if len(label) > 38:
                label = label.replace(' > ', ' >\n').replace(' / ', ' /\n')
            adj.append(_native_decision(row, label, pg, denom))
        panels.append(NativeAuditPanel(title, winner, tuple(adj)))
    panels = tuple(panels)
    native_audit_pdf(panels, out / 'native_audit.pdf')
    (out / 'native_radius_rows.tex').write_text(native_priority_tex(panels))
    alias = _tabular('ll', ['Display name', 'Model identifier'])
    for model in sorted(set(frames['scores']['model'])):
        if _nice_name(model) != model:
            alias.append(f'{tex_text(_nice_name(model))} & {tex_text(model)}' + r' \\')
    (out / 'model_aliases.tex').write_text(_finish(alias))


def render_schedules(results, out):
    by = _keyed(results.audit('native', 'schedule'), ('schedule',))
    ingest = _keyed(results.audit('native', 'ingest'), ('source',))
    win = _keyed(_main_cases(results.audit('native', 'winner')), ('schedule',))
    lines = _tabular('lrrrrl', ['Schedule', 'Rows', 'Models', 'Dyads', 'Ties', 'Native winner'])
    for schedule, title in NATIVE.items():
        r = by[(schedule,)]
        w = win[(schedule,)]
        if r['n'] != ingest[(schedule,)]['retained'] or r['n'] != w['n']:
            raise ValueError(f'Fitted schedule and ingest/winner counts disagree: {schedule}')
        winner = _strict_label(w) or _nice_name(w['baseline_winner'])
        fields = [tex_text(title), f"{r['n']:,}", str(r['models']), f"{r['dyads']}/{r['possible_dyads']}",
                  f"{r['ties']:,}", tex_text(winner)]
        lines.append(' & '.join(fields) + r' \\')
    lines.append(r'\addlinespace')
    for mode, title in [('common', 'Matched primary'), ('clean', 'Matched (no inconsistent cells)'),
                        ('balanced', 'Matched (balanced thinning)')]:
        h, g = (by[(f'{mode}_{j}',)] for j in ('human', 'gpt'))
        if any(h[q] != g[q] for q in ('n', 'models', 'dyads', 'possible_dyads', 'min_observed_dyad', 'max_dyad')):
            raise ValueError(f'Matched schedules differ in observed exposure summaries: {mode}')
        fields = [title, f"{h['n']:,}", str(h['models']), f"{h['dyads']}/{h['possible_dyads']}",
                  f"{h['ties']}/{g['ties']}", '--']
        lines.append(' & '.join(fields) + r' \\')
    (out / 'schedules.tex').write_text(_finish(lines))
    coverage = _tabular('lrrrrr', ['Schedule', 'Rows', 'Dyads', 'Rows/dyad', 'Rows/model', 'Inconsist.'])
    for (name,), r in by.items():
        n_inc = _maybe_int(r['position_inconsistent'])
        fields = [tex_text(NATIVE.get(name, name.replace('_', ' '))), f"{r['n']:,}",
                  f"{r['dyads']}/{r['possible_dyads']}",
                  f"{r['min_observed_dyad']:,}--{r['max_dyad']:,}",
                  f"{r['min_incident']:,}--{r['max_incident']:,}",
                  str(n_inc) if n_inc is not None else '--']
        coverage.append(' & '.join(fields) + r' \\')
    (out / 'schedule_coverage.tex').write_text(_finish(coverage))


def _matched_direction(row):
    if row['direction_status'] == 'human_larger':
        return 0
    if row['direction_status'] == 'gpt_larger':
        return 1
    if row['direction_status'] == 'impossible_reversal' or row['order_status'] != 'shared_strict_order':
        return 3
    return 2


def _radius_band(row):
    if row['order_status'] != 'shared_strict_order':
        reason = {'opposite_strict_order': 'Opposite order', 'baseline_tie': 'Baseline tie',
                  'ambiguous_baseline': 'Ambiguous order'}[row['order_status']]
        return None, reason
    if row['direction_status'] == 'impossible_reversal':
        return None, 'Impossible reversal'
    lo, hi = _maybe_int(row['radius_diff_lo']), _maybe_int(row['radius_diff_hi'])
    if lo is None and hi is None:
        return None, 'No finite bound'
    return LogicalBand(lo, hi), None


def _matched_records(results, variant):
    data = results.audit(variant, 'matched')
    current = data[(data['variant'] == variant) & (data['ridge'] == RIDGE)]
    keyed = _keyed(current, ('model_x', 'model_y', 'draw'))
    by = defaultdict(dict)
    for (x, y, draw), rec in keyed.items():
        by[(x, y)][draw] = rec
    run = results.load(f'audit/{variant}/run.json')
    d = int(run['matched']['human_draws'])
    if len(by) != 15 or any(set(recs) != set(range(d)) for recs in by.values()):
        raise ValueError(f'Incomplete {variant} fixed-identity/human-selection ledger')
    _validate_aliases(m for pair in by for m in pair)
    return by


def render_matched(results, out):
    for variant, figure_path, table_path in [
        ('common', 'matched_audit.pdf', 'matched_selections.tex'),
        ('balanced', 'matched_balanced.pdf', 'balanced_selections.tex'),
        ('clean', 'matched_clean.pdf', 'clean_selections.tex'),
    ]:
        by = _matched_records(results, variant)
        display = []
        for (x, y), recs in by.items():
            primary = recs[DRAW0]
            focus = {x, y} == {'gpt-4', 'claude-v1'}
            band, absent = _radius_band(primary)
            cnt = Counter(_matched_direction(r) for r in recs.values())
            display.append(MatchedDecision(f'{_nice_name(x)} / {_nice_name(y)}',
                                           primary['human_gap'], primary['gpt_gap'], band, absent,
                                           tuple(cnt[i] for i in range(4)), focus))
        display.sort(key=lambda row: (not row.focus, row.pair.casefold()))
        matched_audit_pdf(tuple(display), out / figure_path)
        (out / table_path).write_text(matched_selection_tex(tuple(display)))


def _winner_mc(results, source, grid, *, law='A_uniform_all', eligible=None,
               certificate_only=False):
    data = results.mc(source)
    primary = data[(data['schedule'] == source) & (data['decision'] == 'winner')
                   & (data['event'] == 'strict_overtake') & (data['law'] == law)]
    if primary.empty:
        raise ValueError(f'Missing strict-winner Monte Carlo reports: {source}/{law}')
    keyed = _keyed(primary, ('k',))
    g = _keyed(grid, ('k',))
    if set(keyed) - set(g):
        raise ValueError(f'MC budgets missing in audit: {source}')
    budgets = []
    for k, record in sorted(g.items()):
        [k] = k
        n = int(record['n'])
        row = keyed.get((k,))
        summary = None
        capacity = n if eligible is None else eligible
        if k > capacity:
            if row is not None and row['status'] == 'evaluated':
                raise ValueError(f'Infeasible exactly-k MC budget: {source}/{law}/{k}')
            continue
        if row is None or row['status'] != 'evaluated':
            raise ValueError(f'Missing feasible MC budget: {source}/{law}/{k}')
        if row['n'] != n or row['eligible_rows'] != capacity or abs(row['achieved_fraction'] - k/n) > 1e-12:
            raise ValueError(f'MC and audit schedule/exposure mismatch for {source}/{law}/{k}')
        if k == 0:
            if row['ci_type'] != 'deterministic_baseline' or row['events'] or row['ambiguous']:
                raise ValueError('Budget zero should be a deterministic baseline check only')
        else:
            if row['ci_type'] not in {'clopper_pearson', 'clopper_pearson_unknown_envelope'}:
                raise ValueError(f"Expected a pointwise two-tailed CP envelope: {source}/{law}/{k}: {row['ci_type']}")
            summary = TrialSummary(*(_maybe_int(row[q]) for q in ('trials', 'events', 'ambiguous')),
                                   row['ci_lo'], row['ci_hi'])
            if any(abs(a-b) > 1e-12 for a, b in zip(summary.empirical, (row['bound_point_lo'], row['bound_point_hi']))):
                raise ValueError('Empirical bounds do not agree with Monte Carlo count fields')
        strict = _audit_state(record['strict_status'])
        if certificate_only and strict != Audit.CERTIFIED:
            strict = Audit.UNRESOLVED
        budgets.append(BudgetPoint(int(k), strict, summary))
    return tuple(budgets)


def render_mc(results, out):
    win = _keyed(_main_cases(results.audit('native', 'winner')), ('schedule',))
    grid = _main_cases(results.audit('native', 'winner_grid'))
    title_map = {'arena': 'Arena / crowd', 'mt_human': 'MT-Bench / humans', 'mt_gpt': 'MT-Bench / GPT-4'}
    panels = []
    for source in NATIVE:
        w = win[(source,)]
        if w['baseline_status'] == 'strict':
            points = _winner_mc(results, source, grid[grid['schedule'] == source])
            panels.append(NativePanel(title_map[source], int(w['n']), points))
        else:
            panels.append(NativePanel(title_map[source], int(w['n']), (), 'No strict winner'))
    render_native_random(tuple(panels), out / 'native_random.pdf', zoom_mt=True)
    (out / 'native_random_counts.tex').write_text(native_random_counts_tex(tuple(panels)))


def render_method_checks(results, out):
    oracle = results.load('checks/oracle_methods.parquet')
    focal = _keyed(oracle[(oracle['part'] == 'native') & (oracle['schedule'] == 'mt_gpt')
                          & (oracle['ridge'] == RIDGE)], ('method',))
    cal = results.load('calibration/run.json')
    pairs = _main_cases(results.audit('native', 'pairs'))
    benchmark = pairs[(pairs['schedule'] == 'mt_gpt') & pairs['balanced'].fillna(False)
                      & (pairs['baseline_status'] == 'strict') & pairs['oracle_radius'].notna()]
    if len(benchmark) != focal[('combined',)]['attainable']:
        raise ValueError('Native GPT-4 benchmark sizes disagree')
    slack = (benchmark['oracle_radius'] - benchmark['local_static_predicted']).dropna()
    (out / 'method_checks.tex').write_text(methods_tex(cal, {m: r for (m,), r in focal.items()}, slack))


def render_reference_tables(results, out):
    boot = results.load('uncertainty/bootstrap_mt/bootstrap_summary.parquet')
    intervals = _keyed(boot, ('stream', 'model_x', 'model_y'))
    if len(intervals) != 45:
        raise ValueError('Expected all MT dyads for both streams and their paired gap difference')
    (out / 'matched_gap_bootstrap.tex').write_text(bootstrap_tex(intervals, _label_pair))
    disc = _keyed(results.audit('native', 'discordance'), ('human_label', 'gpt_label'))
    (out / 'discordance_labels.tex').write_text(discordance_tex(disc))


def _label_pair(x, y):
    return f'{_nice_name(x)} / {_nice_name(y)}'


def render_mc_laws(results, out):
    source = 'common_human'
    disc = results.audit('native', 'discordance')
    eligible = int(disc.loc[disc['human_label'] != disc['gpt_label'], 'count'].sum())
    panels = []
    for law, title, audit_part, permission, cap in [
        ('A_uniform_all', 'A: all cells', 'common', 'unrestricted', None),
        ('B_uniform_discordant', 'B: discordant cells', 'common', 'unrestricted', eligible),
        ('C_recorded_discordant', 'C: GPT-4 labels', 'restricted', 'gpt_relabel_only', eligible),
    ]:
        grid = results.audit(audit_part, 'winner_grid')
        grid = grid[(grid['schedule'] == source) & (grid['draw'] == DRAW0) & (grid['ridge'] == RIDGE)
                    & (grid['permission'] == permission)]
        n, = grid['n'].unique()
        table_title = f'{title} (eligible: {n if cap is None else cap:,})'
        if set(grid['baseline_status']) == {'strict'}:
            budgets = _winner_mc(results, source, grid, law=law, eligible=cap,
                                 certificate_only=(law == 'B_uniform_discordant'))
            panels.append((NativePanel(title, int(n), budgets), NativePanel(table_title, int(n), budgets)))
        else:
            panels.append((NativePanel(title, int(n), (), 'No strict winner'),
                           NativePanel(table_title, int(n), (), 'No strict winner')))
    render_native_random(tuple(p[0] for p in panels), out / 'discordance_random.pdf')
    (out / 'discordance_random_counts.tex').write_text(native_random_counts_tex(tuple(p[1] for p in panels)))


RENDERERS = {'schedules': render_schedules, 'native': render_native, 'matched': render_matched,
             'method_checks': render_method_checks, 'reference_tables': render_reference_tables,
             'stochastic': render_mc, 'discordance_random': render_mc_laws}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=Path('analysis/results'))
    parser.add_argument('--out', type=Path, default=Path('figures'))
    parser.add_argument('--only', nargs='+', choices=tuple(RENDERERS), default=list(RENDERERS))
    args = parser.parse_args()
    results = Results(args.results)
    if len(set(args.only)) != len(args.only):
        raise ValueError('Duplicate --only stage')
    with TemporaryDirectory() as td:
        current = Path(td)
        stage_report = {}
        t0 = perf_counter()
        for stage in args.only:
            before = set(current.iterdir())
            RENDERERS[stage](results, current)
            stage_report[stage] = sorted(p.name for p in set(current.iterdir()) - before)
        manifest = dict(stages=stage_report, result_root=str(args.results), inputs=results.digests,
                        outputs={p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(current.iterdir())},
                        settings=dict(ridge=RIDGE, human_selection_primary=DRAW0),
                        versions=dict(matplotlib=matplotlib.__version__, numpy=np.__version__, pandas=pd.__version__))
        suffix = '' if len(args.only) == len(RENDERERS) else '-' + '-'.join(args.only)
        (current / f'render_manifest{suffix}.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
        args.out.mkdir(parents=True, exist_ok=True)
        for p in sorted(current.iterdir()):
            (args.out / p.name).write_bytes(p.read_bytes())
        print(f'{len(manifest["outputs"])} displays in {perf_counter()-t0:.2f} s; source SHA-256s recorded')


if __name__ == '__main__':
    main()
