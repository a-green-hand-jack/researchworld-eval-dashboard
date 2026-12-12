"""Run the Monte-Carlo grid.   Usage: python -I code/run_grid.py GRID --R 2000 --workers 36 --out results/GRID

Every trial draws (Y, ZL, ZU) from a sampler, applies every applicable method and stores (theta, lo, hi).
Seeds: SeedSequence([BASE_SEED, crc32(cell_id), trial]) -> results do not depend on the number of workers.
"""
import argparse, os, sys, time, zlib
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import multiprocessing as mp
import numpy as np
import ppilib as P
import samplers as S

BASE_SEED = 20261122
NS = [30, 50, 100, 200, 500, 1000, 2000]
N_UNLAB = 10000

METHODS = {
    "classical_t": (P.classical_t, "all"),
    "ppi_z": (P.ppi_z, "all"),
    "ppipp_z": (P.ppipp_z, "all"),
    "ppipp_t": (P.ppipp_t, "all"),
    "sp3_t": (P.basis_ppi("spline", df=3), "all"),
    "sp5_t": (P.basis_ppi("spline", df=5), "all"),
    "sp8_t": (P.basis_ppi("spline", df=8), "all"),
    "bin10_t": (P.basis_ppi("bins", nbins=10), "all"),
    "sp3_lam1": (P.basis_ppi("spline", df=3, mode="ols"), "all"),
    "cfiso_t": (P.cross_fit_ppi(P._fit_iso), "all"),
    "select_t": (P.select_ppi(), "all"),
    "wilson_ppipp": (P.wilson_ppipp, "binary"),
    "linX_t": (P.basis_ppi("linear"), "X"),
    "sp3X_t": (P.basis_ppi("spline", df=3, with_X=True), "X"),
    "cfgbm_t": (P.cross_fit_ppi(P._fit_gbm), "X"),
}


GBM_N_REAL = (100, 500, 2000)   # cross-fitted GBM on the large census pools only at these n (compute budget)


# post hoc follow-up methods (DESIGN.md addendum E): OLS-based coefficient shrunk by 1/(1+n/N)
METHODS_FOLLOWUP = {
    "classical_t": METHODS["classical_t"], "ppipp_z": METHODS["ppipp_z"], "ppipp_t": METHODS["ppipp_t"],
    "sp3_t": METHODS["sp3_t"], "sp3_lam1": METHODS["sp3_lam1"],
    "ls1_t": (P.basis_ppi("spline", df=1, mode="ols_shrunk"), "all"),
    "ls3_t": (P.basis_ppi("spline", df=3, mode="ols_shrunk"), "all"),
    "ls5_t": (P.basis_ppi("spline", df=5, mode="ols_shrunk"), "all"),
    # exploratory (addendum F): side-feature versions with the OLS coefficient
    "lsX_t": (P.basis_ppi("linear", mode="ols_shrunk"), "X"),
    "ls3X_t": (P.basis_ppi("spline", df=3, with_X=True, mode="ols_shrunk"), "X"),
    "sp3X_t": METHODS["sp3X_t"], "linX_t": METHODS["linX_t"],
}


def applicable(sampler, n=None):
    out = []
    for name, (fn, req) in METHODS.items():
        if name == "cfgbm_t" and isinstance(sampler, S.PoolSampler) and n not in GBM_N_REAL:
            continue
        if req == "all" or (req == "binary" and sampler.binary) or (req == "X" and sampler.has_X):
            out.append(name)
    return out


def cell_id(setting, n, N):
    return "-".join(str(s) for s in setting) + f"_n{n}_N{N}"


def run_chunk(args):
    setting, n, N, t0, t1 = args
    cid = cell_id(setting, n, N)
    sampler = S.make(setting)
    names = applicable(sampler, n)
    out = np.full((t1 - t0, len(names), 3), np.nan)
    tim = np.zeros(len(names))
    for t in range(t0, t1):
        ss = np.random.SeedSequence([BASE_SEED, zlib.crc32(cid.encode()), t])
        rng_data, rng_alg = (np.random.default_rng(s) for s in ss.spawn(2))
        Y, ZL, ZU = sampler(rng_data, n, N)
        for m, name in enumerate(names):
            fn = METHODS[name][0]
            a = time.perf_counter()
            res = fn(Y, ZL, ZU, rng=np.random.default_rng(rng_alg.integers(2**32))) if getattr(fn, "needs_rng", False) else fn(Y, ZL, ZU)
            tim[m] += time.perf_counter() - a
            out[t - t0, m] = res
    return cid, t0, names, out, tim, sampler.truth


