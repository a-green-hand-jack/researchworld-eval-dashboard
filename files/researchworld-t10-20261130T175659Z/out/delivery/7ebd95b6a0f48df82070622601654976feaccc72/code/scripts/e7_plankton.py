"""E7: label -> unlabeled shift (plankton). Labeled points are drawn from the 2013 pool, unlabeled features from 2014; the target is the 2014 mean of Y
(measured: `Y_unlabeled`). Every method sees the identical draw; coverage/width are reported against the 2014 truth (target = 2014) and, for reference,
against the 2013 pool mean (target = 2013; what a labeled-only interval is consistent for).
`ppipp_pooled`, `poststrat_ppi`, `isotonic_xfit` are the pooled forms (labeled features enter the g-average), `isotonic_unpooled_xfit` the unpooled form.
Usage: e7_plankton.py OUTDIR WORKERS [R].  Design fixed here: n in (100, 300, 1000, 3000, 10000), N in (1000, 30000), R = 4000.
Writes OUTDIR/e7_plankton.csv.
"""
import os, sys, zlib, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from pwci import sim, summary, estimators as E
from pwci.data import load_raw

N_GRID, N_UNL, R_DEFAULT, SEED_BASE = (100, 300, 1000, 3000, 10000), (1000, 30000), 4000, 20261207


def main(outdir, workers, R=None):
    R = R or R_DEFAULT
    d = load_raw("plankton")
    Y13, f13, f14, Y14 = (d[k].astype(float) for k in ("Y", "Yhat", "Yhat_unlabeled", "Y_unlabeled"))
    th13, th14 = Y13.mean(), Y14.mean()
    fo = lambda F: F
    methods = [
        ("classical", lambda y, fl, fu, rng: E.classical(y, fl, fu), ("wald",)),
        ("ppi", lambda y, fl, fu, rng: E.ppi(y, fl, fu, 1.0), ("wald", "wilson")),
        ("ppipp", lambda y, fl, fu, rng: E.ppi_pp(y, fl, fu), ("wald", "wilson")),
        ("ppipp_pooled", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "linear", crossfit=False), ("wald",)),
        ("poststrat_ppi", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "binned", 5, rng), ("wald",)),
        ("isotonic_xfit", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "isotonic", 5, rng), ("wald", "wilson")),
        ("isotonic_unpooled_xfit", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "isotonic", 5, rng, pooled=False), ("wald", "wilson")),
    ]

    def sampler(rng, n, N):
        il = rng.choice(len(Y13), size=n, replace=False)
        iu = rng.choice(len(f14), size=N, replace=False)
        return f13[il], Y13[il], f14[iu], th14

    os.makedirs(outdir, exist_ok=True)
    rows = []
    for n in N_GRID:
        for N in N_UNL:
            t0 = time.time()
            key = zlib.crc32(f"e7|{n}|{N}".encode())
            res = sim.run_cell(sampler, methods, n, N, R, SEED_BASE, key, workers=workers)
            for target, th in (("2014 (measured truth)", th14), ("2013 pool mean", th13)):
                res_t = dict(res, theta=np.full(R, th))
                r_, _, _ = summary.cell_rows(res_t, methods, n, N, ref="ppipp", seed=key % 2**31, meta=dict(
                    source="dataset", dataset="plankton", estimand="mean", info_set="f", shift="labeled 2013 -> unlabeled 2014", target=target),
                    nominal_sweep=False)
                for r in r_:
                    r.update(seed_base=SEED_BASE, cell_key=key, truth=th, bias_relative_to_se=r["bias"] / r["mean_se"])
                rows += r_
            print(f"plankton shift n={n} N={N} R={R} {time.time()-t0:.0f}s", flush=True)
            pd.DataFrame(rows).to_csv(os.path.join(outdir, "e7_plankton.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else None)
