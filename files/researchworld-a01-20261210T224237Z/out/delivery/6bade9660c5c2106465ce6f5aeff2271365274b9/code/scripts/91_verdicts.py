"""C3 verdicts: paired ratio C1(rule)/C1(reference rule `mean`) on targets finite and positive under both, estimand = (weighted) median,
95 % cluster-bootstrap CI (clusters = families; B draws), equivalence margin [0.8, 1.25], strata need >= 20 clusters else descriptive.
Also: reach-within-budget curves, reachable share under per-task FTE caps, log C1 ~ log initial rank slopes (cluster bootstrap), cheapest-10 Jaccard overlap.
python3 code/scripts/91_verdicts.py BOARD CASESDIR OUTDIR [B=2000]"""
import sys, os, numpy as np, pandas as pd
board, cdir, out = sys.argv[1:4]; NB = int(sys.argv[4]) if len(sys.argv) > 4 else 2000; os.makedirs(out, exist_ok=True)
D = pd.read_parquet(os.path.join(cdir, f'cases_{board}.parquet'))
for c in ('rule_name', 'unit', 'effort_map', 'g_t', 'family', 'org', 'variant'): D[c] = D[c].astype(str)
D = D[(D.variant == 'base') & (D.effort_map == 'linear')]
n = int(D.n_models.iloc[0]); LO, HI = 0.8, 1.25; MINCL = 20
rng = np.random.default_rng(2026)
STRATA = [(1, 1), (2, 10), (11, 50), (51, 200), (201, 1000), (1001, 2500), (2501, 5000)] if board == 'oll' else [(1, 1), (2, 5), (6, 20), (21, 79)]
meta = dict(board=board, n_models=n, m_tasks=int(D.m_tasks.iloc[0]), B=NB, ref_rule='mean', margin=f'[{LO},{HI}]', cluster='family (' + ('base-model lineage root' if board == 'oll' else 'model series') + ')')

def wmedian_boot(r, w, fam, B):
    """weighted median of r and its cluster-bootstrap distribution (clusters resampled with replacement, F draws each)."""
    o = np.argsort(r, kind='stable'); r, w, fam = r[o], w[o], fam[o]
    cs = np.cumsum(w); est = r[np.searchsorted(cs, 0.5 * cs[-1])]
    u, code = np.unique(fam, return_inverse=True); F = len(u); bs = np.empty(B)
    for s in range(0, B, 250):
        b = min(250, B - s); K = rng.multinomial(F, np.full(F, 1.0 / F), size=b)
        W = K[:, code] * w[None, :]; c = np.cumsum(W, 1); idx = (c >= 0.5 * c[:, -1:]).argmax(1); bs[s:s + b] = r[idx]
    return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5), F

def verdict(lo, hi, F):
    if F < MINCL: return 'undecided'
    return 'lower' if hi < LO else 'higher' if lo > HI else 'equivalent' if (lo >= LO and hi <= HI) else 'undecided'

