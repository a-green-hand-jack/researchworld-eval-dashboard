"""Minimum feasible boost budget B* and price at fixed B for the top-K targets.
   python code/bstar.py <dataset> <N> <K> <clean 0|1> <out.csv>
For each target (rows 1..K of the board sorted by mean score; row 0 is the incumbent under the board's own mean rule)
and each rule: B*_pts = smallest uniform per-task boost (score points) at which first place is feasible,
B*_sig = same with the per-task budget B*sigma_j (sigma_j = std of task j over the full board of the dataset),
B*_head = same with the per-task budget f*(1 - x_tj) (fraction f of the target's headroom),
and breadth / depth at B_ref = the median over targets of the mean rule's B* (points and sigma)."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, datasets
from run_grid import rules_for

DROP = {"max", "quad", "harmonic"}      # kept out of the B* study (max is breadth 1 by construction; quad has no depth)

def feasible(X, t, rule, cap):
    try: return np.isfinite(I.breadth(X, t, rule, cap))
    except I.SolverLimit: return None

def bstar(X, t, rule, capf, hi, steps=13):
    """smallest b in (0, hi] with a feasible plan under capf(b); inf if none even at hi."""
    ok = feasible(X, t, rule, capf(hi))
    if not ok: return np.inf if ok is not None else np.nan
    lo = 0.0
    if feasible(X, t, rule, capf(1e-9)): return 0.0
    for _ in range(steps):
        mid = (lo + hi) / 2
        if feasible(X, t, rule, capf(mid)): hi = mid
        else: lo = mid
    return hi

def main(ds, N, K, clean, out):
    N = None if N == "all" else int(N); K = int(K)
    full = datasets.load(ds, None, clean=clean == "1")
    sig = full.values.std(0, ddof=1); sig = np.maximum(sig, 1e-6)
    df = full.iloc[:N] if N else full
    X = df.values; n, m = X.shape
    rules = {k: v for k, v in rules_for(m).items() if k not in DROP}
    rows = []; t0 = time.time()
    for t in range(1, K + 1):
        for rname, rule in rules.items():
            bp = bstar(X, t, rule, lambda b: ("rel", b), 1.0)
            hs = float(np.max((1 - X[t]) / sig)) if np.any(X[t] < 1) else 1.0
            bs = bstar(X, t, rule, lambda s: ("relvec", s * sig), max(hs, 1e-6))
            hd = np.maximum(1 - X[t], 0.0)               # headroom of the target on each task
            bh = bstar(X, t, rule, lambda f: ("relvec", f * hd), 1.0)
            rows.append(dict(dataset=ds, N=n, m=m, clean=clean, target=df.index[t], rank_mean=t + 1, rule=rname, Bstar_pts=bp, Bstar_sig=bs, Bstar_head=bh))
        print("target", t, round(time.time() - t0), "s", flush=True)
        pd.DataFrame(rows).to_csv(out, index=False)
    R = pd.DataFrame(rows)
    # price at the reference budget (median B* of the mean rule over targets, if finite)
    mean = R[R.rule == "mean"]
    refp = float(np.nanmedian(mean.Bstar_pts.replace(np.inf, np.nan))) if np.isfinite(mean.Bstar_pts).any() else np.nan
    refs = float(np.nanmedian(mean.Bstar_sig.replace(np.inf, np.nan))) if np.isfinite(mean.Bstar_sig).any() else np.nan
    ex = []
    for t in range(1, K + 1):
        for rname, rule in rules.items():
            for unit, ref in (("pts", refp), ("sig", refs)):
                if not np.isfinite(ref): continue
                cap = ("rel", ref) if unit == "pts" else ("relvec", ref * sig)
                try: k = I.breadth(X, t, rule, cap); d = I.depth(X, t, rule, cap) if rname != "quad" else np.nan
                except I.SolverLimit: k = d = np.nan
                ex.append(dict(dataset=ds, N=n, m=m, clean=clean, target=df.index[t], rank_mean=t + 1, rule=rname, unit=unit, Bref=ref,
                               k=k if np.isfinite(k) else np.nan, depth=d if np.isfinite(d) else np.nan, feasible=bool(np.isfinite(k))))
    pd.DataFrame(ex).to_csv(out.replace(".csv", "_atref.csv"), index=False)
    print("done", round(time.time() - t0), "s; Bref pts", refp, "sig", refs, flush=True)

if __name__ == "__main__":
    main(*sys.argv[1:6])
