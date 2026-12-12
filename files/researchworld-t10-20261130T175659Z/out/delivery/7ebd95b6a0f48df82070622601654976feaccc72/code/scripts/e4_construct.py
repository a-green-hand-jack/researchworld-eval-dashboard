"""E4: interval constructions for the same estimator (claim C5). Binary Y (bounded), small and moderate n.

Usage: e4_construct.py SOURCE OUTDIR WORKERS [R]     SOURCE = a real dataset (forest, ballots, galaxies) or a scenario of synth_grid.SCEN
Constructions: wald (normal quantile), wald_clip (the same clipped to [0,1]),  t (Student-t(n-1) quantile; 'studentised'), boot_t (studentised bootstrap, B=300, offsets fixed, clipped to [0,1]: unclipped it is unbounded when a resample has zero variance),
wilson (score-type PPI interval, clipped to [0,1], constructed here). Estimators: classical, ppipp (lambda-hat), ppipp_oracle (fixed lambda*),
isotonic_xfit. Design fixed in this file before any E4 result was looked at: n in (30, 50, 100, 300), N/n in (1, 10), R = 4000.
Writes OUTDIR/e4_<source>.csv. Widths are paired within a cell: `width_ratio_vs_ppipp` is against ppipp with the same construction (`ref_interval`); `width_ratio_vs_wald_same_method` is against the same estimator's Wald interval.
"""
import os, sys, zlib, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid, synth_grid as G
from pwci import sim, summary, estimators as E
from pwci.data import load

N_GRID, RATIOS, R_DEFAULT, SEED_BASE = (30, 50, 100, 300), (1, 10), 4000, 20261205
CONS = ("wald", "wald_clip", "t", "boot", "wilson")


def methods_for(b_star):
    def oracle(y, fl, fu, rng):
        lam = len(fu) / (len(y) + len(fu)) * b_star
        return y, lam * fl, lam * fu
    return [
        ("classical", lambda y, fl, fu, rng: E.classical(y, fl, fu), CONS),
        ("ppipp", lambda y, fl, fu, rng: E.ppi_pp(y, fl, fu), CONS),
        ("ppipp_oracle", oracle, CONS),
        ("isotonic_xfit", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "isotonic", 5, rng), CONS),
    ]


def main(src, outdir, workers, R=None):
    R = R or R_DEFAULT
    os.makedirs(outdir, exist_ok=True)
    if src in G.SCEN:
        S = G.SCEN[src]
        assert S.ytype == "binary"
        methods, M = methods_for(S.lin[1]), None
        cells = [(n, n * r) for n in N_GRID for r in RATIOS]

        def sampler(rng, n, N):
            f, y = S.sample(rng, n + N)
            return f[:n], y[:n], f[n:], S.theta
        meta0 = dict(source="synthetic", scenario=src)
    else:
        Y, f, _ = load(src)
        M, theta = len(Y), Y.mean()
        methods = methods_for(np.polyfit(f, Y, 1)[0])
        cap = grid.pool_cap(M)
        cells = [(n, n * r) for n in N_GRID for r in RATIOS if n + n * r <= cap]

        def sampler(rng, n, N):
            idx = rng.choice(M, size=n + N, replace=False)
            return f[idx[:n]], Y[idx[:n]], f[idx[n:]], theta
        meta0 = dict(source="dataset", scenario=src)
    rows = []
    for (n, N) in cells:
        t0 = time.time()
        key = zlib.crc32(f"e4|{src}|{n}|{N}".encode())
        res = sim.run_cell(sampler, methods, n, N, R, SEED_BASE, key, workers=workers)
        r_, _, w = summary.cell_rows(res, methods, n, N, ref="ppipp", seed=key % 2**31, meta=dict(meta0, estimand="mean", info_set="f"),
                                     nominal_sweep=False)
        for r in r_:
            m, c = r["method"], r["interval_type"]
            rr, rlo, rhi = sim.paired_ratio_ci(w[(m, c)], w[(m, "wald")], B=1000, seed=key % 2**31)   # same estimator, vs its own Wald
            r.update(seed_base=SEED_BASE, cell_key=key, width_ratio_vs_wald_same_method=rr, width_ratio_vs_wald_lo=rlo,
                     width_ratio_vs_wald_hi=rhi, interval_type=c.replace("boot", "boot_t"), ref_interval=r["ref_interval"].replace("boot", "boot_t"))
        rows += r_
        print(f"{src} n={n} N={N} R={R} {time.time()-t0:.0f}s", flush=True)
        pd.DataFrame(rows).to_csv(os.path.join(outdir, f"e4_{src}.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else None)
