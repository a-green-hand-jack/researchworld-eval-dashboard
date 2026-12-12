"""Aggregate the real-arm replicate files (run_real.py) into the delivered tidy files (results/SCHEMA.md).
usage: analyze_real.py MODE 'GLOB/*.parquet' MATRIX.npz CONFIGS.json RESULTS_DIR [NREP]
  MODE main -> cells_real.csv, predictors_real.csv, pred_err_real.csv, truthboot_real.csv
  MODE head -> cells_real_head.csv (alpha 0.10 and 0.05, more replicates)
  MODE conc -> conclusions_real.csv
Invariant checks fail loudly: unique (cell, protocol, alpha, rep), every cell of run_real.cells(MODE) present with NREP replicates."""
import sys, os, glob, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze_synth as A, analyze_conc as AC
from run_real import cells, balanced_null, N_U, DEFAULT_NAME
from real_data import pools as cfg_pools

PRED = A.PRED; REDESIGN = A.REDESIGN
POOLDESC = {"A": "A: 72 prompt-grid configs (3 x ... instruction x cue), no demos", "B": "B: 80 LLM-proposed instruction suffixes", "C": "C: all 176 configs (A, demo-prefixed A, B)",
            "A0": "A0: equal-quality null built from A (per-item correct counts kept, config identity destroyed)", "B0": "B0: equal-quality null built from B"}
TRUTH_M = 3000

def load(pattern):
    fs = sorted(glob.glob(pattern)); return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True), fs

def check_raw(df, mode, nrep):
    cl = cells(mode); key = ["cell", "protocol", "alpha", "rep"]
    assert not df.duplicated(key).any(), "duplicate (cell, protocol, alpha, replicate) rows"
    assert set(df.cell) == set(range(len(cl))), f"cells present {df.cell.nunique()} of {len(cl)}"
    nr = df[df.protocol == "naive"].groupby(["cell", "alpha"]).rep.nunique(); assert (nr == nrep).all(), "replicates per cell differ from the design"
    meta = df.groupby("cell")[["pool", "proc", "n", "K"]].first()
    for i, c in enumerate(cl): assert (meta.loc[i, "pool"], meta.loc[i, "proc"], meta.loc[i, "n"], meta.loc[i, "K"]) == (c["pool"], c["proc"], c["n"], c["K"])

def cell_table(df):
    K = ["pool", "proc", "n", "K", "protocol", "alpha"]
    g = df.groupby(K)
    t = g.agg(n_reps=("point", lambda x: int(x.notna().sum())), bias=("err", "mean"), err_sd=("err", "std"), rmse=("err", lambda x: float(np.sqrt((x ** 2).mean()))),
              cov_k=("cover2", "sum"), cov_n=("cover2", "count"), cov1_k=("cover1", "sum"), cov1_n=("cover1", "count"), width_mean=("width2", "mean"),
              deployed_theta=("deployed_theta", "mean"), spread_sd=("spread_true", "mean"), K_eff=("Keff", "mean"), tau_hat=("tau", "mean"), se_sel=("se_sel", "mean"),
              best_theta=("best_theta", "mean"), cell=("cell", "first")).reset_index()
    h = 1.96 * t.err_sd / np.sqrt(t.n_reps); t["bias_lo"], t["bias_hi"] = t.bias - h, t.bias + h
    t["coverage2"] = t.cov_k / t.cov_n; ok = t.cov_n > 0; t.loc[ok, "cov2_lo"], t.loc[ok, "cov2_hi"] = A.wilson(t.cov_k[ok], t.cov_n[ok])
    t["coverage1"] = t.cov1_k / t.cov1_n; ok = t.cov1_n > 0; t.loc[ok, "cov1_lo"], t.loc[ok, "cov1_hi"] = A.wilson(t.cov1_k[ok], t.cov1_n[ok])
    nv = df[df.protocol == "naive"].groupby(["pool", "proc", "n", "K", "alpha"]).gap_naive.agg(["mean", "std", "size"]).reset_index()
    nv["gap_lo"] = nv["mean"] - 1.96 * nv["std"] / np.sqrt(nv["size"]); nv["gap_hi"] = nv["mean"] + 1.96 * nv["std"] / np.sqrt(nv["size"])
    t = t.merge(nv.rename(columns={"mean": "gap_mean"}).drop(columns=["std", "size"]), on=["pool", "proc", "n", "K", "alpha"], how="left", validate="m:1")
    t["arm"] = "real"; t["model"] = "Qwen2.5-1.5B-Instruct"; t["adaptive"] = t.proc.isin(["sh", "adaptive"]); t = t.rename(columns={"proc": "search_proc"})
    t["pool_desc"] = t.pool.map(POOLDESC); t["kind"] = np.where(t.protocol.isin(REDESIGN), "redesign", "post")
    t["n_search_used"] = t.n * t.protocol.map(REDESIGN).fillna(1.0); t["coverage_nominal"] = 1 - t.alpha
    t["target"] = "accuracy of the deployed config on the 3000 truth items T (positions 5000-7999 of data/item_order.npy), conditional on the search outcome"
    t["truth_m"] = TRUTH_M; t["truth_se"] = np.sqrt(t.deployed_theta * (1 - t.deployed_theta) / TRUTH_M)
    t["seed"] = "np.random.default_rng([cell, 31, mode_id]); cell = column `cell`"
    cols = ["arm", "pool", "pool_desc", "model", "search_proc", "adaptive", "n", "K", "protocol", "kind", "n_search_used", "n_reps", "seed", "cell", "alpha", "target", "truth_m", "truth_se",
            "bias", "bias_lo", "bias_hi", "rmse", "coverage_nominal", "coverage2", "cov2_lo", "cov2_hi", "coverage1", "cov1_lo", "cov1_hi", "width_mean", "deployed_theta",
            "gap_mean", "gap_lo", "gap_hi", "spread_sd", "K_eff", "tau_hat", "se_sel", "best_theta"]
    t = t[cols]; assert not t.duplicated(["pool", "search_proc", "n", "K", "protocol", "alpha"]).any(); return t

