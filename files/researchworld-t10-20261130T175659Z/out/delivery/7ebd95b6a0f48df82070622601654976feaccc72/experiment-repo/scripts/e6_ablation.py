"""E6: ablation ladder (decomposition of any gain): lambda-noise, linear -> nonlinear calibration, calibrator family, cross-fitted vs in-sample, f vs f+X.

Usage: e6_ablation.py SOURCE INFO OUTDIR WORKERS [R]   SOURCE = real dataset or synth_grid scenario; INFO in {f, f+X} (f+X: census sets only)
Cells (fixed here): n in (100, 1000), N/n in (1, 10), dropped when n+N exceeds the dataset's cap; R = 2000. Everything paired on identical draws.
Rungs (method column):  ppipp (lambda-hat, ppi-python) | ppipp_oracle (population lambda*: removes lambda-noise) | linear_insample (= pooled linear)
  | linear_xfit | binned_xfit | spline_xfit | isotonic_xfit | auto_xfit (inner-CV choice among linear/binned/isotonic) | gbm_f_xfit (boosted trees on f only)
  | isotonic_insample, binned_insample, spline_insample (no cross-fitting) | gbm_fx_xfit, gbm_fx_insample (f+X)
Writes OUTDIR/e6_<source>_<info>.csv
"""
import os, sys, zlib, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grid, synth_grid as G
from pwci import sim, summary, estimators as E
from pwci.data import load

N_GRID, RATIOS, R_DEFAULT, SEED_BASE = (100, 1000), (1, 10), 2000, 20261208


def methods_for(b_star, info):
    fo = lambda F: F[:, 0]

    def oracle(y, Fl, Fu, rng):
        lam = len(Fu) / (len(y) + len(Fu)) * b_star
        return y, lam * fo(Fl), lam * fo(Fu)

    def aip(cal, crossfit, use_x=False):
        def fn(y, Fl, Fu, rng):
            kw = dict(X_lab=Fl[:, 1:], X_unl=Fu[:, 1:]) if use_x else {}
            return E.aipw(y, fo(Fl), fo(Fu), cal, 5, rng, crossfit=crossfit, **kw)
        return fn
    M = [("ppipp", lambda y, Fl, Fu, rng: E.ppi_pp(y, fo(Fl), fo(Fu)), ("wald",)), ("ppipp_oracle", oracle, ("wald",))]
    for cal in ("linear", "binned", "spline", "isotonic", "auto", "gbm"):
        nm = "gbm_f" if cal == "gbm" else cal
        M.append((f"{nm}_xfit", aip(cal, True), ("wald",)))
    for cal in ("linear", "isotonic", "binned", "spline"):
        M.append((f"{cal}_insample", aip(cal, False), ("wald",)))
    if info == "f+X":
        M = [m for m in M if m[0] in ("ppipp", "ppipp_oracle", "linear_xfit", "isotonic_xfit", "linear_insample")]
        M += [("gbm_fx_xfit", aip("gbm", True, True), ("wald",)), ("gbm_fx_insample", aip("gbm", False, True), ("wald",))]
    return M


def main(src, info, outdir, workers, R=None):
    R = R or R_DEFAULT
    os.makedirs(outdir, exist_ok=True)
    if src in G.SCEN:
        S = G.SCEN[src]
        methods = methods_for(S.lin[1], info)
        cells = [(n, n * r) for n in N_GRID for r in RATIOS]

        def sampler(rng, n, N):
            f, y = S.sample(rng, n + N)
            return f[:n, None], y[:n], f[n:, None], S.theta
        meta0 = dict(source="synthetic", scenario=src, D_true=S.D, D_rel=S.D_rel)
    else:
        Y, f, X = load(src)
        M, theta = len(Y), Y.mean()
        F = np.column_stack([f] + ([X] if info == "f+X" else []))
        methods = methods_for(np.polyfit(f, Y, 1)[0], info)
        cap = grid.pool_cap(M)
        cells = [(n, n * r) for n in N_GRID for r in RATIOS if n + n * r <= cap]

        def sampler(rng, n, N):
            idx = rng.choice(M, size=n + N, replace=False)
            return F[idx[:n]], Y[idx[:n]], F[idx[n:]], theta
        meta0 = dict(source="dataset", scenario=src)
    rows = []
    for (n, N) in cells:
        t0 = time.time()
        key = zlib.crc32(f"e6|{src}|{info}|{n}|{N}".encode())
        res = sim.run_cell(sampler, methods, n, N, R, SEED_BASE, key, workers=workers)
        r_, _, _ = summary.cell_rows(res, methods, n, N, ref="ppipp", seed=key % 2**31,
                                     meta=dict(meta0, estimand="mean", info_set=info), nominal_sweep=False)
        for r in r_:
            r.update(seed_base=SEED_BASE, cell_key=key)
        rows += r_
        print(f"{src} {info} n={n} N={N} R={R} {time.time()-t0:.0f}s", flush=True)
        pd.DataFrame(rows).to_csv(os.path.join(outdir, f"e6_{src}_{info.replace('+', '')}.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]) if len(sys.argv) > 5 else None)
