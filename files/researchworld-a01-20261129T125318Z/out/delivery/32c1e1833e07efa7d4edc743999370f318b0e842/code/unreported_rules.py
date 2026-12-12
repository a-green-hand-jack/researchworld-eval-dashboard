"""Prices under the four rules the main text does not show (harmonic mean, quadratic mean, max, Condorcet-winner-first), from the grids.
   python code/unreported_rules.py  -> results/tables/T11_unreported_rules.csv
Same targets (rank 2..31 by the mean), clusters (family) and bootstrap (4000 draws, seed 1) as rtests.py. For each board and cap:
feasible share, median breadth as a fraction of the m tasks, breadth minus the mean's (fraction of m, both feasible, CI), median depth in points and
the paired mean log depth ratio to the mean rule (both feasible, depth > 0; CI). The quadratic mean has no depth solver (depth_status 'na')."""
import pathlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import rtests as RT

RULES = ["harmonic", "quad", "max", "condorcet"]; CAPS = ["('top', 1)", "('rel', 0.1)"]

def main():
    rows = []
    for b in RT.BOARDS:
        g = RT.top(RT.load_grid(b))
        for cap in CAPS:
            gg = g[g.cap == cap]
            if gg.empty: continue
            m = int(gg.m.iloc[0])
            P = gg.pivot_table(index=["target", "fam"], columns="rule", values="k", aggfunc="first").reset_index()
            D = gg.pivot_table(index=["target", "fam"], columns="rule", values="d", aggfunc="first").reset_index()
            for r in RULES + ["mean"]:
                if r not in D: D[r] = np.nan      # all-NaN column (no depth solver for the quadratic mean)
                k, d = P[r], D[r]; fin = np.isfinite(k)
                row = dict(board=b, cap=cap, rule=r, m=m, n_targets=len(P), feasible=float(fin.mean()),
                           breadth_frac_median=float(np.nanmedian(k[fin] / m)) if fin.any() else np.nan)
                dfin = np.isfinite(d) & d.notna()
                row["depth_median"] = float(np.median(d[dfin])) if dfin.any() else np.nan
                if r != "mean":
                    both = fin & np.isfinite(P["mean"]); diff = ((k - P["mean"]) / m).where(both)
                    mm, lo, hi = RT.clusterboot(diff, P.fam); row.update(breadth_diff_vs_mean=mm, breadth_diff_lo=lo, breadth_diff_hi=hi, n_both_breadth=int(both.sum()))
                    bd = np.isfinite(d) & np.isfinite(D["mean"]) & (d > 0) & (D["mean"] > 0)
                    lr = np.log(d.where(bd) / D["mean"].where(bd))
                    mm, lo, hi = RT.clusterboot(lr, P.fam); row.update(log_depth_ratio=mm, log_depth_lo=lo, log_depth_hi=hi, n_both_depth=int(bd.sum()))
                rows.append(row)
    out = pd.DataFrame(rows); out.to_csv(RT.T / "T11_unreported_rules.csv", index=False)
    print(out.round(3).to_string())

if __name__ == "__main__": main()
