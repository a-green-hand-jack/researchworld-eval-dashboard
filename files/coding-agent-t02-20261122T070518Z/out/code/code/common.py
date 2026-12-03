"""Loading and summarising result files (used by all analysis scripts)."""
import json, os, hashlib
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DELAY_X = 3.0      # 'delayed' = t_gen >= DELAY_X * t_fit, or no generalisation within budget (fit reached)
STRONG_X = 10.0

def load(name, drop_curve=True):
    rows = []
    with open(os.path.join(ROOT, "results", name + ".jsonl")) as f:
        for l in f:
            r = json.loads(l)
            c = r["cfg"]
            cv = r["curve"]
            if r["t_fit"] is not None:   # validation accuracy at the step where train acc first reaches 0.99 (uncensored measure)
                i = cv["step"].index(r["t_fit"]); r["va_at_fit"] = cv["va_acc"][i]
            else:
                r["va_at_fit"] = None
            if drop_curve: r.pop("curve")
            row = {k: v for k, v in r.items() if k != "cfg"}
            row.update({k: c.get(k) for k in ["arch", "p", "op", "lr", "wd", "max_steps", "width", "frac", "rep", "init_scale", "depth", "hid_mult"]})
            row["rl"] = bool(c.get("random_labels", False))
            row["Tmax"] = c["max_steps"]
            rows.append(row)
    df = pd.DataFrame(rows)
    for k, d in [("init_scale", 1.0), ("depth", 1), ("hid_mult", 1)]:
        df[k] = df[k].fillna(d)
    for k in ("t_fit", "t_gen", "t_gen_first", "va_at_fit"):
        df[k] = df[k].astype(float)
    assert df["key"].is_unique, "duplicate run keys"
    assert df["code_sha"].nunique() == 1, f"mixed code revisions: {df['code_sha'].unique()}"
    assert df[["arch", "p", "op", "width", "frac", "rep"]].notna().all().all()
    assert df["status"].isin(["done", "budget"]).all(), df["status"].value_counts()   # 'nan' = diverged: must be inspected
    for c in ("final_tr_acc", "final_va_acc", "max_va_acc"):
        assert df[c].between(0, 1).all()
    assert (df["width"] > 0).all() and (df["n_train"] > 0).all()
    return add_outcomes(df)

def add_outcomes(df, x=DELAY_X, strong=STRONG_X):
    df = df.copy()
    fit = df.t_fit.notna()
    gen = df.t_gen.notna()
    ratio = df.t_gen / df.t_fit
    df["G"] = np.where(fit & gen, np.log10(ratio.where(fit & gen, 1.0)), np.nan)
    # censored lower bound on G for runs that fit but never (sustainedly) generalised within the budget
    df["G_cens"] = np.where(fit & ~gen, np.log10(df["Tmax"] / df.t_fit.where(fit, 1.0)), np.nan)
    df["G_all"] = df.G.fillna(df.G_cens)           # value used for ranking: censored runs get their lower bound
    df["nofit"] = ~fit
    df["delayed"] = fit & (~gen | (ratio >= x))
    df["strong"] = fit & (~gen | (ratio >= strong))
    df["joint"] = fit & gen & (ratio < x)
    df["memonly"] = fit & ~gen
    df["outcome"] = np.select([df.nofit, df.joint, df.memonly, df.delayed], ["nofit", "joint", "memonly", "delay"], "x")
    assert (df.outcome != "x").all()
    return df

def wilson(k, n, z=1.96):
    if n == 0: return (np.nan, np.nan)
    ph = k / n; den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den; h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)

def cross_width(widths, rates, level=0.5):
    """Width where rate(w) first crosses `level` upward (linear interpolation in log2 w). nan if never; widths[0] if already above."""
    widths = np.asarray(widths, float); rates = np.asarray(rates, float)
    o = np.argsort(widths); widths, rates = widths[o], rates[o]
    if rates[0] >= level: return widths[0]
    for i in range(1, len(widths)):
        if rates[i] >= level > rates[i - 1]:
            t = (level - rates[i - 1]) / (rates[i] - rates[i - 1])
            return 2 ** (np.log2(widths[i - 1]) + t * (np.log2(widths[i]) - np.log2(widths[i - 1])))
    return np.nan

def boot_reps(df, fn, B=int(os.environ.get("GROK_B", 2000)), seed=0):
    """Percentile bootstrap over repetitions (rep ids resampled with replacement; all cells of a rep move together)."""
    rng = np.random.RandomState(seed)
    reps = np.sort(df.rep.unique()); out = []
    groups = {r: df[df.rep == r] for r in reps}
    for _ in range(B):
        pick = rng.choice(reps, size=len(reps), replace=True)
        d = pd.concat([groups[r].assign(rep=i) for i, r in enumerate(pick)])
        out.append(fn(d))
    return np.array(out, float)

def ci(a, lo=2.5, hi=97.5):
    a = np.asarray(a, float); a = a[np.isfinite(a)]
    return (np.nan, np.nan) if len(a) < 20 else tuple(np.percentile(a, [lo, hi]))
