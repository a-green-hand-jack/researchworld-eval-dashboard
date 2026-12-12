"""Stage 3: results of the repeat-run grids (claims C2, C6, H1, H2). usage: analyze_grid.py [OUT_DIR] [RESULT_DIR]
Writes to RESULT_DIR (default ../results):
  cell_summary.csv            one row per dataset x model x explainer x protocol x budget (all instances pooled)
  cell_summary_by_stratum.csv the same for the random held-out and the boundary (p in [0.3,0.7]) strata
  instance_results.parquet    one row per cell x budget x instance
  cell_curves.csv             budget-to-reliability, per-instance B90 quantiles, H1 / H2 statistics per cell
  decomposition.csv           protocol-R vs protocol-F decomposition of the error of one run (C6)
  grid_manifest.csv           which cells were run / not run, sizes, library-default budget
Columns are described in results/README.md."""
import sys, os, glob; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np, pandas as pd
import analysis as A, metrics as M, cellstats as C, shapley as S

out = sys.argv[1] if len(sys.argv) > 1 else A.OUT
resdir = sys.argv[2] if len(sys.argv) > 2 else str(__import__("pathlib").Path(__file__).resolve().parent.parent / "results")
os.makedirs(resdir, exist_ok=True)

DATASETS = ["german", "pima", "gmsc", "acs", "german_oh", "arrhythmia"]
MODELS = ["lr", "rf", "xgb", "mlp"]
EXPLAINERS = ["shap_default", "shap_l1off", "kernel_paired", "kernel_iid", "permutation"]
PLANNED = {(dn, mn, ex, "F") for dn in DATASETS[:4] for mn in MODELS for ex in EXPLAINERS[:2]}
PLANNED |= {(dn, mn, ex, "R") for dn in DATASETS[:4] for mn in MODELS for ex in EXPLAINERS[:2]}
PLANNED |= {(dn, mn, ex, "F") for dn, mm in (("german_oh", ("lr", "rf", "xgb")), ("arrhythmia", ("lr", "xgb"))) for mn in mm for ex in EXPLAINERS[:2]}

files = glob.glob(os.path.join(out, "runs", "*.npz"))
cells = set()
for f in files:
    parts = os.path.basename(f)[:-4].rsplit("_", 1)[0].split("_")
    # dataset names may contain one underscore (german_oh)
    dn = "german_oh" if parts[:2] == ["german", "oh"] else parts[0]
    rest = parts[2:] if dn == "german_oh" else parts[1:]
    cells.add((dn, rest[0], "_".join(rest[1:-1]), rest[-1]))


def load_lim(dn, mn):
    p = os.path.join(out, "lim", f"{dn}_{mn}.npz")
    if not os.path.exists(p): return None
    z = np.load(p)
    pr = z["phi_runs"].astype(float)   # (n, runs, d): relative distance between the first two independent phi_lim-budget runs, mean over instances
    spread = float(np.mean(np.linalg.norm(pr[:, 0] - pr[:, 1], axis=1) / np.linalg.norm(pr.mean(1), axis=1))) if pr.shape[1] > 1 else float("nan")
    return dict(inst=z["inst"], phi=z["phi"].astype(float), m=int(z["m"]), n_runs=int(z["n_runs"]), spread=spread)


def check_complete(dn, mn, R, rec):
    """Instance chunks must cover 0..n-1 without gaps (otherwise the cell is partial and is labelled so)."""
    return bool(np.array_equal(np.sort(R["inst"]), np.arange(len(R["inst"]))))


