"""Per-case table (one row per board x target x rule x unit x effort map x cap).
Reads the score-rule .npz, rank/Copeland .jsonl and the FTE case file of RESDIR; writes OUTDIR/cases_<board>.parquet.
Columns: board, target (board index = initial rank-1 under the board rule), model, family, org, init_rank_board, init_rank_same_rule, rule, rule_param (rho or kept trim fraction),
unit, effort_map, g_t, cap_fte (per-task cap in FTE, inf = ceilings only), rival_set, spill, variant, feasible (cost finite or already first), already_first, C1 (total effort in `unit`; inf = infeasible),
C0 (tasks touched), top_task_share (largest task's share of C1), in_rank_target_set (rank rules and the FTE linear/saturating cases cover the stratified Open LLM sample or all ranks >= 2 as stated in the manifest), samp_weight.
python3 code/scripts/90_build_cases.py BOARD RESDIR OUTDIR"""
import sys, os, glob, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import unit_weights, rule_scores; from families import *; from rankrules import borda_scores, wincount_scores, copeland_scores
from targets import oll_targets, OLL_STRATA
board, res, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True); TOL = 1e-9
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0')
n, m = B.n, B.m
fam = oll_family(B) if board == 'oll' else helm_family(B); org = oll_org(B) if board == 'oll' else helm_org(B)
strata = OLL_STRATA if board == 'oll' else None
tset = set(oll_targets(n).tolist()) if board == 'oll' else set(range(n))
sw = np.ones(n)
if board == 'oll':
    cnt = {}
    for lo, hi, k in OLL_STRATA:
        pool = list(range(lo - 1, min(hi, n))); sel = [t for t in tset if lo - 1 <= t <= min(hi, n) - 1]
        for t in sel: sw[t] = len(pool) / len(sel)
def rule_meta(r):
    if r == 'mean': return 'mean', 1.0
    if r == 'meanz': return 'mean_z', 1.0
    if r in ('min', 'max'): return r, -np.inf if r == 'min' else np.inf
    if r.startswith('pm'): return 'power_mean', float(r[2:])
    if r.startswith('trim'): k = int(r[4:]); return 'trimmed', k / m
    return r, np.nan
base_rule_scores = {}
def same_rule_rank(r, score):
    return 1 + (score[None, :] > score[:, None]).sum(1) if len(score) < 100 else (1 + len(score) - np.searchsorted(np.sort(score), score, 'right'))
frames = []
def add(rule, unit, tgt, cost, delta, rank_same, effort_map='linear', cap=np.inf, g_t='NA', variant='base', status=None, **extra):
    tgt = np.asarray(tgt); W = unit_weights(B, unit, tgt) if unit in ('raw', 'sd', 'hr', 'fte', 'fte75', 'fte90') else None
    name, par = rule_meta(rule)
    c = np.asarray(cost, float); first = c == 0
    if delta is not None and W is not None:
        d = np.nan_to_num(np.asarray(delta, float), nan=0.0); C0 = (d > TOL).sum(1).astype(float); tops = (W * d).max(1) / np.where(c > 0, c, np.nan)
        C0 = np.where(np.isfinite(c), C0, np.nan); tops = np.where(np.isfinite(c), tops, np.nan)
    else: C0 = np.full(len(tgt), np.nan); tops = np.full(len(tgt), np.nan)
    df = pd.DataFrame(dict(board=board, target=tgt.astype(int), model=[B.models[t] for t in tgt], family=fam[tgt], org=org[tgt], init_rank_board=tgt + 1,
                           init_rank_same_rule=rank_same[tgt] if rank_same is not None else np.nan, rule=name, rule_name=rule, rule_param=par, unit=unit, effort_map=effort_map, g_t=g_t,
                           cap_fte=cap, rival_set='all', spill='none', variant=variant, feasible=np.isfinite(c), already_first=first, C1=c, C0=C0, top_task_share=tops,
                           in_rank_target_set=np.isin(tgt, list(tset)), samp_weight=sw[tgt], solver_status=status if status is not None else 'optimal'))
    frames.append(df)
# --- score rules (census of targets)
for fz in sorted(glob.glob(os.path.join(res, f'score_{board}*.npz'))):
    z = np.load(fz)
    for k in z.files:
        p = k.split('|')
        if len(p) == 3 and p[2] == 'cost':
            sc = z[f'{p[0]}|score']; rk = (1 + (sc[None, :] > sc[:, None]).sum(1)) if n < 200 else n - np.searchsorted(np.sort(sc), sc, 'right') + 1
            add(p[0], p[1], np.arange(n), z[k], z[f'{p[0]}|{p[1]}|delta'], rk)