def predictor_table(df):
    d = df[(df.protocol == "naive") & (df.alpha == df.alpha.max())]
    t = d.groupby(["pool", "proc", "n", "K"]).agg(gap=("gap_naive", "mean"), gap_sd=("gap_naive", "std"), n_reps=("gap_naive", "size"), pred_iid=("pred_iid", "mean"), pred_keff=("pred_keff", "mean"),
                                                 pred_kspread=("pred_kspread", "mean"), pred_tt=("pred_tt", "mean"), K_eff=("Keff", "mean"), tau_hat=("tau", "mean"),
                                                 se_sel=("se_sel", "mean"), spread_true=("spread_true", "mean")).reset_index()
    ic = d.groupby(["pool", "proc", "n", "K"]).agg(Keff_ic=("Keff_ic", "mean"), se_idio_sel=("se_idio_sel", "mean"), pred_keff_ic=("pred_keff_ic", "mean"),
                                                   pred_keff_ic_idio=("pred_keff_ic_idio", "mean")).reset_index()
    t = t.merge(ic, on=["pool", "proc", "n", "K"], validate="1:1")                                  # post hoc columns (DESIGN 16), appended at the end
    t["gap_se"] = t.gap_sd / np.sqrt(t.n_reps); t = t.rename(columns={"proc": "search_proc"}).drop(columns=["gap_sd"])
    new = ["Keff_ic", "se_idio_sel", "pred_keff_ic", "pred_keff_ic_idio"]; t = t[[c for c in t.columns if c not in new] + new]
    t.insert(0, "arm", "real"); return t

def pred_err_real(p):
    """E3 on the real pools.  Besides the four parameter-free predictors, `pred_keff_lopo`: the K_eff law with one multiplier c fitted by least squares through the
    origin on the cells of the *other* real pools (leave-one-pool-out; pools A, B, C, nulls A0/B0 are never in a fit for their own base pool), evaluated on the held-out pool."""
    p = p.copy(); p["pred_keff_lopo"] = np.nan; real = p[p.pool.isin(["A", "B", "C"])]
    for h in ["A", "B", "C"]:
        tr = real[real.pool != h]; ok = tr.pred_keff.notna()
        c = (tr.pred_keff[ok] * tr.gap[ok]).sum() / (tr.pred_keff[ok] ** 2).sum()
        hm = p.pool.isin([h, h + "0"])                       # a null pool is held out together with the pool it was built from
        p.loc[hm, "pred_keff_lopo"] = c * p.loc[hm, "pred_keff"]
    subs = [("all", p), ("real pools A,B,C", p[p.pool.isin(["A", "B", "C"])]), ("null pools A0,B0", p[p.pool.isin(["A0", "B0"])])] + \
           [(f"pool={s}", p[p.pool == s]) for s in sorted(p.pool.unique())] + [(f"proc={s}", p[p.search_proc == s]) for s in sorted(p.search_proc.unique())] + [("K>=8", p[p.K >= 8])]
    A.PRED = PRED + ["pred_keff_lopo"]
    try: out = A.pred_err_table(p, subsets=subs)
    finally: A.PRED = PRED
    return out

