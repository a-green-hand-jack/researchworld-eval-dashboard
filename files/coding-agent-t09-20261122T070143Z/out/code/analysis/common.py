"""Loading and aggregation helpers shared by table/figure scripts."""
import os, glob, sys
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")

def load(exp, pattern="*.parquet", results_dir=None):
    d = os.path.join(results_dir or RES, exp)
    files = sorted(glob.glob(os.path.join(d, pattern)))
    assert files, f"no files in {d}"
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    assert df.rev.nunique() == 1, f"mixed code revisions: {df.rev.unique()}"
    df["err"] = df.tau - df.tau_true
    return df

KEYS = ["graph", "mech", "gamma", "sigma", "sig_comm", "sig_deg", "tag", "perturb", "q", "design", "est"]

def per_instance(df, keys=KEYS):
    """Per-instance (population) summaries; err over repetitions."""
    rows = []
    for k, x in df.groupby(keys + ["inst"], sort=False, dropna=False):
        e = x.err.values; ok = np.isfinite(e); e = e[ok]
        o = dict(zip(keys + ["inst"], k))
        o.update(n_rep=len(x), n_def=int(ok.sum()), tau=x.tau_true.iloc[0], bias=e.mean() if len(e) else np.nan,
                 sd=e.std(ddof=1) if len(e) > 1 else np.nan, mse=(e ** 2).mean() if len(e) else np.nan,
                 n=x.n.iloc[0], n_nom=x.n_nom.iloc[0], dbar=x.dbar.iloc[0])
        for c, nm in (("se_hc", "hc"), ("se_cl", "cl"), ("se_dep", "dep")):
            if c in x and x[c].notna().any():
                m = x[c].notna().values
                o["cov_" + nm] = float((np.abs(x.err.values[m]) <= 1.96 * x[c].values[m]).mean())
                o["se_" + nm] = float(x[c][m].mean()); o["n_" + nm] = int(m.sum())
        if "lam" in x and x.lam.notna().all():
            o["lam"] = x.lam.mean(); o["sres"] = x.sres.mean(); o["pred_sd"] = float((x.sres * np.sqrt(x.lam / x.n)).mean())
        rows.append(o)
    return pd.DataFrame(rows)

def aggregate(pi, keys=KEYS, B=2000, seed=0):
    """Across instances: bias = mean of per-instance bias, rmse = sqrt(mean per-instance mse), sd = sqrt(mean var).
    CI: percentile bootstrap over instances (instances are the independent populations; within-instance repetition
    error is small relative to it for R>=400 and is *not* resampled)."""
    rng = np.random.default_rng(seed)
    rows = []
    for k, g in pi.groupby(keys, sort=False, dropna=False):
        m = len(g)
        r = dict(zip(keys, k if isinstance(k, tuple) else (k,)))
        r.update(n_inst=m, n_rep=int(g.n_rep.sum()), n_def=int(g.n_def.sum()), tau=g.tau.mean(), n=g.n.iloc[0], n_nom=g.n_nom.iloc[0], dbar=g.dbar.mean(),
                 bias=g.bias.mean(), abs_bias=g.bias.abs().mean(), sd=np.sqrt((g.sd ** 2).mean()), rmse=np.sqrt(g.mse.mean()))
        idx = rng.integers(0, m, (B, m))
        mse = g.mse.values[idx].mean(1); b = g.bias.values[idx].mean(1)
        r["rmse_lo"], r["rmse_hi"] = np.sqrt(np.percentile(mse, [2.5, 97.5]))
        r["bias_lo"], r["bias_hi"] = np.percentile(b, [2.5, 97.5])
        for c in ("cov_hc", "cov_cl", "cov_dep", "lam", "sres", "pred_sd", "se_hc", "se_cl", "se_dep"):
            if c in g: r[c] = g[c].mean()
        rows.append(r)
    return pd.DataFrame(rows)
