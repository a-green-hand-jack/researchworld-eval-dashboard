"""Paired-ratio verdicts: weighted median of C1(rule)/C1(ref) over targets finite and positive under both, 95 % cluster-bootstrap CI (clusters = families), margin [0.8, 1.25]."""
import numpy as np
LO, HI, MINCL = 0.8, 1.25, 20
def wmedian_boot(r, w, fam, B, rng):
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
def paired(R, ref, B, rng, stratified=False):
    """R, ref: DataFrames indexed by target with C1, family, samp_weight, in_rank_target_set.  Returns a dict (ratio, ci, verdict, coverage)."""
    tg = R.index.intersection(ref.index); tg = tg[tg >= 1]
    if stratified: tg = tg[R.loc[tg, 'in_rank_target_set'].values & ref.loc[tg, 'in_rank_target_set'].values]
    if len(tg) == 0: return None
    cr, cf = R.loc[tg, 'C1'].values.astype(float), ref.loc[tg, 'C1'].values.astype(float); wt = R.loc[tg, 'samp_weight'].values if stratified else np.ones(len(tg)); fam = R.loc[tg, 'family'].values
    ok = np.isfinite(cr) & np.isfinite(cf) & (cr > 0) & (cf > 0); rec = dict(n_targets=len(tg), n_covered=int(ok.sum()), share_covered=float(wt[ok].sum() / wt.sum()), reach_rule=float(wt[np.isfinite(cr)].sum() / wt.sum()), reach_ref=float(wt[np.isfinite(cf)].sum() / wt.sum()))
    if ok.sum() < 3: return dict(rec, verdict='undecided')
    est, lo, hi, F = wmedian_boot(cr[ok] / cf[ok], wt[ok], fam[ok], B, rng)
    return dict(rec, ratio=est, lo=lo, hi=hi, n_clusters=F, verdict=verdict(lo, hi, F))
