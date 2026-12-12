"""SNIPE(1), SNIPE(2) and Hajek q = 1 against the Chin regression, per cell, from the light replay (`scripts/grid.py runN`, same graph draws and
assignments as the run it replays, bit-identical DM / Hajek / Chin; checked by check_rerun.py).
    python analysis/snipe_cells.py RAWN_DIR OUTDIR RAWD_DIR RAWC_DIR
writes OUTDIR/snipe_cells.parquet   one row per (run, mechanism, s, noise multiple m in 0.25, 0.5, 1): bias, MC interval, SD, RMSE and defined share of dm,
                                    hajek75, hajek100, chin, snipe1, snipe2, the exact expected SNIPE bias (mean over graph draws), the paired
                                    SNIPE - Chin bias difference, the paired log RMSE ratio to Chin, the corner-cell sizes N1, N0 (expected, from the
                                    realised degrees) and observed, and the quantities of the crossover prediction
        OUTDIR/snipe_graph_ss.parquet  per (run, column, graph draw) sums of squared errors at m = 0.5 for the paired two-stage bootstrap
`set` of a run: `original` (run is in RAWD_DIR: the frozen grid and its extensions, exploratory after results), `confirmatory` (run is in RAWC_DIR),
`fine` (the rest of RAWN_DIR: the s, p, convex-mirror and low-share runs). Under cluster designs slot 0 of the SNIPE arrays is the clustered SNIPE(1)
(units = the clusters touched by the closed neighbourhood), slot 1 is empty; the exact expected bias is only for Bernoulli designs."""
import glob
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import agg  # noqa: E402
from gate.sim import EI  # noqa: E402

MS = (0.25, 0.5, 1.0)
EST = ("dm", "hajek75", "hajek100", "chin")


def series(run, j, m):
    """normalised errors (G, R) of every estimator in EST and of snipe1, snipe2 at column j and noise multiple m"""
    o, G, R = run.o, run.G, run.R
    out = {e: run.err(e, j, m) for e in EST}
    sd = np.repeat(run.sd[:, j], R)
    tau = run.tau[:, j][:, None]
    for b, name in enumerate(("snipe1", "snipe2")):
        x = (o["sn_sig"][:, b, j].astype(np.float64) + m * sd * o["sn_nz"][:, b, j].astype(np.float64)).reshape(G, R)
        out[name] = (x - tau) / tau
    return out


def mcse(st, k="bias"):
    return (st[k + "_hi"] - st[k + "_lo"]) / 3.92


