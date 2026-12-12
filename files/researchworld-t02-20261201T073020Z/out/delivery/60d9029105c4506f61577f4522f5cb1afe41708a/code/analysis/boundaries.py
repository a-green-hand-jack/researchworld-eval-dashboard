"""Model-free boundaries of the delayed-generalization region D (real labels): for every n the width d_lo(n) at which P(D) crosses 0.5 going up in d
(capacity-side edge), and for every d the training-set size n_hi(d) at which P(D) crosses 0.5 going down in n (data-side boundary).
Linear interpolation of P(D) in ln d (resp. ln n) between adjacent grid points; CI = cluster bootstrap over seeds within cells (same resampling as pass1).
status: 'crossing' (bracketed), 'below_grid' (P>=0.5 at the smallest measured width/n), 'above_grid' (P<0.5 at the largest), 'none' (no cell measured).
Exploratory/descriptive (not a prereg test): it exists to check the shape that the P1/P2 logistic edge model assumes.
usage: python -m analysis.boundaries --runs tables/runs.csv --real main1 --p 53 --param standard --out OUT [--crit 95|99|loss] [--reps 1000]"""
import argparse, os
import numpy as np, pandas as pd

COLS = {"95": "D95_theta10", "99": "D99_theta10", "loss": "Dloss_theta10", "95t3": "D95_theta3", "95t30": "D95_theta30"}

def cross(x, P, up):
    """x ascending (log grid), P prob at x (nan = unmeasured). Returns (value, status) of the first crossing of 0.5 (up: from <0.5 to >=0.5; else from >=0.5 to <0.5)."""
    ok = np.isfinite(P); x, P = x[ok], P[ok]
    if len(x) == 0: return np.nan, "none"
    hit = (P >= .5) if up else (P < .5)
    if hit[0]: return np.nan, "below_grid" if up else "below_grid"
    for i in range(1, len(x)):
        if hit[i]:
            a, b = P[i - 1], P[i]
            t = (.5 - a) / (b - a) if b != a else .5
            return x[i - 1] + t * (x[i] - x[i - 1]), "crossing"
    return np.nan, "above_grid"

def tables(cells, ds, ns):
    P = np.full((len(ds), len(ns)), np.nan)
    for (d, n), z in cells.items():
        if len(z): P[ds.index(d), ns.index(n)] = z.mean()
    return P

def boundaries(P, ds, ns):
    lnd, lnn = np.log(ds), np.log(ns)
    lo = [cross(lnd, P[:, j], True) for j in range(len(ns))]            # per n, going up in d
    hi = [cross(lnn, P[i, :], False) for i in range(len(ds))]           # per d, going up in n: first fall below 0.5 after having been >=0.5
    return lo, hi

def hi_cross(lnn, row):
    """n at which P(D) falls through 0.5 as n grows (first measured n with P>=0.5 is required; interpolates the first drop below 0.5)."""
    ok = np.isfinite(row); x, P = lnn[ok], row[ok]
    if len(x) == 0 or not (P >= .5).any(): return np.nan, "none"
    i0 = int(np.nonzero(P >= .5)[0][0])
    for i in range(i0 + 1, len(x)):
        if P[i] < .5:
            a, b = P[i - 1], P[i]; t = (a - .5) / (a - b)
            return x[i - 1] + t * (x[i] - x[i - 1]), "crossing"
    return np.nan, "above_grid"

def n_hi_runs(df, col="D95_theta10"):
    """{d: (n_hi or nan, status)} from a runs frame (one row per run): P(D) per (d,n) cell, hi_cross per width. Used by claims_v2c for joint bootstraps."""
    cells = {k: g[col].dropna().astype(float).to_numpy() for k, g in df.groupby(["d_model", "n_train"])}
    ds = sorted({k[0] for k in cells}); ns = sorted({k[1] for k in cells}); P = tables(cells, ds, ns); lnn = np.log(ns)
    return {d: ((np.exp(v[0]) if v[1] == "crossing" else np.nan), v[1]) for d, v in ((d, hi_cross(lnn, P[i, :])) for i, d in enumerate(ds))}

