"""Shared helpers: wide replicate tables -> long tables -> cell summaries."""
import numpy as np
import pandas as pd

NON_EST = {"tau", "graph_seed", "rep", "scen", "task", "n", "dmean", "dharm", "graph", "design", "graph_err",
           "g_deg_target", "ext_dist", "ext_dist_med", "n_nom", "deg_nom", "exp"}
SUFFIX = ("_hc", "_cl", "_cv", "_chin", "_nterms", "_nsel")


def estimators(df):
    cols = [c for c in df.columns if not c.startswith(("o_", "g_", "s_")) and c not in NON_EST
            and not c.endswith(SUFFIX)]
    return cols


def to_long(df, ests=None):
    ests = ests or estimators(df)
    keep = [c for c in df.columns if c in NON_EST or c.startswith(("o_", "g_", "s_"))]
    parts = []
    for e in ests:
        d = df[keep].copy()
        d["est"] = e
        d["hat"] = df[e].astype("float64")
        for s in ("hc", "cl", "cv", "chin"):
            d[s] = df[f"{e}_{s}"].astype("float64") if f"{e}_{s}" in df else np.nan
        parts.append(d)
    L = pd.concat(parts, ignore_index=True)
    L["err"] = L["hat"] - L["tau"]
    L["relerr"] = L["err"] / L["tau"].abs()
    return L


def summarize(L, by):
    """Per (by..., est) cell: bias, sd, rmse, relative rmse, MC SEs, NA rate, coverage of 95% CIs."""
    def f(d):
        ok = d["err"].notna()
        e = d.loc[ok, "err"].to_numpy(); tau = d["tau"].abs().mean()
        n = len(e)
        out = dict(n_rep=n, na_rate=1 - ok.mean(), tau=d["tau"].mean(), ext_dist=d["ext_dist"].mean(),
                   n_actual=d["n"].mean(), dmean=d["dmean"].mean())
        if n < 3:
            return pd.Series(out)
        bias, sd = e.mean(), e.std(ddof=1)
        mse = np.mean(e ** 2)
        out.update(bias=bias, bias_se=sd / np.sqrt(n), sd=sd, rmse=np.sqrt(mse),
                   # delta-method SE of RMSE
                   rmse_se=np.sqrt(np.var(e ** 2, ddof=1) / n) / (2 * np.sqrt(mse)),
                   rrmse=np.sqrt(mse) / tau, rbias=bias / tau, rsd=sd / tau,
                   bias2_share=bias ** 2 / mse,
                   within20=float(np.mean(np.abs(e) < 0.2 * tau)),
                   sign_wrong=float(np.mean(np.sign(d.loc[ok, "hat"]) != np.sign(d.loc[ok, "tau"]))))
        # between-graph spread of the conditional bias (bias is a property of the graph instance)
        gb = d.loc[ok].groupby("graph_seed")["err"].mean()
        out["bias_graph_sd"] = gb.std(ddof=1) if len(gb) > 1 else np.nan
        out["n_graphs"] = len(gb)
        for s in ("hc", "cl", "chin"):
            if d[s].notna().any():
                se = d.loc[ok, s].to_numpy()
                out[f"cover_{s}"] = float(np.mean(np.abs(e) <= 1.96 * se))
                out[f"se_{s}_ratio"] = float(np.mean(se) / sd)   # mean reported SE / actual SD
        return pd.Series(out)
    rows = []
    for key, d in L.groupby(by + ["est"], dropna=False, sort=True):
        key = key if isinstance(key, tuple) else (key,)
        r = dict(zip(by + ["est"], key)); r.update(f(d).to_dict()); rows.append(r)
    return pd.DataFrame(rows)
