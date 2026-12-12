"""Exploratory additions asked after the final pass (experiment-repo#8 d >= 32 variant, #9); none is a frozen statistic and none changes a frozen verdict.
usage: python -m analysis.requests_rev21b --runs tables/runs.csv --out DIR [--reps 1000] [--only contrast,delta32,power]
  contrast  Delta(E_fit - E_val) = (E_fit - E_val)_std - (E_fit - E_val)_ws on the matched ws/std cells (same d, same n, same seeds 3000-3005, paired-seed resampling), with E_fit = -slope of ln t_train99 on ln d,
            E_val = -slope of ln t_val95 on ln d (n fixed effect), for both t_val95 forms of claims_v2b (non-D runs; cell KM median), v2b cells (n in WS_N_V2B) and extended cells (WS_N_EXT).
            On the same bootstrap draws: delta_std - delta_ws (n_hi ~ d^delta, all widths, matched grid) for the extended cells (3 n values cannot bracket the boundary).
  delta32   delta_ws - delta_std on the matched cells for d >= 32 only.
  power     what mean dP = P_ws - P_std C10b could detect: parametric simulation from the observed per-cell P of the cells the C10b statistic uses (unsaturated by the observed P); see simulate_power."""
import argparse, json, os
import numpy as np, pandas as pd
from analysis.boundaries import delta_runs
from analysis.claims_v2b import arms, resample_paired, slope_fe, cellkm_slope, ci, WS_D
from analysis.claims_v2c import WS_N_EXT, WS_N_V2B, dP_stats


def contrast(R, reps, rng):
    out = {}
    fits = {"nonD": lambda z: slope_fe(z[(z.D95_theta10 == 0) & z.t_val95.notna()], "t_val95"), "cellKM": cellkm_slope}
    fit = lambda z: slope_fe(z[z.t_train99.notna()], "t_train99")
    for lab, ns in (("v2b_cells", WS_N_V2B), ("extended_cells", WS_N_EXT)):
        A = arms(R, ns); w = A["ws"][A["ws"].n_train.isin(ns)]; s = A["std_ws_cells"][A["std_ws_cells"].n_train.isin(ns)]
        def stat(bw, bs):
            r = {"E_fit_std": -fit(bs), "E_fit_ws": -fit(bw)}
            for k, f in fits.items():
                r[f"E_val_std_{k}"] = -f(bs); r[f"E_val_ws_{k}"] = -f(bw)
                r[f"ratio_gap_std_{k}"] = r[f"E_fit_std"] - r[f"E_val_std_{k}"]; r[f"ratio_gap_ws_{k}"] = r["E_fit_ws"] - r[f"E_val_ws_{k}"]
                r[f"contrast_{k}"] = r[f"ratio_gap_std_{k}"] - r[f"ratio_gap_ws_{k}"]
            if lab == "extended_cells":
                dw, dsd = delta_runs(bw)[0], delta_runs(bs)[0]; r["delta_std"], r["delta_ws"], r["delta_std_minus_ws"] = dsd, dw, dsd - dw
            return r
        est = stat(w, s); B = {k: [] for k in est}
        for _ in range(reps):
            r = stat(*resample_paired([w, s], rng))
            for k in est: B[k].append(r[k])
        out[lab] = {k: dict(est=v, ci=list(ci(B[k]))) for k, v in est.items()}; out[lab]["n_values"] = list(ns)
    return out


def delta32(R, reps, rng):
    A = arms(R, WS_N_EXT); w = A["ws"]; s = A["std_ws_cells"]; w, s = w[w.d_model >= 32], s[s.d_model >= 32]
    est = (delta_runs(w), delta_runs(s)); b = [[], [], []]
    for _ in range(reps):
        bw, bs = resample_paired([w, s], rng); x, y = delta_runs(bw)[0], delta_runs(bs)[0]; b[0].append(x); b[1].append(y); b[2].append(x - y)
    return dict(delta_ws=est[0][0], delta_ws_ci=list(ci(b[0])), delta_std=est[1][0], delta_std_ci=list(ci(b[1])), diff=est[0][0] - est[1][0], diff_ci=list(ci(b[2])),
                n_cross_d=[est[0][1], est[1][1]], d=sorted(set(w.d_model)), n_values=list(WS_N_EXT))


