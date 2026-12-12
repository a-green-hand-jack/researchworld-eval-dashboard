"""Contender stratum as a decided cell, and the H-b breadth verdicts (outline r12).
(1) Paired ratio C1(rule)/C1(mean), weighted median, family-cluster bootstrap, margin [0.8, 1.25], in pooled top-rank strata: Open LLM ranks 2-50 (49 targets), HELM ranks 2-20 (19 targets, 14 families: descriptive),
    2-30 and 2-40 (smallest pooled strata with >= 20 families).  Rank = initial rank under the board's own rule.  Every variant of the robustness matrix (noise k = 1, 2, raw scale, same-organisation rivals, saturating map) where the rule exists.
(2) H-b: paired difference of breadth dC0 = C0(rule) - C0(mean) on targets with finite positive C1 under both; estimand median dC0 and share higher - share lower, family-cluster CI; verdict higher / lower / tie / undecided
    (higher: CI of the median above +0.5 task and share diff > 0.25; lower symmetric; tie: CI inside +-0.5 or |share diff| <= 0.25; else undecided).
python3 code/scripts/106_contender.py BOARD CASES.parquet VARIANTS.parquet OUTDIR [B=2000]"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from verdict import *
board, cf, vf, out = sys.argv[1:5]; NB = int(sys.argv[5]) if len(sys.argv) > 5 else 2000; os.makedirs(out, exist_ok=True); rng = np.random.default_rng(106)
cat = ('rule_name', 'unit', 'effort_map', 'g_t', 'family', 'org', 'variant')
D = pd.read_parquet(cf); V = pd.read_parquet(vf)
for X in (D, V):
    for c in cat: X[c] = X[c].astype(str)
A = pd.concat([D, V], ignore_index=True); A['cap_fte'] = A.cap_fte.fillna(np.inf); A = A[np.isinf(A.cap_fte)]
MED = 'trim2' if board == 'oll' else 'trim28'; UNITS = ['raw', 'sd', 'hr'] + (['fte', 'fte75', 'fte90'] if board == 'oll' else [])
RULES = ['min', MED, 'pm0', 'pm-1', 'wincount', 'borda', 'copeland']; RANK = ('wincount', 'borda', 'copeland')
STRATA = [('2-50', 2, 50)] if board == 'oll' else [('2-20', 2, 20), ('2-30', 2, 30), ('2-40', 2, 40)]
def sub(rule, unit, variant='base', emap='linear', lo=None, hi=None):
    X = A[(A.rule_name == rule) & (A.unit == unit) & (A.variant == variant) & (A.effort_map == emap)]
    if lo is not None: X = X[X.init_rank_board.between(lo, hi)]
    return X.set_index('target') if len(X) else None

def hb(R, ref, strat, lo, hi):
    """paired breadth difference; returns dict or None"""
    tg = R.index.intersection(ref.index); tg = tg[tg >= 1]
    if strat: tg = tg[R.loc[tg, 'in_rank_target_set'].values & ref.loc[tg, 'in_rank_target_set'].values]
    r, f = R.loc[tg], ref.loc[tg]; ok = np.isfinite(r.C1.values) & (r.C1.values > 0) & np.isfinite(f.C1.values) & (f.C1.values > 0) & np.isfinite(r.C0.values) & np.isfinite(f.C0.values)
    if ok.sum() < 3: return None
    d = (r.C0.values - f.C0.values)[ok].astype(float); w = (r.samp_weight.values if strat else np.ones(len(tg)))[ok]; fam = r.family.values[ok]
    est, l, h, F = wmedian_boot(d, w, fam, NB, rng)
    sg = np.sign(d); u, code = np.unique(fam, return_inverse=True); F2 = len(u)
    sd_ = np.bincount(code, w * sg, F2); nn = np.bincount(code, w, F2); K = rng.multinomial(F2, np.full(F2, 1.0 / F2), size=NB)
    sdiff = sd_.sum() / nn.sum(); bs = (K @ sd_) / np.maximum(K @ nn, 1e-12); sl, sh = np.percentile(bs, [2.5, 97.5])
    up = float(w[sg > 0].sum() / w.sum()); dn = float(w[sg < 0].sum() / w.sum())
    if l > 0.5 and sdiff > 0.25: v = 'higher'
    elif h < -0.5 and sdiff < -0.25: v = 'lower'
    elif (l >= -0.5 and h <= 0.5) or abs(sdiff) <= 0.25: v = 'tie'
    else: v = 'undecided'
    if F < MINCL: v += ' (descriptive: <20 clusters)'
    return dict(n_covered=int(ok.sum()), median_dC0=est, ci_lo=l, ci_hi=h, share_higher=up, share_lower=dn, share_diff=sdiff, share_diff_lo=sl, share_diff_hi=sh, n_clusters=F, verdict=v,
                median_C0_rule=float(np.median(r.C0.values[ok])), median_C0_mean=float(np.median(f.C0.values[ok])))

C3, HB = [], []
vars_ = [('base', 'linear')] + [(v, 'linear') for v in ('no_same_org', 'dedupe_latest', 'raw_scale', 'noise_k1', 'noise_k2')] + [('base', 'saturating')]
for rule in RULES:
    strat = rule in RANK
    for unit in UNITS:
        # (1) contender strata, all variants
        for sname, lo, hi in STRATA:
            for var, emap in vars_:
                if emap == 'saturating' and not unit.startswith('fte'): continue
                R = sub(rule, unit, var, emap, lo, hi); ref = sub('mean', unit, var, emap, lo, hi)
                if R is None or ref is None: continue
                p = paired(R, ref, NB, rng, stratified=strat)
                if p is None: continue
                C3.append(dict(board=board, population=f'ranks {sname}', rank_lo=lo, rank_hi=hi, rule=rule, unit=unit, variant=var if emap == 'linear' else 'saturating_map', effort_map=emap, target_set='stratified' if strat else 'census', B=NB, **p))
        # (2) H-b: all models and contender strata, base variant only (FTE units: linear map)
        for sname, lo, hi in [('all', None, None)] + STRATA:
            R = sub(rule, unit, 'base', 'linear', lo, hi); ref = sub('mean', unit, 'base', 'linear', lo, hi)
            if R is None or ref is None: continue
            p = hb(R, ref, strat, lo, hi)
            if p is None: continue
            HB.append(dict(board=board, population='all models' if sname == 'all' else f'ranks {sname}', rule=rule, unit=unit, target_set='stratified' if strat else 'census', B=NB, **p))
    print(board, rule, 'done', flush=True)
pd.DataFrame(C3).to_csv(f'{out}/contender_{board}.csv', index=False); pd.DataFrame(HB).to_csv(f'{out}/H_b_paired_{board}.csv', index=False)
print('done', board, len(C3), len(HB))