rows = []
units = sorted(D.unit.unique())
for unit in units:
    U = D[(D.unit == unit) & ((D.cap_fte.isna()) | np.isinf(D.cap_fte))]
    ref = U[U.rule_name == 'mean'].set_index('target')
    if len(ref) == 0: continue
    for rule in sorted(U.rule_name.unique()):
        if rule == 'mean': continue
        R = U[U.rule_name == rule].set_index('target')
        for sname in ('census', 'stratified'):
            if sname == 'census':
                if board == 'oll' and rule in ('borda', 'wincount', 'copeland'): continue
                tg = R.index.intersection(ref.index)
            else:
                if board == 'helm': continue
                tg = R.index[R.in_rank_target_set.values].intersection(ref.index[ref.in_rank_target_set.values])
            tg = np.array([t for t in tg if t >= 1]); 
            if len(tg) == 0: continue
            if sname == 'census' and board == 'oll' and len(tg) < n - 1: continue          # incomplete rule (still running)
            if sname == 'census' and board == 'helm' and len(tg) < n - 1: continue
            cr, cf = R.loc[tg, 'C1'].values, ref.loc[tg, 'C1'].values; wt = R.loc[tg, 'samp_weight'].values if sname == 'stratified' else np.ones(len(tg))
            fam, org = R.loc[tg, 'family'].values, R.loc[tg, 'org'].values; rank = tg + 1
            for lab, (a, b) in [('all', (2, n))] + [(f'{a}-{b}', (a, b)) for a, b in STRATA if a > 1]:
                s = (rank >= a) & (rank <= b)
                if s.sum() == 0: continue
                ok = s & np.isfinite(cr) & np.isfinite(cf) & (cr > 0) & (cf > 0)
                rec = dict(board=board, target_set=sname, unit=unit, rule=rule, stratum=lab, n_targets=int(s.sum()), n_covered=int(ok.sum()), share_covered=float(wt[ok].sum() / wt[s].sum()),
                           reach_rule=float(wt[s & (np.isfinite(cr))].sum() / wt[s].sum()), reach_ref=float(wt[s & np.isfinite(cf)].sum() / wt[s].sum()),
                           median_C1_rule=float(np.median(cr[s & np.isfinite(cr)])) if (s & np.isfinite(cr)).any() else np.nan, median_C1_ref=float(np.median(cf[s & np.isfinite(cf)])) if (s & np.isfinite(cf)).any() else np.nan,
                           B=NB, cluster_unit='family')
                if ok.sum() >= 3:
                    est, lo, hi, F = wmedian_boot(cr[ok] / cf[ok], wt[ok], fam[ok], NB)
                    rec.update(ratio_median=est, ci_lo=lo, ci_hi=hi, n_clusters=F, verdict=verdict(lo, hi, F), descriptive_only=F < MINCL)
                    if lab == 'all':
                        e2, l2, h2, F2 = wmedian_boot(cr[ok] / cf[ok], wt[ok], org[ok], NB); rec.update(ci_lo_org=l2, ci_hi_org=h2, n_clusters_org=F2, verdict_org=verdict(l2, h2, F2))
                else: rec.update(verdict='undecided', descriptive_only=True)
                rows.append(rec)
    print(board, unit, 'verdicts done', flush=True)
V = pd.DataFrame(rows); V.to_csv(os.path.join(out, f'verdicts_{board}.csv'), index=False)

# ---- reach-within-budget curves (share of targets with C1 <= b; infinite costs censored, already-first counted as 0) and capped reach (FTE)
rc = []
for (sname, unit, rule), g in D[(D.cap_fte.isna()) | np.isinf(D.cap_fte)].groupby(['rank_set' if False else 'unit', 'unit', 'rule_name']) if False else []: pass
sets = [('census', D.target >= 1)] + ([('stratified', D.in_rank_target_set & (D.target >= 1))] if board == 'oll' else [])
for sname, mask in sets:
    for (unit, rule), g in D[mask & ((D.cap_fte.isna()) | np.isinf(D.cap_fte))].groupby(['unit', 'rule_name']):
        if sname == 'census' and board == 'oll' and rule in ('borda', 'wincount', 'copeland'): continue
        if len(g) < (n - 1 if sname == 'census' else 500) and rule != 'copeland': continue
        c = g.C1.values; w = g.samp_weight.values if sname == 'stratified' else np.ones(len(g)); fin = c[np.isfinite(c)]
        if len(fin) == 0: continue
        pos = fin[fin > 0]; grid = np.unique(np.concatenate([[0.0], np.geomspace(max(pos.min(), 1e-6), pos.max(), 60)])) if len(pos) else np.array([0.0])
        for b in grid: rc.append(dict(board=board, target_set=sname, unit=unit, rule=rule, budget=b, share_reached=float(w[c <= b].sum() / w.sum()), n_targets=len(g)))