def main(rawN, outdir, rawD, rawC):
    os.makedirs(outdir, exist_ok=True)
    ids_D = {os.path.basename(f)[:-4] for f in glob.glob(os.path.join(rawD, "*.pkl"))}
    ids_C = {os.path.basename(f)[:-4] for f in glob.glob(os.path.join(rawC, "*.pkl"))}
    rows, gss = [], []
    for f in sorted(glob.glob(os.path.join(rawN, "*.pkl"))):
        run = agg.Run(f)
        if "sn_sig" not in run.o:
            continue
        o, cfg, G, R = run.o, run.cfg, run.G, run.R
        gm = o["gmeta"]
        design = cfg.get("design", "bern")
        setname = "confirmatory" if run.id in ids_C else "original" if run.id in ids_D else "fine"
        cn = o["corner_n"].reshape(G, R, 4)
        base = dict(run_id=run.id, set=setname, graph=cfg["family"], n=int(np.mean([x["n"] for x in gm])), d_target=cfg["d"], d=float(np.mean([x["dbar"] for x in gm])),
                    p=cfg["p"], design=design, edge_noise_q=cfg.get("q_edge", 0.0), baseline=cfg.get("base", "iid"), G=G, R=R,
                    N1=float(np.mean([x["N1"] for x in gm])), N0=float(np.mean([x["N0"] for x in gm])),
                    corner_t_obs=float(cn[:, :, 0].mean()), corner_c_obs=float(cn[:, :, 1].mean()),
                    share_corner_empty=float(((cn[:, :, 0] == 0) | (cn[:, :, 1] == 0)).mean()))
        for j, (mname, s) in enumerate(run.cols):
            tau = float(run.tau[:, j].mean())
            cv = o["corner_var"][:, :, j].reshape(G, R, 2).astype(np.float64)
            cvm = float(np.nanmean(cv)) if np.isfinite(cv).any() else np.nan       # variance of the noise-free outcome inside a corner cell
            snexp = np.nanmean(o["sn_exp"][:, :, j], axis=0) if np.isfinite(o["sn_exp"][:, :, j]).any() else np.array([np.nan, np.nan])
            for m in MS:
                x = series(run, j, m)
                row = dict(base, cell_id=f"{run.id}|{mname}|{s}|{m}", mechanism=mname, s=s, sigma=m, sigma_abs=float(m * run.sd[:, j].mean()), tau=tau)
                for e, v in x.items():
                    st = agg.metrics(v, seed=j * 1000 + int(m * 100)) if not np.all(np.isnan(v)) else None
                    if st is None:
                        continue
                    for k in ("bias", "sd", "rmse"):
                        row[f"{e}_{k}"] = st[k]
                        row[f"{e}_{k}_lo"], row[f"{e}_{k}_hi"] = st[k + "_lo"], st[k + "_hi"]
                    row[f"{e}_bias_mcse"] = mcse(st)
                    row[f"{e}_defined"] = st["defined"]
                row["snipe1_exact_bias"], row["snipe2_exact_bias"] = float(snexp[0]), float(snexp[1])
                # paired differences / ratios against Chin (same draws; draws where either is undefined are dropped from both)
                for e in ("snipe1", "snipe2", "hajek100", "dm"):
                    if np.all(np.isnan(x[e])) or np.all(np.isnan(x["chin"])):
                        continue
                    ok = ~(np.isnan(x[e]) | np.isnan(x["chin"]))
                    d = np.where(ok, x[e] - x["chin"], np.nan)
                    st = agg.metrics(d, seed=j + 7)
                    row[f"{e}_minus_chin_bias"], row[f"{e}_minus_chin_bias_lo"], row[f"{e}_minus_chin_bias_hi"] = st["bias"], st["bias_lo"], st["bias_hi"]
                    row[f"{e}_minus_chin_bias_mcse"] = mcse(st)
                    lr = agg.log_ratio(x[e], x["chin"], seed=j)
                    if lr is not None:
                        row[f"{e}_logratio_chin"], row[f"{e}_logratio_chin_lo"], row[f"{e}_logratio_chin_hi"] = lr
                # crossover quantities (Bernoulli, normalised by tau): Hajek q=1 variance sigma_c^2 (1/N1 + 1/N0) / tau^2 against the Chin MSE
                noise_c = float(((m * run.sd[:, j]) ** 2)[:, None].repeat(R, 1).mean())
                sigc2 = cvm + noise_c
                row["sigma_c2_signal"], row["sigma_c2"] = cvm, sigc2
                row["hajek100_pred_var"] = sigc2 * (1 / row["N1"] + 1 / row["N0"]) / tau ** 2 if np.isfinite(sigc2) else np.nan
                wn2c = o["wn2"][:, EI["chin"], j].astype(np.float64).reshape(G, R)
                wh = o["wn2"][:, EI["hajek100"], j].astype(np.float64)
                row["hajek100_wn2"] = float(np.nanmean(wh)) if np.isfinite(wh).any() else np.nan       # ||w||^2 of the realised Hajek weights (1/n_eff over both arms)
                row["hajek100_pred_var_kish"] = sigc2 * row["hajek100_wn2"] / tau ** 2 if np.isfinite(sigc2) else np.nan
                row["chin_noise_var"] = float((((m * run.sd[:, j]) ** 2)[:, None] * wn2c).mean() / tau ** 2)
                row["chin_pred_mse"] = row["chin_bias"] ** 2 + row["chin_noise_var"]
                rows.append(row)
                if m == 0.5:
                    for g in range(G):
                        r = dict(run_id=run.id, column=j, mechanism=mname, s=s, g=g)
                        okh = ~(np.isnan(x["hajek100"][g]) | np.isnan(x["chin"][g]))
                        r["n"] = R
                        for e in ("snipe1", "snipe2", "chin"):
                            r["e2_" + e] = float(np.sum(x[e][g] ** 2))
                        r["n_h"] = int(okh.sum())
                        r["e2_hajek100"] = float((x["hajek100"][g][okh] ** 2).sum())
                        r["e2_chin_h"] = float((x["chin"][g][okh] ** 2).sum())
                        gss.append(r)
        print("done", run.id, flush=True)
    pd.DataFrame(rows).to_parquet(os.path.join(outdir, "snipe_cells.parquet"))
    pd.DataFrame(gss).to_parquet(os.path.join(outdir, "snipe_graph_ss.parquet"))


if __name__ == "__main__":
    main(*sys.argv[1:5])
