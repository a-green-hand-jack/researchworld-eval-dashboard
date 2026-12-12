"""Headline filter, per rule against the mean (reference):
 (i)   verdict (margin [0.8, 1.25], family-cluster bootstrap, paired median ratio of C1) identical in raw, sd and hr units and not 'undecided';
 (ii)  not reversed in FTE (Open LLM; fte, fte75, fte90 = g_t median / p75 / p90): reversal = the opposite of the calibration-free class ('lower' vs 'higher'); 'equivalent' in FTE is a tie;
 (iii) not reversed in reachable share at the per-task caps c = 3 and c = 10 FTE (fte unit, linear): the rule is 'cheaper' (verdict lower) yet reaches significantly fewer targets than the mean (95 % family-cluster CI of the
       share difference below 0), or the converse for 'higher'.
Also written: on the targets reachable under both rules at the cap (common set, coverage printed): ratio of capped costs and verdict; and the uncapped all-finite-under-both set (= verdict table).
HELM: (i) only, plus the k = 1, 2 SE noise row if a variants parquet is given (verdict with the threshold raised by k SE).
python3 code/scripts/102_filter.py BOARD CASES.parquet VARIANTS.parquet|none OUTFILE.csv [B=2000]"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from verdict import *
board, cf, vf, out = sys.argv[1:5]; NB = int(sys.argv[5]) if len(sys.argv) > 5 else 2000; rng = np.random.default_rng(102)
D = pd.read_parquet(cf)
for c in ('rule_name', 'unit', 'effort_map', 'variant', 'family', 'org'): D[c] = D[c].astype(str)
D['cap_fte'] = D.cap_fte.fillna(np.inf); D = D[(D.variant == 'base') & (D.effort_map == 'linear') & (D.target >= 1)]
RANK = ('borda', 'wincount', 'copeland')
def slice_(rule, unit, cap):
    g = D[(D.rule_name == rule) & (D.unit == unit) & (D.cap_fte == cap)].set_index('target')
    return g
def tset(R, ref, rule):
    if rule in RANK: return R.index[R.in_rank_target_set.values].intersection(ref.index[ref.in_rank_target_set.values])
    return R.index.intersection(ref.index)
def wshare_diff_ci(a, b, w, fam):
    """weighted share of a minus share of b (indicators), 95 % CI by family-cluster bootstrap."""
    d = a.astype(float) - b.astype(float); u, code = np.unique(fam, return_inverse=True); F = len(u)
    est = (d * w).sum() / w.sum(); bs = np.empty(NB)
    for s in range(0, NB, 250):
        k = min(250, NB - s); K = rng.multinomial(F, np.full(F, 1.0 / F), size=k); W = K[:, code] * w[None, :]; bs[s:s + k] = (W * d[None, :]).sum(1) / W.sum(1)
    return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5)
def cmp(rule, unit, cap, common_cap=False):
    R, ref = slice_(rule, unit, cap), slice_('mean', unit, cap)
    if len(R) == 0 or len(ref) == 0: return None
    tg = np.array(sorted(tset(R, ref, rule)));
    if len(tg) == 0: return None
    cr, cm = R.loc[tg, 'C1'].values.astype(float), ref.loc[tg, 'C1'].values.astype(float)
    wt = R.loc[tg, 'samp_weight'].values if rule in RANK else np.ones(len(tg)); fam = R.loc[tg, 'family'].values
    ok = np.isfinite(cr) & np.isfinite(cm) & (cr > 0) & (cm > 0)
    rec = dict(n_targets=len(tg), n_common=int(ok.sum()), coverage=float(wt[ok].sum() / wt.sum()), reach_rule=float(wt[np.isfinite(cr)].sum() / wt.sum()), reach_ref=float(wt[np.isfinite(cm)].sum() / wt.sum()))
    d, l, h = wshare_diff_ci(np.isfinite(cr), np.isfinite(cm), wt, fam); rec.update(reach_diff=d, reach_diff_lo=l, reach_diff_hi=h)
    if ok.sum() >= 3:
        est, lo, hi, F = wmedian_boot(cr[ok] / cm[ok], wt[ok], fam[ok], NB, rng); rec.update(ratio=est, lo=lo, hi=hi, n_clusters=F, verdict=verdict(lo, hi, F))
    else: rec.update(verdict='undecided')
    return rec
V = pd.read_parquet(vf) if vf != 'none' and os.path.exists(vf) else None
if V is not None:
    for c in ('rule_name', 'unit', 'effort_map', 'variant', 'family', 'org'): V[c] = V[c].astype(str)
    V['cap_fte'] = V.cap_fte.fillna(np.inf); V = V[(V.effort_map == 'linear') & (V.target >= 1)]
rules = sorted(set(D.rule_name) - {'mean'}); rows = []; BASEU = ['raw', 'sd', 'hr']; FTEU = ['fte', 'fte75', 'fte90'] if board == 'oll' else []
for rule in rules:
    r = dict(board=board, rule=rule, target_set='stratified' if rule in RANK else 'census'); cls = {}
    for u in BASEU + FTEU:
        c = cmp(rule, u, np.inf)
        if c is None: continue
        cls[u] = c['verdict']; r.update({f'verdict_{u}': c['verdict'], f'ratio_{u}': c.get('ratio', np.nan), f'lo_{u}': c.get('lo', np.nan), f'hi_{u}': c.get('hi', np.nan), f'coverage_{u}': c['coverage'], f'reach_rule_{u}': c['reach_rule'], f'reach_ref_{u}': c['reach_ref']})
    base = [cls.get(u) for u in BASEU]
    r['pass_i'] = len(set(base)) == 1 and base[0] not in (None, 'undecided')
    ref_class = base[0] if r['pass_i'] else None
    fte = [cls.get(u) for u in FTEU if u in cls]
    opp = {'lower': 'higher', 'higher': 'lower'}
    r['pass_ii'] = (not any(v == opp.get(ref_class) for v in fte)) if (fte and ref_class) else (None if not fte else False)
    r['fte_tie'] = bool(fte) and any(v == 'equivalent' for v in fte) and ref_class in ('lower', 'higher')
    pass3 = []
    for cap in (3.0, 10.0) if board == 'oll' else ():
        c = cmp(rule, 'fte', cap)
        if c is None: pass3.append(None); continue
        r.update({f'cap{int(cap)}_{k}': v for k, v in c.items()})
        rev = (ref_class == 'lower' and c['reach_diff_hi'] < 0) or (ref_class == 'higher' and c['reach_diff_lo'] > 0)
        pass3.append(not rev)
    for cap in (3.0, 10.0) if board == 'oll' else ():     # same comparison at the p75 / p90 per-task caps: reported, not part of the filter
        for u in ('fte75', 'fte90'):
            c = cmp(rule, u, cap)
            if c is not None: r.update({f'cap{int(cap)}_{u}_{k}': v for k, v in c.items() if k in ('coverage', 'reach_rule', 'reach_ref', 'reach_diff', 'reach_diff_lo', 'reach_diff_hi')})
    r['pass_iii'] = None if not pass3 or any(p is None for p in pass3) else all(pass3)
    if V is not None:
        for k in (1, 2):
            for u in BASEU:
                Rv = V[(V.variant == f'noise_k{k}') & (V.rule_name == rule) & (V.unit == u)].set_index('target'); Mv = V[(V.variant == f'noise_k{k}') & (V.rule_name == 'mean') & (V.unit == u)].set_index('target')
                if len(Rv) == 0 or len(Mv) == 0: continue
                p = paired(Rv.assign(in_rank_target_set=False), Mv.assign(in_rank_target_set=False), NB, rng)
                if p: r.update({f'noise_k{k}_{u}_verdict': p['verdict'], f'noise_k{k}_{u}_ratio': p.get('ratio', np.nan), f'noise_k{k}_{u}_reach_rule': p['reach_rule'], f'noise_k{k}_{u}_reach_ref': p['reach_ref']})
    nk1 = [r.get(f'noise_k1_{u}_verdict') for u in BASEU]
    r['pass_noise_k1'] = (None if not any(nk1) else all(v == ref_class for v in nk1 if v))
    allp = [r['pass_i'], r['pass_ii'], r['pass_iii']] + ([r['pass_noise_k1']] if board == 'helm' else [])
    r['noise_tested'] = r['pass_noise_k1'] is not None                      # score rules only: the noise variants of the rank rules were not run
    r['headline'] = bool(all(p is True or (p is None and board == 'helm' and i in (1, 2, 3)) for i, p in enumerate(allp)))    # a filter step that could not be run is None, not a pass: see the *_tested columns
    rows.append(r); print(board, rule, 'headline' if r['headline'] else 'filtered', base, fte, flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
