#!/usr/bin/env python3
"""Project released, pinned results to the manuscript skill audit schemas."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROD = 'analysis/results/production/'
DEV = 'analysis/results/development/'
EXPECTED_HEADLINE = '49f87de1ae5e163ed4c2a0ed8ede465a35e199edf6d3d990b1772388bf81bc7b'


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def load(path):
    return json.loads((ROOT / path).read_bytes())


def write(out, name, value):
    (out / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    p = lambda name: PROD + name
    headline = p('headline.json')
    assert sha(headline) == EXPECTED_HEADLINE, 'New production revision requires scientific review'
    h = load(headline)
    plan = load('analysis/plan.json')
    pp, dp = load(p('planned.json')), load(DEV + 'planned.json')
    for run in (pp, dp):
        for f, digest in run['experiment']['source'].items():
            assert sha('analysis/' + f) == digest, f
    for run, inv in ((PROD, load(p('inventory.json'))), (DEV, load(DEV + 'inventory.json'))):
        assert all(sha(run + f) == inv['verified_files'][f] for f in inv['exact_science_paths'])
    board_ids = plan['primary']
    assert [r['board'] for r in h['five_boards']] == board_ids
    rows, claims = [], []

    def mark(cid, value, source, *, n, denom, scope, unit='count', digits=0, split='primary', cohort='primary boards', arm='observed-board audit', aggregation='direct field'):
        rows.append(dict(row_id=cid, arm=arm, metric=cid, unit=unit, split=split, cohort=cohort,
                         denominator=denom, n=n, aggregation=aggregation, scope=scope, value=value, source=source))
        claims.append(dict(id=cid, value_row=cid, op='identity', digits=digits))

    H = {r['board']: r for r in h['five_boards']}
    assert H['nba-2014']['eligible_N'] == H['nba-2015']['eligible_N']  # Shared count in Appendix B.
    names = {'arena': 'arena', 'mt-human': 'mt-h', 'mt-gpt4': 'mt-g', 'nba-2014': 'nba14', 'nba-2015': 'nba15'}
    for k, b in H.items():
        src = headline + f'#five_boards[board={k}]'
        nd = dict(n=b['eligible_N'], denom='eligible outcomes', scope='ridge=1', cohort=k)
        if k in ('arena', 'mt-human', 'nba-2014'):
            lab = {'arena': 'arena-N', 'mt-human': 'mt-N', 'nba-2014': 'nba-season-N'}[k]
            mark(lab, b['eligible_N'], src + '.eligible_N', **nd)
        if k in ('arena', 'mt-human', 'nba-2015'):
            lab = {'arena': 'arena-cap', 'mt-human': 'mt-cap', 'nba-2015': 'nba15-cap'}[k]
            mark(lab, b['one_percent_cap'], src + '.one_percent_cap', **nd)
        if k == 'arena':
            mark('arena-radius', b['radius']['U'], src + '.radius: L=U, take U', **nd)
            assert b['radius']['L'] == b['radius']['U']
            mark('arena-through', b['radius']['certified_through'], src + '.radius.certified_through', **nd)
            u = b['uniform']
            sim = dict(n=u['n'], denom='planned uniform draws', scope='primary 1% cap, ridge=1', cohort=k, arm='uniform edits')
            mark('draws', u['n'], src + '.uniform.n', **sim)
            mark('arena-D', u['D'], src + '.uniform.D', **sim)
            mark('arena-upper-pct', 100*u['separate_family_cp'][1], src + '.uniform.separate_family_cp[1] * 100', unit='percent', digits=2, **sim)
        else:
            for side in ('L', 'U'):
                mark(names[k]+'-'+side, b['radius'][side], src+f'.radius.{side}', **nd)
            if k.startswith('nba-'):
                u = b['uniform']
                mark(names[k]+'-upper', u['separate_family_cp'][1]*100, src+'.uniform.separate_family_cp[1] * 100',
                     n=u['n'], denom='planned uniform draws', scope='primary 1% cap, ridge=1', cohort=k, arm='uniform edits', unit='percent', digits=2)
        boot = b['bootstrap']
        mark(names[k]+'-bootstrap-D', boot['overtakes'], src+'.bootstrap.overtakes', n=boot['n'],
             denom='planned fixed-roster bootstrap draws', scope='ridge=1', cohort=k, arm='sampling bootstrap')

    matches = [('primary', 'mt-diff'), ('no-inconsistent', 'mt-excl'), ('restored', 'mt-res')]
    for mode, cid in matches:
        loc = p(f'matched/{mode}/summary.json')
        m = load(loc)
        nd = dict(n=m['N'], denom='shared eligible MT-Bench cells', cohort=f'MT-Bench {mode}',
                  scope='matched ridge=1 radii after integer queries', split=mode)
        for side, field in [('lo','lower'), ('hi','upper')]:
            mark(cid+'-'+side, m[field], loc+'#'+field, **nd)
        mark('mt-K' if mode == 'primary' else cid+'-K', m['K'], loc+'#K', **nd)
        if mode == 'primary':
            mark('mt-advantage', -m['upper'], loc+'# -upper', **nd)
            mark('mt-cell-pct', 100*m['one_cell'], loc+'#one_cell * 100', digits=4, unit='percent', **nd)
            mark('mt-default-hi', m['before_extra_queries']['upper'], loc+'#before_extra_queries.upper', **nd)
            mark('mt-g-query', m['query_log'][0]['cap'], loc+'#query_log[0].cap', **nd)

    mf_files = {k: p(f'configs/{k}_r1/manifest.json') for k in H}
    mf = {k: load(f) for k, f in mf_files.items()}
    for k, cid in [('mt-human', 'mt-human-gap'), ('mt-gpt4','mt-gpt-gap')]:
        mark(cid, mf[k]['clean_min_leader_gap'], mf_files[k]+'#clean_min_leader_gap',
             n=mf[k]['eligible_N'], denom='eligible MT cells', scope='primary clean fit, ridge=1',
             cohort=k, unit='log-odds', digits=3)
    arena = mf['arena']
    a = arena['stage_accounting']
    for cid, value, key, scope in [
        ('arena-raw', a['raw_source_rows'], 'stage_accounting.raw_source_rows', 'source ballots'),
        ('arena-pre-roster', a['selected_before_roster'], 'stage_accounting.selected_before_roster', 'after hash split'),
        ('arena-models', arena['entrants'], 'entrants', 'protected complement roster')]:
        mark(cid, value, mf_files['arena']+'#'+key, n=a['raw_source_rows'], denom='source rows', scope=scope, cohort='Arena')
    mt_accounting = mf['mt-human']['stage_accounting']
    for cid, key in [('mt-questions','matched_questions'), ('mt-inconsistent','inconsistent_gpt_eligible')]:
        mark(cid, mt_accounting[key], mf_files['mt-human']+'#stage_accounting.'+key,
             n=H['mt-human']['eligible_N'], denom='matched cells', scope='question complement', cohort='MT-Bench')
    mark('mt-gpt-only', mt_accounting['gpt_only_response_keys'], mf_files['mt-human']+'#stage_accounting.gpt_only_response_keys',
         n=mt_accounting['gpt_response_keys'], denom='valid GPT-4 response keys', scope='question complement', cohort='MT-Bench')
    q = 'analysis/checks/production.json'
    v = load(q)
    mark('arena-dev-restorable', v['split_lineage']['arena']['development'], q+'#split_lineage.arena.development',
         n=v['split_lineage']['arena']['restored'], denom='eligible outcomes of fixed roster', scope='restored Arena', split='restored', cohort='arena-restored')

    for suffix, label in [('-restored_r1', 'arena-restored'), ('_r0.1', 'arena-weak-ridge'), ('_r10','arena-strong-ridge')]:
        loc = p(f'configs/arena{suffix}/summary.json')
        s = load(loc)
        cap = s['one_percent_cap']
        st = s['uniform'][str(cap)]
        nd = dict(n=st['n'], denom='planned uniform draws', scope=f'1% cap, ridge={s["ridge"]}', cohort=s['board'], split='sensitivity')
        mark(label+'-D', st['D'], loc+f'#uniform.{cap}.D', **nd)
        if label == 'arena-restored':
            mark(label+'-cap', cap, loc+'#one_percent_cap', n=s['eligible_N'], denom='eligible outcomes', scope='restored, ridge=1', cohort=s['board'], split='sensitivity')
            for i, side in enumerate(['lo','hi']):
                mark(label+'-cp-'+side, st['pointwise_cp'][i]*100, loc+f'#uniform.{cap}.pointwise_cp[{i}] * 100', digits=1, unit='percent', **nd)

    nba14_path = p('configs/nba-2014_r1/summary.json')
    local_cap = H['nba-2014']['radius']['certified_through']
    nb = load(nba14_path)['budgets'][str(local_cap)]
    assert nb['coverage']['added_norm_after_global'] == 1 and nb['all_challengers_certified']
    mark('nba14-local-cap', local_cap, nba14_path+f'#budgets.{local_cap}.cap (norm adds final target)',
         n=H['nba-2014']['eligible_N'], denom='eligible games', scope='radius tightening, ridge=1', cohort='nba-2014')

    coverage = Counter()
    arms = Counter()
    for b in H.values():
        coverage.update(b['at_one_percent']['coverage'])
        arms.update(b['at_one_percent']['arms'])
    for cid, key in [('targets','challengers'), ('witness','both_clean_profile'), ('same','clean_profile_same_candidate'),
                     ('outside','outside_direct_edge_necessary_at_cap'), ('cert','certified_non_overtake'), ('combined','combined_resolved')]:
        mark('cover-'+cid, coverage[key], headline+f'#sum(five_boards[*].at_one_percent.coverage.{key})',
             n=coverage['challengers'], denom='targets across eligible boards', scope='1% caps, ridge=1', aggregation='sum across all five boards')
    mark('cover-direct', arms['direct_crossings'], headline+'#sum(five_boards[*].at_one_percent.arms.direct_crossings)',
         n=coverage['challengers'], denom='targets across eligible boards', scope='1% caps, ridge=1', aggregation='sum across all five boards')

    oracle = DEV+'oracle_summary.json'
    fixtures = load(oracle)
    mark('oracle-fixtures', len(fixtures), oracle+'#length', split='development', cohort='oracle fixtures',
         n=len(fixtures), denom='synthetic and graph-based fixtures', scope='enumerated fixture budgets')
    nt = sum(x['target_states'] for x in fixtures)
    for cid, key in [('oracle-targets','target_states'), ('oracle-unknown','independent_unknowns')]:
        mark(cid, sum(x[key] for x in fixtures), oracle+f'#sum([*].{key})', split='development', cohort='oracle fixtures',
             n=nt, denom='target--state cases', scope='enumerated fixture budgets', aggregation='sum over fixtures')
    write(out, 'claim-rows.json', rows)
    write(out, 'claims.json', claims)

    primary = [c for c in pp['configurations'] if c['board'] in H and c['ridge'] == plan['primary_ridge']]
    assert [c['board'] for c in primary] == board_ids
    assert all(load(p(c['dir']+'/receipt.json'))['key'] == c['key'] for c in pp['configurations'])
    names_cpp = [load(p(c['dir']+'/manifest.json'))['board'] for c in primary]
    assert names_cpp == board_ids
    rcode = (ROOT/'analysis/run.py').read_text()
    start = rcode.index('def config(job):')
    stop = rcode.index('def common_pairs(')
    body = rcode[start:stop]
    stages = [('clean_fit', 'B = Board(p,ridge)'), ('targeted_grid', 'compute_budget(B,pairs,m,\'default_grid\',effort)'),
              ('uniform_refits', 'uniform_draw(B,m,k'), ('bootstrap_refits', 'boot.draw(k,')]
    offsets = [body.index(token) for _, token in stages]
    assert sorted(offsets) == offsets
    assert 'PANELS,PINS = load(' in rcode and 'outcome = matched(' in rcode
    bt = (ROOT/'analysis/bt.py').read_text()
    sim = (ROOT/'analysis/simulate.py').read_text()
    assert 'np.array([0.,.5,1.])' in bt and 'for step_no in range(80):' in bt
    assert 'replace=False' in sim and 'np.random.PCG64(' in sim and 'alpha/5' in sim
    settings = {
        'stage_order': ['load_boards', *(name for name, _ in stages), 'matched_queries'],
        'split': {'arena': a['roster_source'], 'arena_appearance_min': a['appearance_threshold'],
                  'mt_unit': mf['mt-human']['bootstrap_unit'], 'mt_primary_n': H['mt-human']['eligible_N'],
                  'nba_primary_ending_years': [mf[k]['stage_accounting']['season_ending'] for k in board_ids if k.startswith('nba-')]},
        'selection': {'witness_arms': plan['protected_witness_arms'], 'require_guarded_unique_leader': all(m['clean_unique'] for m in mf.values()),
                      'adaptive_refit_limit_per_target_cap': plan['optional_refits']},
        'objective': {'ridge_primary': mf['arena']['ridge'], 'ridge_sensitivity': sorted({c['ridge'] for c in pp['configurations'] if c['ridge'] != mf['arena']['ridge']}),
                      'count_scaled': True, 'outcome_values': [0., .5, 1.], 'iteration_cap': 80},
        'inference': {'rng': 'PCG64', 'seed': plan['root_seed'], 'uniform_without_replacement': True,
                      'bootstrap_units': [mf[k]['bootstrap_unit'] for k in board_ids], 'arithmetic': 'binary64 guarded, not interval arithmetic'},
        'budget': {'grid_rational_pairs': plan['grid_denominators'], 'special_counts': plan['special_counts'],
                   'primary_caps': [H[k]['one_percent_cap'] for k in board_ids], 'targeted': 'at most count', 'uniform': 'exact count',
                   'mt_total_additional_queries': plan['mt_extra_total'], 'mt_ceiling_divisor': plan['mt_extra_ceiling_denominator']},
        'evaluation': {'uniform_trials': sorted({s['uniform']['n'] for s in H.values()}), 'strict_overtake': True,
                       'one_sided_alpha_per_primary_board': plan['alpha']/len(board_ids),
                       'adjusted_upper_counts': 'confirmed plus unknown', 'pointwise_alpha': plan['alpha'],
                       'risk_reference': plan['risk_reference'], 'mt_materiality_edits': h['E3']['K']}}
    ocode = (ROOT/'analysis/oracle.py').read_text()
    assert "method='hybr'" in ocode and "method='BFGS'" in ocode and 'np.linalg.svd(' in ocode
    oracle_settings = {
        'stage_order': ['fixture_construction', 'enumerate_edits', 'independent_refit', 'compare_guarded_signs_and_bounds'],
        'split': {'graph_backed_fixtures': sum(f['source']!='synthetic' for f in fixtures), 'synthetic_fixtures': sum(f['source']=='synthetic' for f in fixtures)},
        'selection': 'enumerate legal edits; deduplicate equal aggregate states at least cost',
        'objective': 'ridge Bradley--Terry via centered score equations',
        'inference': {'independent_solver': 'HYBR with BFGS fallback', 'tied_parameterization': 'orthonormal tangent basis'},
        'budget': {'min_fixture_cap': min(f['cap'] for f in fixtures), 'max_fixture_cap': max(f['cap'] for f in fixtures)},
        'evaluation': {'target_state_cases': nt, 'independent_unknowns': sum(f['independent_unknowns'] for f in fixtures),
                       'guarded_opposites': sum(f['opposite_guarded_signs'] for f in fixtures), 'false_witnesses': sum(f['false_witnesses'] for f in fixtures)}}
    write(out, 'executed-methods.json', [dict(run_id='production', variant='all observed boards', settings=settings),
                                        dict(run_id='development', variant='exhaustive oracle', settings=oracle_settings)])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    main(parser.parse_args().out)