def delta_runs(df, col="D95_theta10", dmin=0):
    """(delta, number of widths with a bracketed crossing): OLS slope of ln n_hi on ln d over d >= dmin with a crossing; nan if fewer than 3 (prereg v2b C8)."""
    h = n_hi_runs(df[df.d_model >= dmin], col); ok = [(np.log(d), np.log(v[0])) for d, v in h.items() if v[1] == "crossing"]
    return (float(np.polyfit(*zip(*ok), 1)[0]) if len(ok) >= 3 else np.nan), len(ok)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="tables/runs.csv"); ap.add_argument("--real", required=True); ap.add_argument("--p", type=int, default=53)
    ap.add_argument("--param", default="standard"); ap.add_argument("--out", required=True); ap.add_argument("--crit", default="95", choices=list(COLS))
    ap.add_argument("--extra-real", default="", help="PHASE:PARAM:DLIST sets added restricted to the n of the main set (ws arm: main1:standard:32)")
    ap.add_argument("--reps", type=int, default=1000); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    R = pd.read_csv(a.runs); col = COLS[a.crit]
    real = R[(R.label == "real") & R.phase.isin(a.real.split(",")) & (R.p == a.p) & (R.parametrization == a.param)]
    for sp in filter(None, a.extra_real.split(",")):
        ph, pa, dl = sp.split(":"); real = pd.concat([real, R[(R.label == "real") & (R.phase == ph) & (R.p == a.p) & (R.parametrization == pa) & R.d_model.isin([int(x) for x in dl.split("+")]) & R.n_train.isin(set(real.n_train))]])
    cells = {k: g[col].dropna().astype(float).to_numpy() for k, g in real.groupby(["d_model", "n_train"])}
    ds = sorted({k[0] for k in cells}); ns = sorted({k[1] for k in cells})
    rng = np.random.default_rng(a.seed)
    def run(cs):
        P = tables(cs, ds, ns); lnd, lnn = np.log(ds), np.log(ns)
        lo = [cross(lnd, P[:, j], True) for j in range(len(ns))]; hi = [hi_cross(lnn, P[i, :]) for i in range(len(ds))]
        return P, lo, hi
    P, lo, hi = run(cells)
    blo = np.full((a.reps, len(ns)), np.nan); bhi = np.full((a.reps, len(ds)), np.nan)
    for r in range(a.reps):
        cs = {k: (z[rng.integers(0, len(z), len(z))] if len(z) else z) for k, z in cells.items()}
        _, l, h = run(cs)
        blo[r] = [v[0] if v[1] == "crossing" else np.nan for v in l]; bhi[r] = [v[0] if v[1] == "crossing" else np.nan for v in h]
    def delta(h):
        """OLS slope of ln n_hi on ln d over the d with a bracketed crossing (>= 3 needed; else nan). Prereg v2b C8: n_hi ~ d^delta."""
        ok = [(np.log(d), v[0]) for d, v in zip(ds, h) if v[1] == "crossing"]
        return np.polyfit(*zip(*ok), 1)[0] if len(ok) >= 3 else np.nan
    dl0 = delta(hi); dlb = np.array([delta([(bhi[r, i], "crossing") if np.isfinite(bhi[r, i]) else (np.nan, "x") for i in range(len(ds))]) for r in range(a.reps)])
    def ci(b):
        f = np.isfinite(b).mean(0); q = np.nanpercentile(np.where(np.isfinite(b), b, np.nan), [2.5, 97.5], axis=0) if np.isfinite(b).any() else np.full((2, b.shape[1]), np.nan)
        return np.exp(q[0]), np.exp(q[1]), f
    os.makedirs(a.out, exist_ok=True)
    l0, l1, lf = ci(blo); h0, h1, hf = ci(bhi)
    pd.DataFrame(dict(n_train=ns, train_frac=np.array(ns) / a.p ** 2, d_lo=[np.exp(v[0]) for v in lo], status=[v[1] for v in lo], ci_lo=l0, ci_hi=l1, boot_crossing_frac=lf,
                      n_widths=[int(np.isfinite(P[:, j]).sum()) for j in range(len(ns))], criterion=a.crit, theta={'95t3': 3, '95t30': 30}.get(a.crit, 10))).to_csv(f"{a.out}/boundary_d_lo.csv", index=False)
    pd.DataFrame(dict(d_model=ds, n_hi=[np.exp(v[0]) for v in hi], f_hi=[np.exp(v[0]) / a.p ** 2 for v in hi], status=[v[1] for v in hi], ci_lo=h0, ci_hi=h1, boot_crossing_frac=hf,
                      n_ns=[int(np.isfinite(P[i, :]).sum()) for i in range(len(ds))], criterion=a.crit, theta={'95t3': 3, '95t30': 30}.get(a.crit, 10))).to_csv(f"{a.out}/boundary_n_hi.csv", index=False)
    pd.DataFrame(P, index=ds, columns=ns).rename_axis("d_model").to_csv(f"{a.out}/P_D_grid.csv")
    np.save(f"{a.out}/boundary_delta_draws.npy", dlb)
    q = np.nanpercentile(dlb, [2.5, 97.5]) if np.isfinite(dlb).any() else [np.nan, np.nan]
    import json; json.dump(dict(delta=dl0, delta_ci=[float(q[0]), float(q[1])], delta_boot_finite_frac=float(np.isfinite(dlb).mean()), n_crossing_d=int(sum(v[1] == "crossing" for v in hi)),
                                reps=a.reps, criterion=a.crit), open(f"{a.out}/boundary_delta.json", "w"), indent=1)
    print("delta (n_hi ~ d^delta):", round(dl0, 3), "CI", np.round(q, 3))
    print(pd.read_csv(f"{a.out}/boundary_d_lo.csv").round(2).to_string()); print(pd.read_csv(f"{a.out}/boundary_n_hi.csv").round(2).to_string())

if __name__ == "__main__":
    main()