def pred_err_ic_real(p):
    """E3 with the post hoc item-centred laws (DESIGN 16): parameter-free, same subsets as `pred_err_real` (no fitted multiplier)."""
    subs = [("all", p), ("real pools A,B,C", p[p.pool.isin(["A", "B", "C"])]), ("null pools A0,B0", p[p.pool.isin(["A0", "B0"])])] + \
           [(f"pool={s}", p[p.pool == s]) for s in sorted(p.pool.unique())] + [(f"proc={s}", p[p.search_proc == s]) for s in sorted(p.search_proc.unique())] + [("K>=8", p[p.K >= 8])]
    return A.pred_err_ic(p, subsets=subs)

def truth_bootstrap(df, M, cfg, B=200, seed=0):
    """Robustness of the truth target: T has 3000 items, so the 'true' accuracy of the deployed config has SE ~0.9 pts.  For every replicate of the naive-protocol rows we redraw
    T (bootstrap over the 3000 truth items, B draws, the same draw for every replicate) and recompute the deployed config's accuracy; reports the mean gap and the 90 % coverage of the
    two-sided interval of each post protocol against the bootstrap targets (coverage over replicates x draws)."""
    P = cfg_pools(cfg); P["C"] = np.arange(len(cfg)); names = [c["name"] for c in cfg]; di = names.index(DEFAULT_NAME)
    T = M[:, N_U:].astype(np.int8); rng = np.random.default_rng(seed); w = rng.multinomial(T.shape[1], np.ones(T.shape[1]) / T.shape[1], size=B).astype(np.float32) / T.shape[1]
    rows = []
    for (lab, cell), g in df[(df.alpha == df.alpha.max())].groupby(["pool", "cell"]):
        Xt = T[P[lab[0]]]
        if lab.endswith("0"):
            r0 = np.random.default_rng([int(cell), 78, 1]); balanced_null(M[P[lab[0]], :N_U], r0); Xt = balanced_null(Xt, r0)   # same stream order as run_real: U first, then T
        thb = Xt.astype(np.float32) @ w.T                             # [pool config, B]
        for proto, h in g.groupby("protocol"):
            if h.lo2.isna().all(): continue
            tb = thb[h.deployed_cfg.astype(int).values]                # [reps, B]
            cov = ((h.lo2.values[:, None] <= tb) & (tb <= h.hi2.values[:, None])).mean()
            rows.append(dict(pool=lab, search_proc=h.proc.iloc[0], n=int(h.n.iloc[0]), K=int(h.K.iloc[0]), protocol=proto, n_reps=len(h), coverage2_full_T=float(h.cover2.mean()),
                             coverage2_T_bootstrap=float(cov), gap_T_bootstrap_sd=float(tb.std(1).mean())))
    return pd.DataFrame(rows)

if __name__ == "__main__":
    mode, pat, mat, cfgf, out = sys.argv[1:6]; nrep = int(sys.argv[6]) if len(sys.argv) > 6 else 1000
    df, fs = load(pat); print("files", len(fs), "rows", len(df))
    if mode != "conc": check_raw(df, mode, nrep)
    if mode == "main":
        ct = cell_table(df); ct.to_csv(f"{out}/cells_real.csv.gz", index=False)
        pt = predictor_table(df); pt.to_csv(f"{out}/predictors_real.csv", index=False)
        pe = pred_err_real(pt); pe.to_csv(f"{out}/pred_err_real.csv", index=False)
        pi = pred_err_ic_real(pt); pi.to_csv(f"{out}/pred_err_ic_real.csv", index=False)
        M = np.load(mat, allow_pickle=True)["R"]; cfg = json.load(open(cfgf))["configs"]
        tb = truth_bootstrap(df[df.protocol != "naive"].merge(df[df.protocol == "naive"][["cell", "rep"]].drop_duplicates(), on=["cell", "rep"]), M, cfg); tb.to_csv(f"{out}/truthboot_real.csv.gz", index=False)
        print("cells_real", ct.shape, "predictors", pt.shape, "pred_err", pe.shape, "truthboot", tb.shape)
    elif mode == "head":
        ct = cell_table(df); ct.to_csv(f"{out}/cells_real_head.csv.gz", index=False); print("cells_real_head", ct.shape)
    else:
        keys = ["pool", "cmp", "design", "n", "K_small", "K_big"]
        assert not df.duplicated(keys + ["rep"]).any(); cnt = df.groupby(keys, observed=True).size(); assert cnt.nunique() == 1 and cnt.iloc[0] == nrep
        o = AC.summarize(df, keys=keys); o.insert(0, "arm", "real"); o.to_csv(f"{out}/conclusions_real.csv.gz", index=False); print("conclusions_real", o.shape)
