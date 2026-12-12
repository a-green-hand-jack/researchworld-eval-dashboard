"""One shared function for every metric and its Monte-Carlo SE, computed from per-replicate rows."""
import numpy as np
import pandas as pd


def metrics(g: pd.DataFrame) -> pd.Series:
    """g: replicate rows of ONE cell with gate_true, gate_hat, ci_lo, ci_hi (optional)."""
    e = (g["gate_hat"] - g["gate_true"]).to_numpy(float)
    R = len(e)
    bias = e.mean()
    sd = e.std(ddof=1)
    out = {"reps": R, "bias": bias, "bias_se": sd / np.sqrt(R), "sd": sd,
           "sd_se": sd / np.sqrt(2 * (R - 1)),             # normal-theory SE of a SD
           "rmse": np.sqrt((e ** 2).mean())}
    # SE of RMSE by delta method on mean squared error
    mse = (e ** 2).mean()
    out["rmse_se"] = (e ** 2).std(ddof=1) / np.sqrt(R) / (2 * np.sqrt(mse)) if mse > 0 else 0.0
    out["wrong_sign"] = np.mean(np.sign(g["gate_hat"]) != np.sign(g["gate_true"]))
    if {"ci_lo", "ci_hi"} <= set(g.columns):
        cov = ((g["ci_lo"] <= g["gate_true"]) & (g["gate_true"] <= g["ci_hi"])).to_numpy(float)
        out["coverage"] = cov.mean()
        out["coverage_se"] = np.sqrt(cov.mean() * (1 - cov.mean()) / R)
        out["ci_width"] = (g["ci_hi"] - g["ci_lo"]).mean()
    return pd.Series(out)


def require(df: pd.DataFrame, cols, name):
    miss = [c for c in cols if c not in df.columns]
    if miss:
        raise SystemExit(f"{name}: missing columns {miss}; see DATA_CONTRACT.md")
