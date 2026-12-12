"""Read experiment-repo per-replication result files and summarise them per cell.

Source layout (experiment-repo `scripts/run_tier1.py`): results/raw/<EXP>/<cell>.csv.gz, one row per
graph draw (gi) x replication (rep); estimator columns hold tau_hat, `truth` the finite-population GATE,
`proj_tau` the projection-bias prediction of tau_hat for ols_frac. Direct effect is 1 (y = a + z + gamma g(x)),
so bias / direct effect = bias. Nothing here edits numbers; NaN replications are counted, not dropped silently.
"""
import glob, os
import numpy as np
import pandas as pd
from scipy import stats

DIRECT = 1.0   # coefficient of z in the generator (experiment-repo netgate/sim.py: y = a + z + gamma*g(x) + noise)

def load_exp(root, exp):
    files = sorted(glob.glob(os.path.join(root, exp, "*.csv.gz")))
    if not files:
        raise FileNotFoundError(f"no result files under {root}/{exp}")
    return pd.concat([pd.read_csv(f) for f in files], ignore_index=True)

def cell_summary(df, est, by=("cell",), extra=()):
    """Per cell: bias, sd, RMSE (all / DIRECT) with a graph-draw-level SE and t-interval.
    SE = sd over graph-draw means / sqrt(G): graph, assignment and noise layers are all inside it."""
    out = []
    d = df.assign(err=(df[est] - df["truth"]) / DIRECT)
    for key, g in d.groupby(list(by) + list(extra), sort=False):
        n_nan = int(g["err"].isna().sum())
        gm = g.groupby("gi")["err"].mean()
        G = len(gm)
        se = gm.std(ddof=1) / np.sqrt(G) if G > 1 else np.nan
        tcrit = stats.t.ppf(0.975, G - 1) if G > 1 else np.nan
        e = g["err"].dropna()
        mm = g.assign(e2=g["err"] ** 2).groupby("gi")["e2"].mean()      # per-draw MSE -> interval on RMSE
        mse_ci = tcrit * mm.std(ddof=1) / np.sqrt(G) if G > 1 else np.nan
        row = dict(zip(list(by) + list(extra), key if isinstance(key, tuple) else (key,)))
        row.update(bias=gm.mean(), se=se, ci=tcrit * se, sd=e.std(ddof=1), rmse=float(np.sqrt((e ** 2).mean())),
                   mse=float(mm.mean()), mse_se=float(mm.std(ddof=1) / np.sqrt(G)) if G > 1 else np.nan,
                   rmse_lo=float(np.sqrt(max(mm.mean() - mse_ci, 0.0))), rmse_hi=float(np.sqrt(mm.mean() + mse_ci)),
                   G=G, R=int(g["rep"].nunique()), n_nan=n_nan,
                   truth=g["truth"].mean(), proj_bias=(g["proj_tau"] - g["truth"]).mean() / DIRECT)
        for c in ("n", "dbar", "p", "mech", "kind", "regime", "nc", "mix"):
            if c in g: row[c] = g[c].iloc[0]
        out.append(row)
    return pd.DataFrame(out)

def t2_replications(root):
    """Tier-2 replications with the row filter and flag inputs of experiment-repo `analyze.py` (`h5_prep`): rows with an undefined
    estimate or diagnostic are dropped (and counted by the callers via the setting `nrep`)."""
    d = load_exp(root, "t2")
    d = d.dropna(subset=["ols_frac", "se_hc"]).copy()
    d["err"] = d.ols_frac - d.truth
    d["abs_ev_t"] = d.ev_t.abs(); d["abs_curv_t"] = d.curv_t.abs(); d["abs_dq_z"] = (d.delta_quad / d.se_quad).abs()
    d["cov"] = (d.err.abs() <= 1.96 * d.se_hc).astype(float)
    d["log_n"] = np.log(d.n); d["log_d"] = np.log(d.dbar); d["log_se_hc"] = np.log(d.se_hc); d["log_lev"] = np.log(d.lev)
    d["log_cond"] = np.log10(d.cond.clip(upper=1e12))
    cols = ["log_n", "log_d", "p", "log_se_hc", "gap_dist", "gap_share", "log_lev", "log_cond", "abs_ev_t", "abs_curv_t", "abs_dq_z"]
    d[cols] = d[cols].replace([np.inf, -np.inf], np.nan)
    d = d.dropna(subset=cols + ["err"]).copy()
    d["split"] = np.where(d.fam.isin(["stanford3", "ego"]), "real", np.where(d.fam == "ws", "heldout_ws", "train"))
    return d



def dropped_note(root, exp, cells=None):
    """One line on assignments that were not run (a degenerate draw: no treated or no control unit), from experiment-repo's
    `results/summary/cell_manifest.csv` (G*R nominal vs rows written), for `cells` (default: all cells of `exp`)."""
    m = pd.read_csv(os.path.join(root, "..", "summary", "cell_manifest.csv"))
    m = m[m.exp == exp]
    if cells is not None:
        m = m[m.cell.isin(set(cells))]
    nominal = int((m.G * m.R).sum()); run = int(m.rows.sum())
    return f"{exp}: assignments run {run} of {nominal} nominal, not run (degenerate draw) {nominal - run} in {int((m.dropped > 0).sum())} of {len(m)} cells"
