"""Aggregate replicate-level synthetic results into the delivered tidy files (results/SCHEMA.md).
usage: analyze_synth.py 'GLOB/synth_*.parquet' results_dir ['GLOB/adapt_*.parquet']  (the adaptive-search arm, 160 cells, is checked on its own and appended)
writes results/cells_synth.csv.gz, predictors_synth.csv, pred_err_synth.csv and runs the invariant checks (fails loudly)."""
import sys, os, glob, numpy as np, pandas as pd

POOLKEY = ["pool_struct", "pool_tau", "pool_base", "pool_poolseed"]
CELLKEY = POOLKEY + ["proc", "n", "K"]
REDESIGN = {"holdout": 0.7, "crossfit": 0.8}
NREP = 300; NPOOL = 3 * 4 * 2 * 2; NCELL = NPOOL * 2 * 6 * 6
TRUTH_M = 20000

def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d

def load(pattern):
    fs = sorted(glob.glob(pattern)); df = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    return df, fs

def check_raw(df, ncell=None):
    ncell = ncell or NCELL
    k = CELLKEY + ["protocol", "rep"]
    assert not df.duplicated(k).any(), "duplicate (cell, protocol, replicate) rows"
    cells = df.groupby(CELLKEY).size()
    if os.environ.get("PARTIAL"): print(f"PARTIAL preview: {len(cells)} of {NCELL} cells")
    else: assert len(cells) == ncell, f"{len(cells)} cells present, design has {ncell}"
    nrep = df[df.protocol == "naive"].groupby(CELLKEY).rep.nunique()
    assert (nrep == NREP).all(), "replicates per cell differ from the design"

def cell_table(df):
    g = df.groupby(CELLKEY + ["protocol"])
    t = g.agg(n_reps=("point", lambda x: int(x.notna().sum())), bias=("err", "mean"), err_sd=("err", "std"),
              rmse=("err", lambda x: float(np.sqrt((x ** 2).mean()))), cov_k=("cover2", "sum"), cov_n=("cover2", "count"),
              cov1_k=("cover1", "sum"), cov1_n=("cover1", "count"), width_mean=("width2", "mean"),
              deployed_theta=("deployed_theta", "mean"), spread_sd=("spread_true", "mean"), K_eff=("Keff", "mean"),
              tau_hat=("tau", "mean"), se_sel=("se_sel", "mean"), best_theta=("best_theta", "mean")).reset_index()
    h = 1.96 * t.err_sd / np.sqrt(t.n_reps)
    t["bias_lo"], t["bias_hi"] = t.bias - h, t.bias + h
    t["coverage2"] = t.cov_k / t.cov_n
    ok = t.cov_n > 0
    t.loc[ok, "cov2_lo"], t.loc[ok, "cov2_hi"] = wilson(t.cov_k[ok], t.cov_n[ok])
    t["coverage1"] = t.cov1_k / t.cov1_n
    ok = t.cov1_n > 0
    t.loc[ok, "cov1_lo"], t.loc[ok, "cov1_hi"] = wilson(t.cov1_k[ok], t.cov1_n[ok])
    # naive gap of the cell (same replicate traces for every protocol)
    nv = df[df.protocol == "naive"].groupby(CELLKEY).gap_naive.agg(["mean", "std", "size"]).reset_index()
    nv["gap_lo"] = nv["mean"] - 1.96 * nv["std"] / np.sqrt(nv["size"]); nv["gap_hi"] = nv["mean"] + 1.96 * nv["std"] / np.sqrt(nv["size"])
    nv = nv.rename(columns={"mean": "gap_mean"}).drop(columns=["std", "size"])
    t = t.merge(nv, on=CELLKEY, how="left", validate="m:1")
    t["arm"] = "synth"; t["model"] = "-"; t["adaptive"] = t.proc.eq("sh"); t = t.rename(columns={"proc": "search_proc"})
    t["pool"] = ("synth:" + t.pool_struct + "/" + t.pool_tau.round(2).astype(str) + "/" + t.pool_base.round(2).astype(str) + "/" + t.pool_poolseed.astype(str))
    t["kind"] = np.where(t.protocol.isin(REDESIGN), "redesign", "post")
    t["n_search_used"] = t.n * t.protocol.map(REDESIGN).fillna(1.0)
    t["alpha"] = 0.10; t["coverage_nominal"] = 0.90
    t["target"] = "theta of the deployed config on the truth items T (conditional on the search outcome)"
    t["truth_m"] = TRUTH_M; t["truth_se"] = 0.5 / np.sqrt(TRUTH_M)
    t["seed"] = "see README: np.random.default_rng([cell_index_in_shard, shard, 7]); pool seed = 1000*struct+100*tau+10*base+poolseed"
    cols = ["arm", "pool", "pool_struct", "pool_tau", "pool_base", "pool_poolseed", "model", "search_proc", "adaptive", "n", "K", "protocol", "kind",
            "n_search_used", "n_reps", "seed", "alpha", "target", "truth_m", "truth_se", "bias", "bias_lo", "bias_hi", "rmse", "coverage_nominal",
            "coverage2", "cov2_lo", "cov2_hi", "coverage1", "cov1_lo", "cov1_hi", "width_mean", "deployed_theta", "gap_mean", "gap_lo", "gap_hi",
            "spread_sd", "K_eff", "tau_hat", "se_sel", "best_theta"]
    t = t[cols]
    assert not t.duplicated(["pool", "search_proc", "n", "K", "protocol"]).any(), "cell key not unique"
    return t