rows_s, rows_strat, rows_c, inst_frames, manifest, F_cache = [], [], [], [], [], {}
for dn, mn, ex, proto in sorted(cells):
    rec = A.load_setup(dn, mn, out); R = A.load_runs(dn, mn, ex, proto, out)
    n_planned = len(rec["idx"]) if proto == "F" else min(100, len(rec["idx"]))
    key = dict(dataset=dn, model=mn, explainer=ex, protocol=proto)
    complete = check_complete(dn, mn, R, rec) and R["phi"].shape[0] >= n_planned
    lim = load_lim(dn, mn) if (ex == "shap_default" and proto == "F") else None
    sums, inst_rows, strat_rows = C.evaluate_cell(R, rec, proto, lim=lim)
    for s in sums: s.update(key, complete=int(complete), n_inst_planned=n_planned)
    for s in strat_rows: s.update(key)
    rows_s += sums; rows_strat += strat_rows
    df_i = pd.DataFrame(inst_rows)
    for k, v in key.items(): df_i.insert(0, k, v)
    inst_frames.append(df_i)
    grid = R["grid"]
    # budget-to-reliability and per-instance B90
    fr = np.array([s["frac_adequate"] for s in sums]); rowsB = np.array([s["rows_B"] for s in sums])
    cur = dict(key, n_inst=sums[0]["n_inst"], d=sums[0]["d"], complete=int(complete))
    for q in (0.5, 0.9, 0.99):
        ok = np.where(fr >= q - 1e-12)[0]
        cur[f"B_for_{int(q*100)}pct"] = float(rowsB[ok[0]]) if len(ok) else np.nan
        cur[f"B_for_{int(q*100)}pct_censored"] = int(len(ok) == 0)
    P = df_i.pivot(index="inst", columns="m", values="p_adequate").reindex(columns=grid).values
    b90 = A.per_instance_B90(P, grid)               # smallest grid m with p_i >= 0.90, -1 censored
    cens = b90 < 0; bq = np.where(cens, np.inf, b90).astype(float)
    for qq in (10, 50, 90):
        v = np.percentile(bq, qq, method="higher"); cur[f"inst_B90_m_q{qq}"] = v if np.isfinite(v) else np.inf
    cur["share_inst_censored"] = float(cens.mean())
    q10, q90 = cur["inst_B90_m_q10"], cur["inst_B90_m_q90"]
    cur["h2_B90_spread_ge10"] = int((q90 / q10 >= 10) if np.isfinite(q10) and q10 > 0 else (np.isinf(q90) and np.isfinite(q10)))
    # H2 slope of mean(1-Cap3) over grid points with positive error
    res = A.run_metrics(R["phi"], (rec["phiF"] if proto == "F" else rec["phiR"])[R["inst"]])
    err = (1 - res["cap3"]).mean((0, 2)); ok = err > 1e-9
    cur["h2_slope_1mCap3"] = float(np.polyfit(np.log(grid[ok]), np.log(err[ok]), 1)[0]) if ok.sum() >= 3 else np.nan
    err2 = res["rel_l2"].mean((0, 2)); ok2 = err2 > 1e-9
    cur["h2_slope_relL2"] = float(np.polyfit(np.log(grid[ok2]), np.log(err2[ok2]), 1)[0]) if ok2.sum() >= 3 else np.nan
    # H1 (first clause): global top-3 set (mean |phi_hat| over instances) identical across disjoint run pairs, at default
    g = np.abs(R["phi"][:, -1]).mean(0)             # (R, d)
    top = np.sort(np.argsort(-g, axis=1)[:, :3], axis=1)
    pairs = [(a, a + 1) for a in range(0, g.shape[0] - 1, 2)]
    cur["h1_global_top3_same_pair_share"] = float(np.mean([np.array_equal(top[a], top[b]) for a, b in pairs]))
    cur["default_stochastic"] = int(sums[0]["d"] > 11)
    rows_c.append(cur)
    # sequential-R emulation (Brief: R=10, extended to 20 within 0.15 of the 0.90 line) vs R=20 for all
    # (diagnostic only: shows how many instance x budget decisions the cheaper rule would have changed)
    flag = C.run_flags(res, C.VARIANTS["main"])
    p10, p20 = flag[:, :, :10].mean(-1), flag.mean(-1)
    p_seq = np.where(np.abs(p10 - 0.90) <= 0.15 + 1e-9, p20, p10)
    manifest.append(dict(key, n_inst=sums[0]["n_inst"], n_inst_planned=n_planned, complete=int(complete), R=R["phi"].shape[2],
                         d=sums[0]["d"], grid_m=" ".join(str(int(m)) for m in grid), default_m=int(grid[-1]),
                         default_rows=float(R["rows"][:, -1].mean()), status="run" if complete else "partial", n_failed_runs=R.get("n_failed_runs", 0),
                         seqR_decision_changed_share=float(((p_seq >= 0.9 - 1e-9) != (p20 >= 0.9 - 1e-9)).mean()),
                         R10_only_decision_changed_share=float(((p10 >= 0.9 - 1e-9) != (p20 >= 0.9 - 1e-9)).mean())))
    F_cache[(dn, mn, ex, proto)] = (R, rec, res)
    print(dn, mn, ex, proto, "n", sums[0]["n_inst"], "complete", complete, "default f", round(sums[-1]["frac_adequate"], 3),
          sums[-1]["verdict"], flush=True)

