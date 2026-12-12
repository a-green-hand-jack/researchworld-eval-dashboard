"""Merge the C8 variant results into one per-case file in the schema of 90_build_cases.py: score rules (95_variants.py parquet files) and rank rules (81_robust_rank.py jsonl, Open LLM dedupe_latest / raw_scale).
python3 code/scripts/98_variant_cases.py BOARD VARIANT_DIR C8_DIR OUT.parquet"""
import sys, os, glob, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import unit_weights; from families import *; from targets import oll_targets
board, vdir, c8, out = sys.argv[1:5]; P = DATA + '/openllm/contents.parquet'; frames = []
for fn in sorted(glob.glob(os.path.join(vdir, f'cases_{board}_*.parquet'))):
    d = pd.read_parquet(fn)
    for c in ('board', 'family', 'org', 'rule', 'rule_name', 'unit', 'effort_map', 'g_t', 'rival_set', 'spill', 'variant'): d[c] = d[c].astype(str)
    if board == 'oll':
        tset = set(oll_targets(int(d.n_models.iloc[0])).tolist()); d['in_rank_target_set'] = d.target.isin(tset)
        sw = np.ones(int(d.n_models.iloc[0]))
        from targets import OLL_STRATA
        for lo, hi, k in OLL_STRATA:
            sel = [t for t in tset if lo - 1 <= t <= min(hi, len(sw)) - 1]
            for t in sel: sw[t] = (min(hi, len(sw)) - lo + 1) / len(sel)
        d['samp_weight'] = sw[d.target.values]
    frames.append(d); print(fn, len(d))
if board == 'oll':
    for var in ('dedupe_latest', 'raw_scale'):
        B = load_oll(P, dedupe='latest' if var == 'dedupe_latest' else 'best', scale='raw' if var == 'raw_scale' else 'floor'); n, m = B.n, B.m; fam = oll_family(B); org = oll_org(B)
        tset = set(oll_targets(n).tolist()); sw = np.ones(n)
        from targets import OLL_STRATA
        for lo, hi, k in OLL_STRATA:
            sel = [t for t in tset if lo - 1 <= t <= min(hi, n) - 1]
            for t in sel: sw[t] = (min(hi, n) - lo + 1) / len(sel)
        recs = {}
        for fn in sorted(glob.glob(os.path.join(c8, f'rank_{var}_*of*.jsonl'))):
            for r in map(json.loads, open(fn)): recs[(r['rule'], r['unit'], r['target'])] = r
        for (rule, unit), g in pd.DataFrame([(k[0], k[1], k[2]) for k in recs], columns=['rule', 'unit', 't']).groupby(['rule', 'unit']):
            ts = np.sort(g.t.values); rr = [recs[(rule, unit, t)] for t in ts]; c = np.array([np.inf if r['cost'] is None else r['cost'] for r in rr]); dl = np.array([[0.0 if x is None else x for x in r['delta']] for r in rr])
            W = unit_weights(B, unit, ts); C0 = np.where(np.isfinite(c), (dl > 1e-9).sum(1), np.nan); tops = np.where(np.isfinite(c) & (c > 0), (W * dl).max(1) / np.where(c > 0, c, np.nan), np.nan)
            frames.append(pd.DataFrame(dict(board=board, target=ts, model=[B.models[t] for t in ts], family=fam[ts], org=org[ts], init_rank_board=ts + 1, init_rank_same_rule=np.nan, rule='rank_' + rule, rule_name=rule, rule_param=np.nan,
                                            unit=unit, effort_map='linear', g_t='NA', cap_fte=np.inf, rival_set='all', spill='none', variant=var, feasible=np.isfinite(c), already_first=(c == 0), C1=c, C0=C0, top_task_share=tops,
                                            in_rank_target_set=True, samp_weight=sw[ts], n_models=n, m_tasks=m, eps=0.0)))
            print(var, rule, unit, len(ts))
D = pd.concat(frames, ignore_index=True); D.to_parquet(out, index=False, compression='zstd'); print('rows', len(D), D.groupby(['variant', 'rule_name']).size().shape[0], 'variant x rule')