def predictor_table(df):
    d = df[df.protocol == "naive"]
    t = d.groupby(CELLKEY).agg(gap=("gap_naive", "mean"), gap_sd=("gap_naive", "std"), n_reps=("gap_naive", "size"), pred_iid=("pred_iid", "mean"),
                               pred_keff=("pred_keff", "mean"), pred_kspread=("pred_kspread", "mean"), pred_tt=("pred_tt", "mean"),
                               K_eff=("Keff", "mean"), tau_hat=("tau", "mean"), se_sel=("se_sel", "mean"), spread_true=("spread_true", "mean")).reset_index()
    t["gap_se"] = t.gap_sd / np.sqrt(t.n_reps)
    ic = d.groupby(CELLKEY).agg(Keff_ic=("Keff_ic", "mean"), se_idio_sel=("se_idio_sel", "mean"), pred_keff_ic=("pred_keff_ic", "mean"), pred_keff_ic_idio=("pred_keff_ic_idio", "mean")).reset_index()
    t = t.merge(ic, on=CELLKEY, validate="1:1")
    t["pool"] = ("synth:" + t.pool_struct + "/" + t.pool_tau.round(2).astype(str) + "/" + t.pool_base.round(2).astype(str) + "/" + t.pool_poolseed.astype(str))
    new = ["Keff_ic", "se_idio_sel", "pred_keff_ic", "pred_keff_ic_idio"]; t = t[[c for c in t.columns if c not in new] + new]
    return t.rename(columns={"proc": "search_proc"}).drop(columns=["gap_sd"])

PRED = ["pred_iid", "pred_keff", "pred_kspread", "pred_tt"]
PRED_IC = ["pred_iid", "pred_keff", "pred_keff_ic", "pred_keff_ic_idio", "pred_tt"]   # post hoc (DESIGN 16)

def pred_err_ic(p, refs=("pred_keff", "pred_keff_ic_idio"), subsets=None, **kw):
    """E3 with the post hoc item-centred laws (DESIGN 16): the same MAE and paired cell bootstrap, differences taken against each reference predictor in `refs`
    (columns `ref`; `mae_minus_keff` / `diff_lo` / `diff_hi` / `keff_wins_share` are then 'predictor minus ref' and the share of cells where ref has the smaller error)."""
    out = []
    for r in refs:
        o = pred_err_table(p, preds_all=PRED_IC, ref=r, subsets=subsets, **kw); o.insert(0, "ref", r); out.append(o)
    return pd.concat(out, ignore_index=True).rename(columns={"mae_minus_keff": "mae_minus_ref", "keff_wins_share": "ref_wins_share"})

def pred_err_table(p, B=2000, seed=0, subsets=None, preds_all=None, ref="pred_keff"):
    """E3: mean absolute error |pred - realised mean gap| per predictor (fraction of accuracy), with a paired bootstrap over cells
    (resamples cells; the unit of randomness is the cell, i.e. the pool/cell design, not the replicate), by subset; paired differences vs K_eff law.
    Splits: all cells, by pool structure (leave-one-structure-out is the held-out-pool view: the predictors have no fitted parameters), by search procedure.
    pred_tt exists only for non-sh cells: every comparison uses the cells where all four predictors exist (matched keys)."""
    rng = np.random.default_rng(seed); rows = []
    subsets = subsets or [("all", p)] + [(f"struct={s}", p[p.pool_struct == s]) for s in sorted(p.pool_struct.unique())] + \
              [(f"proc={s}", p[p.search_proc == s]) for s in sorted(p.search_proc.unique())] + \
              [("K>=8", p[p.K >= 8])]
    for name, d in subsets:
        for matched in (False, True):
            P_ = preds_all or PRED
            dd = d.dropna(subset=P_) if matched else d
            preds = P_ if matched else [x for x in P_ if x != "pred_tt"]
            if len(dd) < 5: continue
            E = {x: np.abs(dd[x].values - dd.gap.values) for x in preds}
            idx = rng.integers(0, len(dd), (B, len(dd)))
            for x in preds:
                bs = E[x][idx].mean(1)
                r = dict(subset=name, cells=len(dd), matched_with_tt=matched, predictor=x, mae=E[x].mean(), mae_lo=np.percentile(bs, 2.5), mae_hi=np.percentile(bs, 97.5))
                if x != ref:
                    dif = (E[x] - E[ref]); bd = dif[idx].mean(1)
                    r.update(mae_minus_keff=dif.mean(), diff_lo=np.percentile(bd, 2.5), diff_hi=np.percentile(bd, 97.5), keff_wins_share=float((E[ref] < E[x]).mean()))
                rows.append(r)
    return pd.DataFrame(rows)

NCELL_ADAPT = 2 * 2 * 2 * 5 * 4   # structures {lr4, lr16} x tau {0.15, 0.4} x pool seeds {0, 1} x n x K (run_synth_adapt.py)

if __name__ == "__main__":
    df, fs = load(sys.argv[1]); out = sys.argv[2]
    print("files", len(fs), "rows", len(df))
    check_raw(df)
    if len(sys.argv) > 3:
        da, fa = load(sys.argv[3]); print("adaptive files", len(fa), "rows", len(da))
        assert (da.proc == "adaptive").all(); check_raw(da, NCELL_ADAPT)
        df = pd.concat([df, da], ignore_index=True)
    ct = cell_table(df); ct.to_csv(f"{out}/cells_synth.csv.gz", index=False)
    pt = predictor_table(df); pt = pt.rename(columns={"proc": "search_proc"}); pt.to_csv(f"{out}/predictors_synth.csv", index=False)
    pe = pred_err_table(pt.rename(columns={"search_proc": "search_proc"})); pe.to_csv(f"{out}/pred_err_synth.csv", index=False)
    pi = pred_err_ic(pt); pi.to_csv(f"{out}/pred_err_ic_synth.csv", index=False)
    print("cells_synth", ct.shape, "predictors", pt.shape, "pred_err", pe.shape)
