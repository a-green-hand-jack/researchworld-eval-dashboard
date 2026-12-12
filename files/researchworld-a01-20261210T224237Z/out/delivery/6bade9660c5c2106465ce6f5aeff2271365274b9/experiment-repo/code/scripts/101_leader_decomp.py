"""Leader decomposition: is a rule cheaper because its leader is weaker or because its cost structure is cheaper?
For every target p (board index >= 1) and rule f in the spine (mean, min, median = trim (m-1)//2, pm0 geometric, pm-1 harmonic), per unit, linear map, ceilings-only caps:
  C_beat   = cost to beat the f-leader (the standard cost-to-first under f; tau_f = max over rivals of f)
  C_match  = cost to match the *mean-leader* (board index 0) under f: threshold tau = f(mean-leader)   (0 if p already has f >= tau)
  C_mean   = cost-to-first under the mean (the reference)
  leader_f = index of the f-leader among rivals (binding rival), same_leader = (leader_f == mean-leader)
  top_share = share of the optimal effort on the largest task (in the unit), n_touched = number of tasks with positive gain (C0)
Summaries: weighted-by-1 median over targets of C_match/C_mean and C_beat/C_match (finite and positive), share of targets with a different binding rival.
Open LLM (m=6): all 4496 targets.  HELM: spine without the median (MILP) unless 'withmedian' is given.
python3 code/scripts/101_leader_decomp.py BOARD OUTDIR"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *
board, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0'); n, m = B.n, B.m
tg = np.arange(1, n)
med = f'trim{(m - 1) // 2}'
rules = ['mean', 'min', 'pm0', 'pm-1'] + ([med] if board == 'oll' or 'withmedian' in sys.argv else [])
units = ['raw', 'sd', 'hr'] + (['fte', 'fte75', 'fte90'] if board == 'oll' else [])
rows = []
for rule in rules:
    f = rule_scores(B, rule)
    # binding rival of every target: argmax of f over the others
    o = np.argsort(-f, kind='stable'); lead1, lead2 = o[0], o[1]
    leader = np.where(tg == lead1, lead2, lead1); tau_own = f[leader]
    tau_mean_leader = np.full(len(tg), f[0]); tau_mean_leader = np.where(tg == 0, f[1], tau_mean_leader)   # board index 0 = mean leader
    for unit in units:
        W = unit_weights(B, unit, tg)
        c_beat, d = solve_score_rule(B, rule, tg, unit)
        tau_vec = np.zeros(n); tau_vec[tg] = tau_mean_leader
        c_match, _ = solve_score_rule(B, rule, tg, unit, tau_override=tau_vec)
        eff = d * W; top = np.where(c_beat > 0, eff.max(1) / np.maximum(eff.sum(1), 1e-300), np.nan)
        rows.append(pd.DataFrame(dict(board=board, target=tg, rule_name=rule, unit=unit, leader_f=leader, leader_mean=0, same_leader=(leader == 0),
                                      tau_f=tau_own, f_target=f[tg], C_beat=c_beat, C_match=c_match, top_share=top, C0=(d > 1e-12).sum(1))))
    print(board, rule, flush=True)
A = pd.concat(rows, ignore_index=True)
# reference: cost-to-first under the mean
ref = A[A.rule_name == 'mean'].set_index(['target', 'unit']).C_beat.rename('C_mean')
A = A.join(ref, on=['target', 'unit']); A.to_parquet(f'{out}/leader_decomp_{board}.parquet', index=False)
S = []
for (rule, unit), g in A.groupby(['rule_name', 'unit']):
    ok = np.isfinite(g.C_beat) & np.isfinite(g.C_match) & np.isfinite(g.C_mean) & (g.C_beat > 0) & (g.C_match > 0) & (g.C_mean > 0)
    h = g[ok]
    S.append(dict(board=board, rule_name=rule, unit=unit, n=len(g), n_used=len(h), share_same_binding_rival=g.same_leader.mean(),
                  median_ratio_beat_vs_mean=np.median(h.C_beat / h.C_mean) if len(h) else np.nan,
                  median_ratio_match_vs_mean=np.median(h.C_match / h.C_mean) if len(h) else np.nan,
                  median_ratio_beat_vs_match=np.median(h.C_beat / h.C_match) if len(h) else np.nan,
                  share_match_cheaper_than_mean=(h.C_match < h.C_mean).mean() if len(h) else np.nan,
                  median_top_share=g.top_share.median(), median_C0=g.C0.median(), median_tau_f=g.tau_f.median()))
pd.DataFrame(S).to_csv(f'{out}/leader_decomp_summary_{board}.csv', index=False); print(pd.DataFrame(S).round(3).to_string())
