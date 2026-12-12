"""Headline set H-a..H-d and the robustness matrix.
H-a: top-10 contenders (initial rank 2..11 under the board's own rule): finite share, median/IQR C1 and C0 per rule x unit, and reachable share under per-task caps.
H-b: breadth C0 (median, cluster-bootstrap CI) for mean / median / min.   H-c: verdicts median and Borda vs mean (from the matrix).   H-d: reachable share under the uniform cap, mean vs median.
Robustness matrix: verdict per (claim = rule vs mean, unit) x variant (linear/saturating map, g_t median/p75/p90/equal(=raw), rivals without own organisation, dedupe latest, raw scale, noise k=1,2), labels holds / map-dependent / g_t-artifact / calibration-dependent / noise-fragile.
python3 code/scripts/97_headline.py BOARD CASES.parquet VARIANTS.parquet|none OUTDIR [B=2000]"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from verdict import *
board, cf, vf, out = sys.argv[1:5]; NB = int(sys.argv[5]) if len(sys.argv) > 5 else 2000; os.makedirs(out, exist_ok=True); rng = np.random.default_rng(97)
cat = ('rule_name', 'unit', 'effort_map', 'g_t', 'family', 'org', 'variant')
D = pd.read_parquet(cf); V = pd.read_parquet(vf) if vf != 'none' and os.path.exists(vf) else None
for X in [D] + ([V] if V is not None else []):
    for c in cat: X[c] = X[c].astype(str)
A = pd.concat([D] + ([V] if V is not None else []), ignore_index=True); A['cap_fte'] = A.cap_fte.fillna(np.inf)
unc = A[np.isinf(A.cap_fte)]
MED = 'trim2' if board == 'oll' else 'trim28'; BASEU = ['raw', 'sd', 'hr']; FTEU = ['fte', 'fte75', 'fte90'] if board == 'oll' else []
def sub(rule, unit, variant='base', emap='linear', cap=np.inf):
    X = A[(A.rule_name == rule) & (A.unit == unit) & (A.variant == variant) & (A.effort_map == emap) & (A.cap_fte == cap)]
    return X.set_index('target') if len(X) else None
# ---- H-a
rows = []
t10 = unc[(unc.variant == 'base') & (unc.effort_map == 'linear') & unc.init_rank_board.between(2, 11)]
for (rule, unit), g in t10.groupby(['rule_name', 'unit']):
    c = g.C1.values; fin = c[np.isfinite(c)]; rows.append(dict(board=board, rule=rule, unit=unit, n_targets=len(g), finite_share=float(np.isfinite(c).mean()), C1_median=float(np.median(fin)) if len(fin) else np.nan, C1_q25=float(np.quantile(fin, .25)) if len(fin) else np.nan,
                                                              C1_q75=float(np.quantile(fin, .75)) if len(fin) else np.nan, C0_median=float(np.nanmedian(g.C0)) if np.isfinite(g.C0).any() else np.nan, targets='initial rank 2-11 under the board rule', cap='none'))
capd = A[(A.variant == 'base') & (A.effort_map == 'linear') & np.isfinite(A.cap_fte) & A.init_rank_board.between(2, 11)]
for (rule, unit, cap), g in capd.groupby(['rule_name', 'unit', 'cap_fte']):
    rows.append(dict(board=board, rule=rule, unit=unit, n_targets=len(g), finite_share=float(g.feasible.mean()), C1_median=float(np.median(g.C1[np.isfinite(g.C1)])) if g.feasible.any() else np.nan, targets='initial rank 2-11 under the board rule', cap=f'{cap:g} FTE per task'))
pd.DataFrame(rows).to_csv(f'{out}/H_a_top10_{board}.csv', index=False)
# ---- H-b breadth
rows = []
for unit in BASEU + FTEU:
    for rule in ('mean', MED, 'min'):
        X = sub(rule, unit)
        if X is None: continue
        X = X[(X.index >= 1) & np.isfinite(X.C1) & (X.C1 > 0)]
        est, lo, hi, F = wmedian_boot(X.C0.values.astype(float), np.ones(len(X)), X.family.values, NB, rng)
        rows.append(dict(board=board, unit=unit, rule=rule, n_targets=len(X), C0_median=est, lo=lo, hi=hi, n_clusters=F, B=NB, C0_mean=float(X.C0.mean()), share_C0_le_2=float((X.C0 <= 2).mean()), targets='all targets with finite positive cost'))
pd.DataFrame(rows).to_csv(f'{out}/H_b_breadth_{board}.csv', index=False)
# ---- robustness matrix
claims = [(MED, False)] + [(r, True) for r in ('borda',)] + [('min', False), ('wincount', True)]
VARS = [('base', 'linear', 'base_linear')]
cells = []
def add(claim, strat, unit, variant, emap, name, ref_variant=None):
    R = sub(claim, unit, variant, emap); ref = sub('mean', unit, variant, emap)
    if R is None or ref is None: return
    p = paired(R, ref, NB, rng, stratified=strat)
    if p is None: return
    X = R[(R.index >= 1) & np.isfinite(R.C1) & (R.C1 > 0)]; sh = float((X.top_task_share > 0.5).mean()) if len(X) else np.nan
    cells.append(dict(board=board, claim=f'{claim} vs mean', rule=claim, unit=unit, variant=name, effort_map=emap, target_set='stratified' if strat else 'census', B=NB, top_task_gt50=sh, **p))
for claim, strat in claims:
    for unit in BASEU + FTEU:
        add(claim, strat, unit, 'base', 'linear', 'base_linear')
        if unit in FTEU: add(claim, strat, unit, 'base', 'saturating', 'saturating_map')
        for var in ('no_same_org', 'dedupe_latest', 'raw_scale', 'noise_k1', 'noise_k2'):
            add(claim, strat, unit, var, 'linear', var)
M = pd.DataFrame(cells); M.to_csv(f'{out}/robustness_matrix_{board}.csv', index=False)
# labels: per claim
lab = []
for claim, g in M.groupby('claim'):
    labels = []; det = {}
    base = g[g.variant == 'base_linear'].set_index('unit').verdict
    sat = g[g.variant == 'saturating_map'].set_index('unit').verdict
    if len(sat) and any(sat.get(u) != base.get(u) for u in sat.index): labels.append('map-dependent'); det['map'] = {u: (base.get(u), sat.get(u)) for u in sat.index}
    cf_ = [base.get(u) for u in BASEU if u in base.index]; fte_ = [base.get(u) for u in FTEU if u in base.index]
    if fte_ and cf_ and len(set(cf_)) == 1 and any(v != cf_[0] for v in fte_): labels.append('calibration-dependent (calibration-free verdict differs in FTE)'); det['calib'] = dict(cf=cf_, fte=fte_)
    elif cf_ and len(set(cf_)) > 1: labels.append('unit-dependent'); det['units'] = dict(base.items())
    if len(set(fte_)) > 1: labels.append('g_t-dependent (median / p75 / p90 FTE verdicts differ)'); det['gt'] = dict(zip(FTEU, fte_))
    heavy = g[(g.variant == 'base_linear') & (g.top_task_gt50 > 0.5) & g.unit.isin(FTEU)]  # only calibrated units: a single-task optimum in raw/sd/hr is a property of the rule, not of g_t
    if len(heavy): labels.append('g_t-artifact (one task takes >50 % of the optimal effort for most targets)'); det['heavy_units'] = heavy.unit.tolist()
    if 'raw' in base.index and fte_ and any(base.get(u) != base.get('raw') for u in FTEU if u in base.index) and not any('calibration-dependent' in l for l in labels): det['equal_gt_differs'] = True
    nz = g[g.variant.isin(['noise_k1', 'noise_k2'])]
    if len(nz) and any(r.verdict != base.get(r.unit) for r in nz.itertuples()): labels.append('noise-fragile'); det['noise'] = [(r.unit, r.variant, base.get(r.unit), r.verdict) for r in nz.itertuples() if r.verdict != base.get(r.unit)]
    oth = g[g.variant.isin(['no_same_org', 'dedupe_latest', 'raw_scale'])]
    if len(oth) and any(r.verdict != base.get(r.unit) for r in oth.itertuples()): labels.append('build/rival-dependent'); det['build'] = [(r.unit, r.variant, base.get(r.unit), r.verdict) for r in oth.itertuples() if r.verdict != base.get(r.unit)]
    lab.append(dict(board=board, claim=claim, label='; '.join(labels) if labels else 'holds', variants_run=','.join(sorted(g.variant.unique())), detail=str(det)))
pd.DataFrame(lab).to_csv(f'{out}/robustness_labels_{board}.csv', index=False)
print('done', board, len(M), 'cells'); print(pd.DataFrame(lab)[['claim', 'label']].to_string())