# --- rank rules (stratified Open LLM sample / all HELM)
rs = {'borda': borda_scores(B.S), 'wincount': wincount_scores(B.S), 'copeland': copeland_scores(B.S)}
rrk = {k: (n - np.searchsorted(np.sort(v), v, 'right') + 1) for k, v in rs.items()}
recs = {}; unsolved = []; caprec_over = {}
for fn in sorted(glob.glob(os.path.join(res, f'rank_{board}_*.jsonl')) + glob.glob(os.path.join(res, f'copeland_{board}_*.jsonl'))):
    for r in map(json.loads, open(fn)): recs[(r['rule'], r['unit'], r['target'])] = r
for fn in sorted(glob.glob(os.path.join(res, 'rerun', f'rerun_{board}_*.jsonl'))):     # long-limit re-solves of the MILPs that stopped at their time limit (13_rerun_unsolved.py) replace the original record
    for r in map(json.loads, open(fn)):
        if r['status'].startswith('fail'): continue          # the long-limit run found no incumbent: keep the original record (its time-limit incumbent)
        if r['cap_fte'] is None: recs[(r['rule'], r['unit'], r['target'])] = r
        else: caprec_over[(r['rule'], 'fte', float(r['cap_fte']), r['target'])] = r
for (rule, unit), grp in pd.DataFrame([(k[0], k[1], k[2]) for k in recs], columns=['rule', 'unit', 't']).groupby(['rule', 'unit']):
    ts = np.sort(grp.t.values); rr = [recs[(rule, unit, t)] for t in ts]
    bad = np.array([r['status'].startswith('fail') for r in rr])          # MILP stopped without an incumbent: unsolved, left out (listed in unsolved.csv), not 'infeasible'
    unsolved += [(board, rule, unit, int(t), r['status']) for t, r, b in zip(ts, rr, bad) if b]
    ts = ts[~bad]; rr = [r for r, b in zip(rr, bad) if not b]
    add(rule, unit, ts, [np.inf if r['cost'] is None else r['cost'] for r in rr], [[0.0 if x is None else x for x in r['delta']] for r in rr], rrk[rule], status=np.array([r['status'] for r in rr]))
# --- rank rules under per-task caps c * g_t (unit fte, linear), from 14_rank_caps.py (Open LLM)
caprec = {}
for fn in sorted(glob.glob(os.path.join(res, 'rankcap', f'rankcap_{board}_*.jsonl'))) if board == 'oll' else []:
    for r in map(json.loads, open(fn)): caprec[(r['rule'], r.get('unit', 'fte'), r['cap_fte'], r['target'])] = r
caprec.update(caprec_over)
for (rule, cunit, cap), grp in pd.DataFrame([(k[0], k[1], k[2], k[3]) for k in caprec], columns=['rule', 'cunit', 'cap', 't']).groupby(['rule', 'cunit', 'cap']):
    ts = np.sort(grp.t.values); rr = [caprec[(rule, cunit, cap, t)] for t in ts]; bad = np.array([r['status'].startswith('fail') for r in rr])
    unsolved += [(board, rule, f'{cunit}_cap{int(cap)}', int(t), r['status']) for t, r, b in zip(ts, rr, bad) if b]
    ts = ts[~bad]; rr = [r for r, b in zip(rr, bad) if not b]
    add(rule, cunit, ts, [np.inf if r['cost'] is None else r['cost'] for r in rr], [[0.0 if x is None else x for x in r['delta']] for r in rr], rrk[rule], cap=float(cap), g_t={'fte': 'median', 'fte75': 'p75', 'fte90': 'p90'}[cunit], status=np.array([r['status'] for r in rr]))
# --- FTE (Open LLM only): linear with caps and saturating, from 40_calibrated_oll.py
fz = os.path.join(res, 'calib', 'cases_oll_fte.csv.gz')
if board == 'oll' and os.path.exists(fz):
    d = pd.read_csv(fz); gname = {'fte': 'median', 'fte75': 'p75', 'fte90': 'p90'}
    for (unit, rule, cap, emap), g in d.groupby(['unit', 'rule', 'cap_FTE_per_task', 'effort_map']):
        c = g.cost_FTE.values; name, par = rule_meta(rule)
        sc = rule_scores(B, rule); rk = n - np.searchsorted(np.sort(sc), sc, 'right') + 1
        frames.append(pd.DataFrame(dict(board=board, target=g.target.values, model=[B.models[t] for t in g.target], family=fam[g.target.values], org=org[g.target.values], init_rank_board=g.init_rank.values,
                       init_rank_same_rule=rk[g.target.values], rule=name, rule_name=rule, rule_param=par, unit=unit, effort_map=emap, g_t=gname[unit], cap_fte=cap, rival_set='all', spill='none', variant='base',
                       feasible=np.isfinite(c), already_first=False, C1=c, C0=np.where(np.isfinite(c), g.breadth.values, np.nan), top_task_share=np.where(np.isfinite(c) & (c > 0), g.max_task_FTE.values / np.where(c > 0, c, np.nan), np.nan),
                       in_rank_target_set=np.isin(g.target.values, list(tset)), samp_weight=sw[g.target.values])))