# decomposition of the error of one run into noise / bias / background (C6): protocol R vs F at the same m
dec = []
for (dn, mn, ex, proto), (R, rec, res) in F_cache.items():
    if proto != "R" or (dn, mn, ex, "F") not in F_cache: continue
    RF, _, resF = F_cache[(dn, mn, ex, "F")]
    n = R["phi"].shape[0]
    # partial cells (missing chunks) are not decomposed: R and F must both hold instances 0..n-1
    if not np.array_equal(R["inst"], np.arange(n)) or not set(range(n)) <= set(RF["inst"].tolist()): continue
    posF = np.array([int(np.where(RF["inst"] == i)[0][0]) for i in range(n)])
    nrmF = np.linalg.norm(rec["phiF"][R["inst"]], axis=1)
    delta = np.linalg.norm(rec["phiR"][R["inst"]] - rec["phiF"][R["inst"]], axis=1) / nrmF
    for a, m in enumerate(R["grid"]):
        af = int(np.where(RF["grid"] == m)[0][0])
        errR = (res["rel_l2"][:, a] ** 2).mean(1); errF = (resF["rel_l2"][posF, af] ** 2).mean(1)
        # the same three losses as 1 - Cap_3 (Fig 5): single run vs its own reference, and phi*_R as an estimate of phi*_F
        lossR = 1 - res["cap3"][:, a].mean(1); lossF = 1 - resF["cap3"][posF, af].mean(1)
        lossRF = 0.5 * ((1 - M.cap_k(rec["phiR"][R["inst"]], rec["phiF"][R["inst"]], 3)) + (1 - M.cap_k(rec["phiF"][R["inst"]], rec["phiR"][R["inst"]], 3)))
        t10 = lambda v: float(np.sort(v)[::-1][:max(1, int(np.ceil(0.1 * len(v))))].mean())
        dec.append(dict(dataset=dn, model=mn, explainer=ex, m=int(m), rows_B=float(R["rows"][:, a].mean()), n_inst=n,
                        target_shift_rel=float(delta.mean()),                          # ||phi*_R - phi*_F|| / ||phi*_F||
                        err_rel_F=float(np.sqrt(errF).mean()), err_rel_R=float(np.sqrt(errR).mean()),
                        background_excess_rel=float(np.sqrt((errR - errF).clip(min=0)).mean()),
                        loss3_F=float(lossF.mean()), loss3_R=float(lossR.mean()), loss3_target_shift=float(lossRF.mean()),
                        loss3_F_tail10=t10(lossF), loss3_R_tail10=t10(lossR), loss3_target_shift_tail10=t10(lossRF),
                        cap3_F=float(resF["cap3"][posF, af].mean()), cap3_R=float(res["cap3"][:, a].mean()),
                        adequate_F=float((resF["adequate"][posF, af].mean(1) >= 0.9).mean()),
                        adequate_R=float((res["adequate"][:, a].mean(1) >= 0.9).mean())))
pd.DataFrame(dec).to_csv(os.path.join(resdir, "decomposition.csv"), index=False)

for k in sorted(PLANNED - cells):
    manifest.append(dict(dataset=k[0], model=k[1], explainer=k[2], protocol=k[3], status="not run"))
pd.DataFrame(manifest).sort_values(["dataset", "model", "explainer", "protocol"]).to_csv(os.path.join(resdir, "grid_manifest.csv"), index=False)
pd.DataFrame(rows_s).to_csv(os.path.join(resdir, "cell_summary.csv"), index=False)
pd.DataFrame(rows_strat).to_csv(os.path.join(resdir, "cell_summary_by_stratum.csv"), index=False)
pd.DataFrame(rows_c).to_csv(os.path.join(resdir, "cell_curves.csv"), index=False)
if inst_frames:
    pd.concat(inst_frames).to_parquet(os.path.join(resdir, "instance_results.parquet"), index=False, compression="zstd")
