"""Load results/*.jsonl into a flat DataFrame and aggregate over worlds."""
import glob, json, os
import numpy as np
import pandas as pd

RES = os.path.join(os.path.dirname(__file__), "..", "..", "results")


def load(exp):
    rows = []
    seen = set()
    files = sorted(glob.glob(os.path.join(RES, f"{exp}_s*of*.jsonl")))
    if not files:  # sub-experiments (e.g. e5n) live in their parent experiment's shards
        files = sorted(glob.glob(os.path.join(RES, f"{exp[:2]}_s*of*.jsonl")))
    for f in files:
        for l in open(f):
            r = json.loads(l)
            if r["exp"] != exp:
                continue
            key = (r["task"], r["estimator"])
            if key in seen:
                continue
            seen.add(key)
            th = r.pop("theory") or {}
            cl = r.pop("cluster") or {}
            r.update({f"th_{k}": v for k, v in th.items()})
            r.update({f"cl_{k}": v for k, v in cl.items()})
            wk = r.pop("world_kw") or {}
            r.update({f"wk_{k}": v for k, v in wk.items()})
            ng = r.pop("noisy_graph") or {}
            r.update({f"ng_{k}": v for k, v in ng.items()})
            rows.append(r)
    return pd.DataFrame(rows)


def t_ci(x, transform=None):
    """95% Student-t interval for the mean of x over worlds (n-1 degrees of freedom); worlds are few (2-16), so no bootstrap.

    With transform="sqrt" the interval is formed on the mean of x and then square-rooted (x are per-world MSEs), so that it
    is centred on the pooled RMSE sqrt(mean(mse)) that is reported; the lower end is clipped at 0.
    """
    from scipy import stats
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) < 2:
        return (np.nan, np.nan)
    m, h = x.mean(), stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    lo, hi = m - h, m + h
    if transform == "sqrt":
        return (float(np.sqrt(max(lo, 0.0))), float(np.sqrt(max(hi, 0.0))))
    return (float(lo), float(hi))


def agg(df, by, cols=("bias", "rmse", "sd", "cover", "cover_cr", "fail_rate", "th_floor", "th_rmse_pred", "th_var_naive", "se_mean")):
    """Mean over worlds (rows) per group, with a 95% t interval over worlds for rmse and bias."""
    out = []
    for k, g in df.groupby(by, dropna=False):
        r = dict(zip(by, k if isinstance(k, tuple) else (k,)))
        r["worlds"] = len(g)
        # rmse pooled over worlds (root of mean mse) so that it is the RMSE over worlds and assignments
        r["rmse"] = float(np.sqrt(g["mse"].mean()))
        lo, hi = t_ci(g["mse"], "sqrt")
        r["rmse_lo"], r["rmse_hi"] = lo, hi
        r["bias"] = g["bias"].mean()
        r["bias_lo"], r["bias_hi"] = t_ci(g["bias"])
        r["abs_bias"] = g["bias"].abs().mean()
        for c in cols:
            if c in g and c not in ("rmse", "bias") and g[c].notna().any():
                r[c] = g[c].mean()
        out.append(r)
    return pd.DataFrame(out)