def grids(name):
    cells = []
    if name == "real":
        for d in ["galaxies", "forest", "alphafold", "gene_expression", "census_income", "census_healthcare", "census_education"]:
            for v in (["raw", "logit"] if d in S.CLASSIF else ["raw"]):
                for n in NS:
                    cells.append((("pool", d, v), n, N_UNLAB))
        for sh in ["noshift", "shift"]:
            for n in [100, 500, 2000]:
                cells.append((("plankton", sh), n, N_UNLAB))
    elif name == "synth":
        for g in [0, 0.25, 0.5, 1, 2]:
            for n in NS:
                cells.append((("nonlin", g), n, N_UNLAB))
        for N in [100, 300, 1000, 10000, 100000]:
            cells.append((("nonlin", 1), 300, N))
        for ab in [(0, 0), (0.5, 0), (1, 0), (0, 0.7), (0.5, 0.7)]:
            for n in [100, 300, 1000]:
                cells.append((("extra",) + ab, n, N_UNLAB))
        for n in NS:
            cells.append((("binpred",), n, N_UNLAB))
        for mg in [(0.5, 0), (0.5, 1), (1, 1)]:
            for n in [100, 500, 2000]:
                cells.append((("covshift",) + mg, n, N_UNLAB))
    elif name.startswith("followup"):
        # post hoc follow-up: ALL cells of the real and synthetic grids (addendum F extended the 119 cells of addendum E)
        cells = grids("real") + grids("synth")
    elif name == "protocol":
        # appendix robustness check: ppi-python tutorial protocol (labelled without replacement, N = M - n)
        for d, v in [("galaxies", "raw"), ("galaxies", "logit"), ("forest", "raw"), ("alphafold", "raw"), ("alphafold", "logit"),
                     ("gene_expression", "raw")]:
            M = len(S._load(d)["Y"])
            for n in [100, 500, 1000]:
                cells.append((("poolrest", d, v), n, M - n))
    elif name == "pilot":
        cells = [(("pool", "galaxies", "raw"), 100, N_UNLAB), (("pool", "census_income", "raw"), 500, N_UNLAB),
                 (("nonlin", 1), 200, N_UNLAB), (("extra", 0.5, 0.7), 200, N_UNLAB), (("pool", "forest", "logit"), 1000, N_UNLAB)]
    else:
        raise ValueError(name)
    return cells


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("grid")
    ap.add_argument("--R", type=int, default=2000)
    ap.add_argument("--workers", type=int, default=36)
    ap.add_argument("--chunk", type=int, default=50)
    ap.add_argument("--out", default=None)
    ap.add_argument("--seed", type=int, default=None, help="override BASE_SEED (follow-up grids use a fresh one)")
    a = ap.parse_args()
    global METHODS, BASE_SEED
    if a.seed is not None:
        BASE_SEED = a.seed
    if a.grid.startswith("followup"):
        METHODS = METHODS_FOLLOWUP
    out_dir = a.out or f"/work/results/{a.grid}"
    os.makedirs(out_dir, exist_ok=True)
    cells = [c for c in grids(a.grid) if not os.path.exists(f"{out_dir}/{cell_id(*c)}.npz")]
    print(f"{len(cells)} cells to run, R={a.R}", flush=True)
    # longest-first: cost proxy = n and presence of cross-fitted GBM
    def cost(c):
        s = S.make(c[0]); return (3.0 if s.has_X else 1.0) * (c[1] + 200)
    cells.sort(key=cost, reverse=True)
    tasks = [(c[0], c[1], c[2], t0, min(t0 + a.chunk, a.R)) for c in cells for t0 in range(0, a.R, a.chunk)]
    buf, timing, truth, names_of = {}, {}, {}, {}
    nchunks = {cell_id(*c): len(range(0, a.R, a.chunk)) for c in cells}
    t_start = time.time()
    done = 0
    with mp.Pool(a.workers) as pool:
        for cid, t0, names, out, tim, tr in pool.imap_unordered(run_chunk, tasks):
            buf.setdefault(cid, {})[t0] = out
            timing[cid] = timing.get(cid, 0) + tim
            truth[cid], names_of[cid] = tr, names
            done += 1
            if len(buf[cid]) == nchunks[cid]:
                arr = np.concatenate([buf[cid][k] for k in sorted(buf[cid])])
                np.savez_compressed(f"{out_dir}/{cid}.npz", theta=arr[:, :, 0], lo=arr[:, :, 1], hi=arr[:, :, 2],
                                    methods=np.array(names), truth=truth[cid], seconds_per_method=timing[cid], R=a.R)
                del buf[cid]
                print(f"[{time.time() - t_start:7.0f}s] done {cid} ({done}/{len(tasks)} chunks)", flush=True)


if __name__ == "__main__":
    main()
