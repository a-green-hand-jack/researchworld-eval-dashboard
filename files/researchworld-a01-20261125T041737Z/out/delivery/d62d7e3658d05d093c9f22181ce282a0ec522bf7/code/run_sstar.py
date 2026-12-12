"""Fine-tune equivalents s*: for each OLL target (mean-rank 2..20), each observed base->fine-tune uplift vector u (all 6 tasks, negatives kept) and each rule, the smallest
multiple s in [0, 3] with the target weakly first after S_t <- clip(S_t + s*u, 0, 100) against the static field. Scan of s on a 0.05 grid, then bisection (tol 1e-3) inside the
first bracket that contains a first-place point; the scan also flags non-monotone cases (first at some grid s but not at a larger one).
Usage: run_sstar.py PART NPARTS OUT.csv   (targets i with i % NPARTS == PART).
Ties: Borda and Copeland count ties as 1/2 (Copeland: pairwise task margin 0 -> 1/2), plurality splits a task only among rivals (the target must be strictly above the best rival
to hold a task), max/median/min compare the k-th largest score with <= tolerance 1e-12. 'first' = target aggregate >= every rival's (weak)."""
import sys, numpy as np, pandas as pd
from run_grid import setup, targets_for, oll_pair_uplifts
from load_data import *
from cfp import borda_scores, kth_largest
from cfp_ordinal import copeland_scores, plurality_shares
PART, NP, OUT = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
S, names, _ = setup("oll", "all"); M, n = S.shape
U = oll_pair_uplifts(load_oll()); U = U[~np.isnan(U).any(1)]
GRID = np.round(np.arange(0.05, 3.0001, 0.05), 4)
RULES = ["mean", "zmean", "max", "median", "min", "borda", "plurality", "copeland"]
KMAP = {"max": 1, "median": 4, "min": 6}
Cfull = copeland_scores(S); sig = S.std(0)

class Ctx:
    def __init__(s, t):
        s.t = t; R = np.delete(S, t, 0); s.R = R; s.Rm = R.mean(1).max(); s.Rz = (R / sig).sum(1).max()
        s.Lk = {k: kth_largest(R, k).max() for k in KMAP.values()}
        s.Bm = borda_scores(R); s.top = R.max(0); sh = plurality_shares(R); s.sh = sh; s.W = sh.sum(1)
        m0 = np.sign(S[t][None] - R).sum(1); b0 = np.where(m0 > 0, 1.0, np.where(m0 == 0, 0.5, 0.0))
        s.Cm = np.delete(Cfull, t) - (1 - b0)

def first(ctx, Tc, rule):
    """Tc: K x n candidate target rows -> bool array of length K."""
    R = ctx.R
    if rule == "mean": return Tc.mean(1) >= ctx.Rm - 1e-12
    if rule == "zmean": return (Tc / sig).sum(1) >= ctx.Rz - 1e-12
    if rule in KMAP:
        k = KMAP[rule]; return np.sort(Tc, 1)[:, n - k] >= ctx.Lk[k] - 1e-12
    if rule == "borda":
        less = (R[None] < Tc[:, None]); eq = (R[None] == Tc[:, None])
        Bt = (less.sum(1) + 0.5 * eq.sum(1)).sum(1)                    # rivals the target beats (+ ties), summed over tasks
        # rival r gets 1 for each task where it beats t, 0.5 for ties
        Br = ctx.Bm[None] + ((~less & ~eq).astype(float) + 0.5 * eq).sum(2)
        return Bt >= Br.max(1) - 1e-12
    if rule == "plurality":
        x = Tc > ctx.top[None]                                        # K x n: target holds task
        Wr = ctx.W[None] - x.astype(float) @ ctx.sh.T
        return x.sum(1) >= Wr.max(1) - 1e-9
    if rule == "copeland":
        m = np.sign(Tc[:, None, :] - R[None]).sum(2)                   # K x (M-1)
        b = np.where(m > 0, 1.0, np.where(m == 0, 0.5, 0.0))
        Ct = b.sum(1); Cr = ctx.Cm[None] + 1 - b
        return Ct >= Cr.max(1) - 1e-9
    raise ValueError(rule)

def sstar(ctx, t, u, rule):
    Tc = np.clip(S[t][None] + GRID[:, None] * u[None], 0, 100)
    f = first(ctx, Tc, rule)
    if not f.any(): return np.nan, False
    i = int(np.argmax(f)); mono = bool(f[i:].all())
    lo, hi = (0.0 if i == 0 else GRID[i - 1]), GRID[i]
    if i == 0 or f[i - 1]: return float(hi), mono
    while hi - lo > 1e-3:
        mid = (lo + hi) / 2; v = np.clip(S[t] + mid * u, 0, 100)[None]
        if first(ctx, v, rule)[0]: hi = mid
        else: lo = mid
    return float(hi), mono

if __name__ == "__main__":
    rows = []
    tg = [(r, t) for r, t in targets_for("oll", S) if 2 <= r <= 20]
    for ti, (r, t) in enumerate(tg):
        if ti % NP != PART: continue
        ctx = Ctx(t)
        for i, u in enumerate(U):
            for rule in RULES:
                s, mono = sstar(ctx, t, u, rule)
                rows.append(dict(rank0=r, pair=i, rule=rule, sstar=s, monotone=mono))
        print("rank", r, flush=True); pd.DataFrame(rows).to_csv(OUT, index=False)
    pd.DataFrame(rows).to_csv(OUT, index=False)