cases = pd.concat(frames, ignore_index=True)
cases['n_models'] = n; cases['m_tasks'] = m; cases['eps'] = 0.0
cases['solver_status'] = cases.solver_status.fillna('optimal')
cases['C1_lb'] = np.where(cases.solver_status.astype(str) == 'timelimit', np.nan, cases.C1)    # lower bound on C1: equal to C1 when solved to optimality; NaN when a rank-rule MILP stopped at its time limit (no dual bound is recorded: C1 is then an upper bound only)
# --- trimmed-mean MILPs re-solved at a long limit with status and dual bound (105_trim_bounds.py): record the status, keep the better incumbent, and the dual bound as C1_lb
tb = [json.loads(l) for fn in sorted(glob.glob(os.path.join(res, 'trimb', f'tb_{board}_*.jsonl'))) for l in open(fn) if l.strip()]
hit_all = np.zeros(len(cases), dtype=bool)
if tb:
    tb = pd.DataFrame(tb); tb['rule_name'] = tb.rule.astype(str); tb = tb.drop_duplicates(['unit', 'rule_name', 'target'], keep='last')
    tb['rule_name'] = tb.rule_name.where(tb.rule_name.str.startswith('trim'), 'trim' + tb.rule_name)
    key = cases.rule_name.astype(str).str.cat([cases.unit.astype(str), cases.target.astype(str)], sep='|')
    tb['key'] = tb.rule_name + '|' + tb.unit.astype(str) + '|' + tb.target.astype(str); tbi = tb.set_index('key')
    hit = key.isin(tbi.index) & (cases.variant.astype(str) == 'base') & (cases.rule.astype(str) == 'trimmed'); r = tbi.loc[key[hit]]
    hit_all = np.asarray(hit, dtype=bool)
    cases['solver_status'] = cases.solver_status.astype(str)
    cases.loc[hit, 'solver_status'] = np.where(r.status.values == 0, 'optimal', 'timelimit')
    cases.loc[hit, 'C1'] = np.minimum(cases.loc[hit, 'C1'].values, r.cost.values)
    cases.loc[hit, 'C1_lb'] = np.where(r.status.values == 0, cases.loc[hit, 'C1'].values, r.dual_bound.values)
    print('trimmed-mean re-solve merged:', int(hit.sum()), 'cases;', int((r.status.values != 0).sum()), 'stopped at the time limit')
if board == 'helm':    # HELM trimmed-mean MILPs ran first with a 20 s limit and no recorded status: a case not covered by a long re-solve is 'unverified' (incumbent, optimality not established), no dual bound
    un = (cases.rule.astype(str) == 'trimmed') & (cases.rule_name.astype(str) != 'trim28') & ~cases.already_first.astype(bool) & ~np.asarray(hit_all, dtype=bool)    # trim28 (m=57: all but the middle) is the closed-form median, exact; a target already first costs 0
    cases['solver_status'] = cases.solver_status.astype(str); cases.loc[un, 'solver_status'] = 'unverified'; cases.loc[un, 'C1_lb'] = np.nan
    print('HELM trimmed cases without a long re-solve (unverified):', int(un.sum()))
for c in ('board', 'family', 'org', 'rule', 'rule_name', 'unit', 'effort_map', 'g_t', 'rival_set', 'spill', 'variant', 'solver_status'): cases[c] = cases[c].astype('category')
cases.to_parquet(os.path.join(out, f'cases_{board}.parquet'), index=False, compression='zstd')
pd.DataFrame(unsolved, columns=['board', 'rule', 'unit', 'target', 'status']).to_csv(os.path.join(out, f'unsolved_{board}.csv'), index=False)
print(board, len(cases), 'rows', cases.groupby(['rule_name', 'unit'], observed=True).size().shape[0], 'rule x unit', 'family clusters', len(set(fam)))
