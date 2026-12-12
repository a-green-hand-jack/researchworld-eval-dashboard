"""Regenerate paper displays from the analysis-owned full run (no refits)."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path

from .decisions import Counts, Endpoints, Sign, counts_at, difference_bracket, paired_families
from .inspect_pdf import check_figure
from .layouts import FULL_WIDTH_BP, PLOT_TYPE_BP, MTFamily, RandomMean, arena_figure, mt_figure

CORE = ('arena', 'mt_common_human', 'mt_common_gpt')
ARCHIVE = ('mt_original_human', 'mt_original_gpt')
CONTROLS = ('mt_balanced_human', 'mt_balanced_gpt', 'mt_natural_human', 'mt_natural_gpt')
VIEWS = dict(zip(CORE + ARCHIVE + CONTROLS, (
    'Arena crowd', 'MT matched: human', 'MT matched: GPT-4', 'MT original: human',
    'MT original: GPT-4', 'MT balanced: human', 'MT balanced: GPT-4',
    'MT near-natural: human', 'MT near-natural: GPT-4')))
CUTS = ('k1', 'k2', 'k4', 'k8', '0.1%', '1%')
STATES = ('witnessed', 'stable', 'unresolved')


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Results:
    """Cross-check bytes against the result manifest when loading the package."""

    def __init__(self, root: Path):
        self.root = root
        manifest = root / 'manifest.json'
        self.manifest = json.loads(manifest.read_text()) if manifest.is_file() else None
        self.index = {r['path']: r for r in self.manifest['files']} if self.manifest else None
        self.used = {}

    def read(self, name):
        raw = (self.root / name).read_bytes()
        digest = sha256(raw).hexdigest()
        if self.index is not None:
            rec = self.index[name]
            require(rec['size'] == len(raw) and rec['sha256'] == digest,
                    f'{name}: does not match analysis result manifest; check Git LFS')
        self.used[name] = digest
        return json.loads(raw)


def check_bracket(row, counts):
    require(counts == Counts(row['stable'], row['witnessed'], row['unresolved']) and
            counts.total == row['n'], 'decision count cross-check failed')
    if counts.total:
        require(all(math.isclose(float(bound), row[side], abs_tol=1e-12)
                    for side, bound in zip(('L', 'U'), counts.bracket())),
                'summary fraction does not match verified endpoint counts')
    else:
        require(row['L'] is None and row['U'] is None, 'empty family reported as fraction')
    return counts


def pair_key(p):
    return p['canonical_a'], p['canonical_b']


def endpoints(p):
    require(Sign(p['baseline_sign']).strict and p['lower_k'] == p['stable_k'] + 1,
            'cannot display invalid endpoints or an unverified baseline order')
    return Endpoints(p['stable_k'], p['loss_k'])


def render_figures(r, out, a, h, g, p):
    arena_by = {}
    for family in ('adjacent', 'leader', 'union'):
        cases = {pair_key(q): endpoints(q) for q in a['pairs'] if family in q['families']}
        rows = {q['k']: q for q in a['by_budget'] if q['family'] == family}
        require(list(rows) == a['budgets'], f'Arena {family}: incomplete budget grid')
        arena_by[family] = {k: check_bracket(row, counts_at(cases, k)) for k, row in rows.items()}
    random = r.read('summary/arena_family_random.json')
    rand_series = []
    for fam in ('union', 'all_strict'):
        n = arena_by['union'][0].total if fam == 'union' else sum(
            Sign(q['baseline_sign']).strict for q in a['pairs'])
        series = {}
        for row in random:
            if row['family'] != fam:
                continue
            require(row['N'] == a['N'] and row['n_pairs'] == n and row['k'] <= row['eligible'],
                    f'{fam}: inconsistent sample scope, target coverage or eligibility')
            b = row['loss']
            mean = b['mean_lo'] if b['mean_lo'] == b['mean_hi'] else None
            series[row['k']] = RandomMean(row['draws'], b['mc_lo'], b['mc_hi'], mean)
        require(list(series) == a['budgets'][1:], f'{fam}: unexpected exact-k budget grid')
        rand_series.append(series)
    ak = a['budgets']
    arena_figure(out / 'figures/arena-audit.pdf', n_rows=a['N'],
                 ticks=[0, 1, 32, 128, 574, ak[-1]], adjacent=arena_by['adjacent'],
                 challengers=arena_by['leader'], random_mean=rand_series[0],
                 all_random_mean=rand_series[1], random_ticks=[1, 8, 32, 128, 574, ak[-1]],
                 percent_ticks=[1, 32, 574, ak[-1]])

    require(h['N'] == g['N'] == p['N'] and h['cell_keys'] == g['cell_keys'] and
            h['budgets'] == g['budgets'], 'MT streams must share content support and edit budgets')
    human = {pair_key(q): q for q in h['pairs']}
    gpt = {pair_key(q): q for q in g['pairs']}
    paired = paired_families({k: Sign(q['baseline_sign']) for k, q in human.items()},
                             {k: Sign(q['baseline_sign']) for k, q in gpt.items()})
    for q in p['directions']:
        k = pair_key(q)
        require(q['human_sign'] == human[k]['baseline_sign'] and
                q['gpt_sign'] == gpt[k]['baseline_sign'], f'{k}: canonical signs disagree')
    fs = []
    for mode, ids, title in [('both_strict', paired.own_order, 'Own baseline order'),
                             ('concordant', paired.concordant, 'Common direction')]:
        if not ids:
            continue
        hm = {k: endpoints(human[k]) for k in ids}
        gm = {k: endpoints(gpt[k]) for k in ids}
        hs, gs = {}, {}
        for row in p['by_budget']:
            if row['family'] != mode:
                continue
            k = row['k']
            hs[k] = check_bracket(row['human'], counts_at(hm, k))
            gs[k] = check_bracket(row['gpt'], counts_at(gm, k))
            require(difference_bracket(hs[k], gs[k]) ==
                    (Fraction(row['L_num'], len(ids)), Fraction(row['U_num'], len(ids))),
                    f'{mode}:{k}: exact difference endpoint mismatch')
        require(list(hs) == h['budgets'], f'{mode}: incomplete paired budget grid')
        fs.append(MTFamily(title, hs, gs))
    require(bool(fs), 'no MT strict-both contrasts; revise the plot before rendering')
    coincident = paired.own_order == paired.concordant
    own = MTFamily('Own order and common direction' if coincident else fs[0].title,
                   fs[0].human, fs[0].gpt)
    mt_figure(out / 'figures/mt-paired-audit.pdf', n_rows=p['N'], ticks=h['budgets'],
              own=own, concordant=fs[1] if len(fs) == 2 and not coincident else None)
    for pdf in sorted((out / 'figures').glob('*.pdf')):
        f = check_figure(pdf, placed_width_bp=FULL_WIDTH_BP, type_floor_bp=PLOT_TYPE_BP)
        require(not f.issues, f'{pdf.name}: {f.issues}')


def esc(text):
    return ''.join({'&': r'\&', '%': r'\%', '_': r'\_', '#': r'\#', '$': r'\$',
                    '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}',
                    '\\': r'\textbackslash{}', '^': r'\textasciicircum{}',
                    '–': '--', '−': r'\ensuremath{-}'}.get(c, c) for c in str(text))


def nfmt(x):
    return f'{x:,}' if x is not None else '---'


def triplet(c):
    return '/'.join(str(c[k]) for k in STATES)


def table(out, name, cols, headers, rows):
    """Body fragments; headings, wrapper and caption belong in the manuscript."""
    require(len(cols) == len(headers) and all(len(r) == len(cols) for r in rows),
            f'{name}: inconsistent column count')
    colspec = cols.replace('X', r'>{\raggedright\arraybackslash}X')
    spec = r'\begin{tabularx}{\linewidth}{@{}' + colspec + '@{}}'
    text = ['% Auto-generated by displays.presentation.generate. Do not edit.',
            r'\begingroup\small\setlength{\tabcolsep}{4pt}', spec, r'\toprule',
            ' & '.join(headers) + r' \\', r'\midrule']
    text.extend(r'\addlinespace' if all(c is None for c in row) else
                ' & '.join(str(c) for c in row) + r' \\' for row in rows)
    text.extend([r'\bottomrule', r'\end{tabularx}', r'\endgroup'])
    path = out / 'tables' / f'{name}.tex'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(text) + '\n', encoding='utf-8')


def designs(r, out, reports):
    data = r.read('summary/design_ledger.json')
    mt = r.read('audit/ingest_mt.json')
    n_common = mt['exact_matched_keys']
    require(n_common == len(mt['exact_cells']) == reports['mt_common_human']['N'] ==
            reports['mt_common_gpt']['N'], 'matched MT row counts do not balance')
    require(mt['human']['valid'] - mt['human_matched_extra_rows'] - mt['human_rows_no_gpt_key'] -
            mt['human_rows_on_shared_key_content_mismatch'] == n_common and
            mt['gpt']['valid'] - mt['gpt_keys_without_exact_matched_human'] == n_common,
            'MT label ledger does not close')
    rows = {}
    for v in data['views']:
        require(v['decisive'] + v['ties'] == v['N'] == sum(e['N'] for e in v['edges']),
                f"{v['view']}: inconsistent exposure counts")
        if v['view'] in reports:
            require(reports[v['view']]['view_ledger'] == v, 'audit and ledger disagree')
        exposures = [e['N'] for e in v['edges']]
        span = str(min(exposures)) if min(exposures) == max(exposures) else f'{min(exposures)}--{max(exposures):,}'
        rows[v['view']] = [VIEWS[v['view']], nfmt(len(v['models'])), nfmt(v['N']), nfmt(v['decisive']),
                          nfmt(v['ties']), nfmt(v['inconsistent_ties']), span]
    header = ['Snapshot and stream', 'Models', 'Rows', 'Decisive', 'Ties', 'Incons.', 'Rows/pair']
    table(out, 'designs', 'Xrrrrrr', header, [rows[v] for v in CORE + ARCHIVE])
    table(out, 'design-controls', 'Xrrrrrr', header, [rows[v] for v in CONTROLS])
    filtering = [
        ['Arena rows invalid', nfmt(data['arena']['removed'])],
        ['MT shared cell keys', nfmt(mt['shared_keys_before_content'])],
        ['Shared keys without exact archival answer match', nfmt(mt['shared_keys_no_exact_match'])],
        ['Matched cells, one judgment per stream', nfmt(n_common)],
        ['Extra repeated human labels on matched cells not drawn', nfmt(mt['human_matched_extra_rows'])],
        ['GPT-4 cells without exactly matched human support', nfmt(mt['gpt_keys_without_exact_matched_human'])],
        ['Matched human labels: authors / experts',
         f"{reports['mt_common_human']['view_ledger']['human_author']:,} / "
         f"{reports['mt_common_human']['view_ledger']['human_expert']:,}"],
    ]
    table(out, 'matching-ledger', 'Xr', ['Filter or selection event', 'Count'], filtering)


def select_roles(r, out):
    roles = r.read('summary/rank_roles.json')
    lookup = {(p['view'], p['role'], p['cut']): p for p in roles}
    require(len(roles) == len(lookup) == len(CUTS) * len(CORE) * 5, 'rank-role grid incomplete')
    rows, detail = [], []
    for view in CORE:
        result = [VIEWS[view]]
        for cut in CUTS:
            f = [lookup[view, i, cut] for i in range(1, 6)]
            require(len({(x['N'], x['k'], x['eligible']) for x in f}) == 1,
                    'rank-role budget/eligibility mismatch')
            c = Counter(p['state'] for p in f)
            cell = triplet(c)
            if sum(c[s] for s in STATES) != 5:
                cell += rf" $^{{\dagger{5 - sum(c[s] for s in STATES)}}}$"
            if cut.endswith('%'):
                cell += f" ({f[0]['k']})"
            result.append(cell)
        rows.append(result)
        for i in range(1, 6):
            base = lookup[view, i, 'k1']
            status = '/'.join({'stable': 'S', 'witnessed': 'W', 'unresolved': 'U',
                               'rank_unresolved': '?'}[lookup[view, i, cut]['state']] for cut in CUTS)
            names = f"{esc(base['a'])} vs. {esc(base['b'])}" if base['a'] else 'No verified rank slots'
            names = names.replace('-', r'-\allowbreak{}')
            detail.append([f'{VIEWS[view]}, {i}--{i+1}', names, bracket(base['lower'], base['upper']),
                           nfmt(base['reversal']), status])
    table(out, 'rank-roles', 'Xrrrrrr', ['Baseline ranks 1--6', '1', '2', '4', '8',
                                        '0.1\% ($k$)', '1\% ($k$)'], rows)
    table(out, 'rank-roles-detail', 'lXrrr', ['View and ranks', 'Higher / lower at baseline',
                                             '$m_*$', 'Strict by', 'Decisions'], detail)
    return lookup


def bracket(lo, hi):
    if lo is None:
        return '---'
    if hi is None:
        return f'$\\ge {lo}$'
    return f'$[{lo},{hi}]$'


def interval_number(lo, hi, digits=3):
    return f'$[{lo:.{digits}f}, {hi:.{digits}f}]$'


def key_contrasts(r, out, a, lookup):
    overlap = r.read('summary/arena_sampling_overlap.json')
    random = {(p['pair'], p['k']): p for p in r.read('resample/arena_random.json')['pairs']}
    pa = {p['pair']: p for p in a['pairs']}
    rows = []
    for i, k in ((1, 1), (5, 2)):
        case = lookup['arena', i, f'k{k}']
        p = pa[case['target']]
        rows.append(make_key_row(f'Ranks {i}--{i+1}', p, case['k'],
                                 case['bootstrap']['row'], case['random']['loss']))
    for q in overlap['pairs']:
        if not all(q['supported'].values()) or q['loss_k'] is None or q['loss_k'] > 32:
            continue
        p = pa[q['pair']]
        label = f"{esc(p['a'])} vs. {esc(p['b'])}".replace('-', r'-\allowbreak{}')
        lo, hi = q['margins']['row']
        rows.append(make_key_row(label, p, 32, {'lo': lo, 'hi': hi}, random[p['pair'], 32]['loss']))
    table(out, 'key-contrasts', 'Xrrrrr', ['Arena order', '$m_*$', 'Row bootstrap', '$k$',
                                           'Hits/draws', 'MC upper'], rows)


def make_key_row(label, p, k, boot, random):
    lo = random['definite']
    hi = random['possible']
    hits = nfmt(lo) if lo == hi else f'{lo}--{hi}'
    return [label, bracket(p['lower_k'], p['loss_k']), interval_number(boot['lo'], boot['hi']),
            k, f"{hits}/{nfmt(random['draws'])}", f"{100*random['mc_hi']:.3f}\\%"]


def mt_cases(r, out, human, gpt):
    p_g = {pair_key(p): p for p in gpt['pairs']}
    boots = [{p['pair']: p for p in r.read(f'resample/{v}_question.json')['pairs']}
             for v in ('mt_common_human', 'mt_common_gpt')]
    rows = []
    for hp in human['pairs']:
        gp = p_g[pair_key(hp)]
        require(hp['baseline_sign'] == gp['baseline_sign'] and Sign(hp['baseline_sign']).strict,
                'MT case table for same orientations needs revision')
        b_h, b_g = boots[0][hp['pair']], boots[1][gp['pair']]
        names = f"{esc(hp['a'])} vs. {esc(hp['b'])}".replace('-', r'-\allowbreak{}')
        rows.append([names, bracket(hp['lower_k'], hp['loss_k']), bracket(gp['lower_k'], gp['loss_k']),
                     interval_number(b_h['lo'], b_h['hi']), interval_number(b_g['lo'], b_g['hi'])])
    table(out, 'mt-cases', 'Xrrrr', ['Common baseline order', 'Human $m_*$', 'GPT-4 $m_*$',
                                    'Human gap CI', 'GPT-4 gap CI'], rows)
    rules = r.read('summary/paired_mt_rules.json')
    rows = []
    labels = [('ridge001', 'Ridge $0.01$'), ('ridge1', 'Ridge $1$'),
              ('mutable_ties', 'Mutable ties'), ('drop_inconsistent', 'Drop inconsistent cells')]
    for key, label in labels:
        doc = rules[key]
        by_k = {q['k']: q for q in doc['by_budget'] if q['family'] == 'both_strict'}
        vals = [by_k[k] for k in (8, 32, 64)]
        require(len({q['n'] for q in vals}) == 1, 'rule contrast denominators differ across budgets')
        rows.append([label, nfmt(doc['N']), vals[0]['n'],
                     *[bracket(q['L_num'], q['U_num']) for q in vals]])
    table(out, 'mt-rules', 'Xrrrrr', ['Alternative rule', 'Rows/stream', 'Pairs',
                                     '$k=8$', '$k=32$', '$k=64$'], rows)


def mt_controls(r, out):
    reps = {(x['scheme'], x['k']): x for x in r.read('summary/mt_repeat_decisions.json')
            if x['family'] == 'both_strict'}
    ledger = {v['view']: v for v in r.read('summary/design_ledger.json')['views']}
    rows = []
    for scheme, name in [('common', 'Full common support'), ('balanced', 'Balanced'),
                         ('natural', 'Near-natural')]:
        result = [name, nfmt(ledger[f'mt_{scheme}_human']['N'])]
        for k in (16, 32, 64):
            x = reps[scheme, k]
            categories = ('human_higher', 'gpt_higher', 'equal_fraction', 'not_identified')
            d = Counter(x['decisions'])
            require(not d.keys() - set(categories) and sum(d.values()) == x['repeats'],
                    f'repeat total mismatch or unavailable decisions at {scheme} k={k}')
            result.append('/'.join(str(d[z]) for z in categories))
        rows.append(result)
    table(out, 'mt-controls', 'Xrrrr', ['Paired schedule', 'Rows/stream', '$k=16$', '$k=32$', '$k=64$'], rows)


def validation(r, out):
    summary = r.read('validation/summary.json')
    labels = {'fixture_equality': 'Equality fixture', 'fixture_nonincident': 'Nonincident fixture',
              'fixture_ties': 'Mutable-ties fixture', 'mt_oracle_human': 'MT unequal: human',
              'mt_oracle_gpt': 'MT unequal: GPT-4', 'mt_oracle_balanced_human': 'MT balanced: human',
              'mt_oracle_balanced_gpt': 'MT balanced: GPT-4'}
    require(set(labels) == {x['view'] for x in summary['fixtures']}, 'unexpected oracle fixture list')
    rows = []
    for d in summary['fixtures']:
        c = d['counts']
        raw = r.read(f"validation/{d['view']}.json")['rows']
        signs = [(x, y) for a in raw for x, y in zip(a['oracle'], a['checked'], strict=True)]
        both = [(x, y) for x, y in signs if x != 2 and y != 2]
        unknown_o = sum(x == 2 for x, _ in signs)
        unknown_c = sum(y == 2 for _, y in signs)
        require((len(raw), len(both), unknown_o, unknown_c) ==
                (c['allocations'], c['overlaps'], c['oracle_unknown'], c['checked_unknown']),
                'oracle sign coverage does not match stored allocations')
        rows.append([labels[d['view']], d['N'], nfmt(len(raw)), nfmt(len(both)),
                     nfmt(sum(x != y for x, y in both)), nfmt(unknown_o), nfmt(unknown_c)])
    table(out, 'method-checks', 'Xrrrrrr', ['Enumeration case', 'Rows', 'Allocs.', 'Both signs',
                                            'Disagree', 'Oracle ?', 'Check ?'], rows)
    rows = []
    names = {'pooled': 'Pooled influence', 'full': 'Unpooled influence',
             'incident': 'Pooled, incident only', 'nonincident': 'Pooled, nonincident only',
             'h2h_first': 'Direct matchups first'}
    for x in r.read('summary/method_comparison.json'):
        if x['view'] == 'arena' and x['k'] == 1024:
            rows.append([names[x['method']], nfmt(x['capped_proposals']), nfmt(x['actual_refits']),
                         f"{x['search_seconds']:.2f}", f"{x['witness']}/{x['n']}"])
    table(out, 'search-checks', 'Xrrrr', ['Arena search arm', 'Proposal cap', 'Refits', 'Seconds',
                                          'Losses by 1,024'], rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results', type=Path, default=Path('reproduction/results'))
    p.add_argument('--out', type=Path, default=Path('displays'))
    a = p.parse_args()
    r = Results(a.results)
    reports = {name: r.read(f'audit/{name}.json') for name in CORE}
    arena, human, gpt = [reports[v] for v in CORE]
    pmt = r.read('summary/paired_mt.json')
    render_figures(r, a.out, arena, human, gpt, pmt)
    designs(r, a.out, reports)
    lookup = select_roles(r, a.out)
    key_contrasts(r, a.out, arena, lookup)
    mt_controls(r, a.out)
    mt_cases(r, a.out, human, gpt)
    validation(r, a.out)
    print(f'Rendered two figures and eleven table fragments from {len(r.used)} checked inputs.')


if __name__ == '__main__':
    main()