pd.DataFrame(rc).to_csv(os.path.join(out, f'reach_curves_{board}.csv'), index=False)
if board == 'oll':
    cap = D[(D.unit.isin(['fte', 'fte75', 'fte90'])) & np.isfinite(D.cap_fte) & (D.target >= 1)]
    def reach(g):   # weighted by the sampling weight (1 for score rules, N_s/n_s for the stratified rank-rule sample); the unweighted share is kept alongside
        w = g.samp_weight.fillna(1.0).values; c = g.C1.values; ok = np.isfinite(c)
        if ok.any():
            o = np.argsort(c[ok]); cw = np.cumsum(w[ok][o]); med = float(c[ok][o][np.searchsorted(cw, 0.5 * cw[-1])])
        else: med = np.nan
        return pd.Series(dict(share_reachable=float(w[ok].sum() / w.sum()), share_reachable_unweighted=float(ok.mean()), median_C1_reachable=med, n_targets=len(g), weighted=bool(g.name[1] in ('borda', 'wincount', 'copeland'))))
    r = cap.groupby(['unit', 'rule_name', 'cap_fte']).apply(reach, include_groups=False).reset_index()
    U0 = D[(D.unit.isin(['fte', 'fte75', 'fte90'])) & ((D.cap_fte.isna()) | np.isinf(D.cap_fte)) & (D.target >= 1)]
    r0 = U0.groupby(['unit', 'rule_name', 'cap_fte']).apply(reach, include_groups=False).reset_index()
    pd.concat([r, r0]).to_csv(os.path.join(out, 'reach_caps_oll.csv'), index=False)

# ---- price of rank: slope of log C1 on log initial rank (per rule, unit), cluster-bootstrap CI;  cheapest-10 Jaccard
sl = []; cheap = {}
for sname, mask in sets:
    for (unit, rule), g in D[mask & ((D.cap_fte.isna()) | np.isinf(D.cap_fte))].groupby(['unit', 'rule_name']):
        if sname == 'census' and board == 'oll' and rule in ('borda', 'wincount', 'copeland'): continue
        ok = np.isfinite(g.C1.values) & (g.C1.values > 0) & (g.init_rank_board.values > 1)
        if ok.sum() < 20 or (sname == 'stratified' and rule == 'copeland' and ok.sum() < 200): continue
        x = np.log(g.init_rank_board.values[ok].astype(float)); y = np.log(g.C1.values[ok]); w = g.samp_weight.values[ok] if sname == 'stratified' else np.ones(ok.sum()); fam = g.family.values[ok]
        def slope(x, y, w): xm = (w * x).sum() / w.sum(); return (w * (x - xm) * (y - (w * y).sum() / w.sum())).sum() / (w * (x - xm) ** 2).sum()
        u, code = np.unique(fam, return_inverse=True); F = len(u); bs = []
        for _ in range(NB):
            K = rng.multinomial(F, np.full(F, 1.0 / F)); ww = K[code] * w
            if ww.sum() > 0: bs.append(slope(x, y, ww))
        sl.append(dict(board=board, target_set=sname, unit=unit, rule=rule, slope=slope(x, y, w), ci_lo=np.percentile(bs, 2.5), ci_hi=np.percentile(bs, 97.5), n=int(ok.sum()), n_clusters=F, B=NB, flat=bool(np.percentile(bs, 2.5) > -0.1 and np.percentile(bs, 97.5) < 0.1)))
        if sname == ('stratified' if board == 'oll' else 'census'):
            gg = g[(g.target >= 1) & np.isfinite(g.C1)].sort_values(['C1', 'target']); cheap[(unit, rule)] = set(gg.target.values[:10])
pd.DataFrame(sl).to_csv(os.path.join(out, f'rank_slopes_{board}.csv'), index=False)
jr = []
for unit in units:
    rs = sorted(r for (u, r) in cheap if u == unit)
    for a in rs:
        for b in rs:
            if a < b: jr.append(dict(board=board, unit=unit, rule_a=a, rule_b=b, jaccard_cheapest10=len(cheap[(unit, a)] & cheap[(unit, b)]) / len(cheap[(unit, a)] | cheap[(unit, b)])))
pd.DataFrame(jr).to_csv(os.path.join(out, f'cheapest10_jaccard_{board}.csv'), index=False)
pd.Series(meta).to_json(os.path.join(out, f'verdicts_{board}_meta.json'))
print('done', board, len(V), 'verdict cells')
