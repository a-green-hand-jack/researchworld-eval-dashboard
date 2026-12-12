"""C8 board/rival/noise variants for score rules, per-case, in the schema of 90_build_cases.py (variant column).  python3 code/scripts/95_variants.py BOARD VARIANT OUTFILE.parquet [RULES(comma)]
variants: dedupe_latest | raw_scale (Open LLM board constructions), no_same_org (rivals of the target's own organisation/developer removed), noise_k1 | noise_k2 (threshold raised by k SE of the difference, code/src/noise.py)."""
import sys, os, json, time, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *; from families import *; from noise import noisy_tau
board, var, out = sys.argv[1:4]; P = DATA + '/openllm/contents.parquet'
rules = sys.argv[4].split(',') if len(sys.argv) > 4 else ['mean', 'meanz', 'min', 'pm0', 'pm-1'] + (['trim1', 'trim2'] if board == 'oll' else ['trim14', 'trim28'])
B = load_oll(P, dedupe='latest' if var == 'dedupe_latest' else 'best', scale='raw' if var == 'raw_scale' else 'floor') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0')
n, m = B.n, B.m; fam = oll_family(B) if board == 'oll' else helm_family(B); org = oll_org(B) if board == 'oll' else helm_org(B)
TOL = 1e-9; units = ['raw', 'sd', 'hr'] + (['fte'] if board == 'oll' and var in ('no_same_org', 'noise_k1', 'noise_k2') else [])
if board == 'oll':
    q = json.load(open(RES + '/oll_nq.json'))['tasks']; nq = np.array([q[t]['n_q'] for t in OLL_COLS], float); slope = np.array([q[t]['slope_norm_per_raw'] for t in OLL_COLS])
    A = B.meta[[c + ' Raw' for c in OLL_COLS]].values.astype(float); VAR = (slope[None] ** 2) * A * (1 - A) / nq[None]
    if var == 'raw_scale': VAR = (100.0 ** 2) * A * (1 - A) / nq[None]
else:
    NQ = B.meta['nq']; VAR = B.S * (1 - B.S) / NQ[None]
def org_tau(f):
    o = np.argsort(-f, kind='stable'); tau = np.empty(n)
    for p in range(n):
        for r in o:
            if org[r] != org[p]: tau[p] = f[r]; break
    return tau
rows = []; t_all = np.arange(n)
for unit in units:
    for rule in rules:
        t0 = time.time(); tau = None
        if var == 'no_same_org': tau = org_tau(rule_scores(B, rule))
        elif var.startswith('noise_k'): tau = noisy_tau(rule, B.S, VAR, int(var[-1]), scale=B.sigma)[0]
        c, d = solve_score_rule(B, rule, t_all, unit, tau_override=tau)
        W = unit_weights(B, unit, t_all)
        rows.append(pd.DataFrame(dict(board=board, target=t_all, model=B.models, family=fam, org=org, init_rank_board=t_all + 1, rule=rule, rule_name=rule, unit=unit, effort_map='linear', g_t={'fte': 'median'}.get(unit, 'NA'),
                                      cap_fte=np.inf, rival_set='other_org' if var == 'no_same_org' else 'all', spill='none', variant=var, feasible=np.isfinite(c), already_first=(c == 0), C1=c, C0=np.where(np.isfinite(c), (d > TOL).sum(1), np.nan),
                                      top_task_share=np.where(np.isfinite(c) & (c > 0), (W * np.nan_to_num(d)).max(1) / np.where(c > 0, c, np.nan), np.nan), in_rank_target_set=True, samp_weight=1.0, n_models=n, m_tasks=m, eps=0.0)))
        print(board, var, unit, rule, round(time.time() - t0, 1), 's', flush=True)
df = pd.concat(rows, ignore_index=True)
def pm(r):
    return 'mean' if r in ('mean',) else 'mean_z' if r == 'meanz' else r if r == 'min' else 'power_mean' if r.startswith('pm') else 'trimmed'
df['rule'] = df.rule_name.map(pm); df['rule_param'] = df.rule_name.map(lambda r: 1.0 if r in ('mean', 'meanz') else (-np.inf if r == 'min' else float(r[2:]) if r.startswith('pm') else int(r[4:]) / m))
df['init_rank_same_rule'] = np.nan
for c in ('board', 'family', 'org', 'rule', 'rule_name', 'unit', 'effort_map', 'g_t', 'rival_set', 'spill', 'variant'): df[c] = df[c].astype('category')
df.to_parquet(out, index=False, compression='zstd'); print('HUTIAN_WAKE: variants done', board, var)