def simulate_power(R, ns, rng, sims=1000, boots=400, deltas=np.arange(0.0, 0.62, 0.025)):
    """cells = the (d, n) cells of the matched design (n in ns) with P_ws or P_std strictly between .05 and .95 (the cells of the C10b statistic; same selection rule as claims_v2c.dP_stats).
    True P_std per cell = observed P_std; true P_ws = clip(P_std + delta, 0, 1) (a common shift, + and - sides). Per simulated data set: n_seeds independent Bernoulli draws per cell and arm, the C10b statistic = mean over cells of
    (P_ws_hat - P_std_hat), paired-seed bootstrap CI (the seed index drawn once per cell and shared by the arms, as in the real analysis; the simulated arms are independent, the real ones share seeds,
    so the simulated power is conservative where seeds correlate the arms). Power = share of data sets whose 95 % CI excludes 0. Cells: the observed selection, fixed."""
    A = arms(R, ns); w = A["ws"][A["ws"].n_train.isin(ns)]; s = A["std_ws_cells"][A["std_ws_cells"].n_train.isin(ns)]
    Pw = w.groupby(["d_model", "n_train"]).D95_theta10.apply(lambda z: z.astype(float).mean()); Ps = s.groupby(["d_model", "n_train"]).D95_theta10.apply(lambda z: z.astype(float).mean())
    Ns = w.groupby(["d_model", "n_train"]).size()
    j = pd.concat([Pw.rename("w"), Ps.rename("s"), Ns.rename("k")], axis=1).dropna()
    sel = ((j.w > .05) & (j.w < .95)) | ((j.s > .05) & (j.s < .95)); j = j[sel] if sel.sum() >= 6 else j
    ps = j.s.to_numpy(); k = int(j.k.min()); nc = len(j)
    res = []
    for sign in (+1, -1):
        for dl in deltas:
            if sign == -1 and dl == 0: continue
            pw = np.clip(ps + sign * dl, 0, 1); hit = 0
            for _ in range(sims):
                xw = (rng.random((nc, k)) < pw[:, None]).astype(float); xs = (rng.random((nc, k)) < ps[:, None]).astype(float)
                idx = rng.integers(0, k, (boots, nc, k)); cell = np.arange(nc)[None, :, None]
                bd = (xw[cell, idx].mean(2) - xs[cell, idx].mean(2)).mean(1)
                lo, hi = np.percentile(bd, [2.5, 97.5]); hit += (lo > 0) or (hi < 0)
            res.append(dict(shift=sign * float(dl), mean_dP_true=float(np.mean(pw - ps)), power=hit / sims))
    pos = [r for r in res if r["shift"] > 0 and r["power"] >= 0.8]; neg = [r for r in res if r["shift"] < 0 and r["power"] >= 0.8]
    return dict(n_cells=nc, n_seeds=k, n_values=list(ns), sims=sims, boots=boots, curve=res,
                smallest_shift_power_ge_0p8_up=(min(pos, key=lambda r: r["shift"])["mean_dP_true"] if pos else None),
                smallest_shift_power_ge_0p8_down=(max(neg, key=lambda r: r["shift"])["mean_dP_true"] if neg else None),
                note="grid step 0.025 in the shift; mean_dP_true is the realized mean shift after clipping to [0,1]")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", default="tables/runs.csv"); ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=1000); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--only", default="contrast,delta32,power"); ap.add_argument("--sims", type=int, default=1000)
    a = ap.parse_args(); R = pd.read_csv(a.runs); rng = np.random.default_rng(a.seed); os.makedirs(a.out, exist_ok=True); res = {}; only = set(a.only.split(","))
    if "contrast" in only: res["contrast"] = contrast(R, a.reps, rng)
    if "delta32" in only: res["delta_ws_std_d_ge_32"] = delta32(R, a.reps, rng)
    if "power" in only: res["C10b_power"] = {"v2b_cells": simulate_power(R, WS_N_V2B, rng, a.sims), "extended_cells": simulate_power(R, WS_N_EXT, rng, a.sims)}
    json.dump(res, open(f"{a.out}/requests_rev21b_{'_'.join(sorted(only))}.json", "w"), indent=1, default=float); print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
