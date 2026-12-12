import glob, os, sys, json
import numpy as np, pandas as pd
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
RES = os.environ.get("GATESIM_RESULTS") or (os.path.join(ROOT, "results") if os.path.isdir(os.path.join(ROOT, "results")) else os.path.join(ROOT, "..", "results"))
OUT = os.path.join(RES, "summary")
os.makedirs(OUT, exist_ok=True)

def load(exp):
    fs = sorted(f for f in glob.glob(os.path.join(RES, exp, "part_*.csv")) if "partial" not in f)
    return pd.concat([pd.read_csv(f, keep_default_na=False, na_values=["", "NaN", "nan"]) for f in fs], ignore_index=True)


def load_raw(exp):
    d = {}
    for f in sorted(glob.glob(os.path.join(RES, exp, "part_*.npz"))):
        z = np.load(f)
        d.update({k: z[k] for k in z.files})
    return d


def boot_ci(x, groups, stat=np.median, B=2000, seed=0):
    """Percentile bootstrap CI of stat(x) resampling whole groups (graph configurations)."""
    rng = np.random.default_rng(seed)
    x = np.asarray(x, float)
    g = pd.factorize(groups)[0]
    idx = [np.flatnonzero(g == k) for k in range(g.max() + 1)]
    vals = []
    for _ in range(B):
        pick = rng.integers(0, len(idx), len(idx))
        vals.append(stat(x[np.concatenate([idx[i] for i in pick])]))
    return float(stat(x)), float(np.nanquantile(vals, 0.025)), float(np.nanquantile(vals, 0.975))


def save(name, obj):
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(obj, f, indent=2, default=float)


def map_class(df):
    """C3 map rule (PREREG 'Map classes'): adds relrmse, scale, map_class, accurate_prereg, sign_reliable to a metrics frame.
    scale = max(|delta|, ysd) with delta = 1; works: relrmse<=.25 & sign_ok>=.9; fails: relrmse>.5 or sign_ok<.75; else marginal.
    sign criterion is vacuous when tau_true == 0 (sign_ok is NaN)."""
    d = df.copy()
    d["scale"] = np.maximum(1.0, d.ysd)
    d["relrmse"] = d.rmse / d.scale
    d["relrmse_se"] = d.rmse_se / d.scale
    s = d.sign_ok.fillna(1.0)
    d["map_class"] = np.where((d.relrmse <= .25) & (s >= .9), "works", np.where((d.relrmse > .5) | (s < .75), "fails", "marginal"))
    d.loc[d.rmse.isna(), "map_class"] = "undefined"
    d["accurate_prereg"] = (d.rmse <= .25) & (d.bias.abs() <= .15)
    d["sign_reliable"] = s >= .95
    return d


def add_gid(d):
    """Graph-configuration cluster id: the graph_* columns (kind, n, degree parameters, seed) joined; cells that share one are not independent."""
    cols = [c for c in d.columns if c.startswith("graph_")]
    d = d.copy()
    d["gid"] = d[cols].astype(object).fillna("-").astype(str).agg("|".join, axis=1)
    return d


def mech_label(d):
    """Mechanism label with its shape parameter (kind[:param]); gamma (interference-to-direct ratio) is a separate column."""
    lab = d.mech_kind.astype(object).copy()
    for col in ("mech_kappa", "mech_count_scale", "mech_theta"):
        if col in d:
            tag = col.replace("mech_", "").replace("count_scale", "c")
            m = d[col].notna()
            lab[m] = lab[m] + ":" + tag + "=" + d.loc[m, col].astype(str)
    return pd.Series(lab, index=d.index)
