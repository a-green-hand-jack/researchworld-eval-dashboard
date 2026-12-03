"""Loading, integrity checks and summaries for the result CSVs."""
import json, os
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RES = os.path.join(ROOT, "results")

RULE_NAME = dict(mean="Mean", zmean="Mean z-score", median="Median", q25="Lower quartile", q75="Upper quartile",
                 min="Min", max="Max", borda="Borda", plurality="Plurality", copeland="Copeland")
CARD = ["mean", "zmean", "median", "q25", "q75", "min", "max"]
ORD = ["borda", "plurality", "copeland"]
MAIN = ["mean", "median", "min", "borda", "plurality", "copeland"]
# categorical slots 1-6 of the reference palette, assigned in fixed order to the six main rules
COLOR = dict(mean="#2a78d6", median="#eb6834", min="#1baf7a", borda="#eda100", plurality="#e87ba4", copeland="#008300",
             zmean="#6250d6", q25="#8a9ba8", q75="#52514e", max="#e34948")
LS = dict(mean="-", median="-", min="-", zmean="-", q25="-", q75="-", max="-", borda="--", plurality="--", copeland="--")
MK = dict(mean="o", median="s", min="^", borda="D", plurality="v", copeland="P", zmean="o", q25="<", q75=">", max="X")

BUCKETS = {
    "helm": [(2, 5), (6, 15), (16, 40), (41, 79)],
    "oll6off": [(2, 5), (6, 15), (16, 50), (51, 10 ** 6)],
    "oll6": [(2, 5), (6, 20), (21, 100), (101, 300), (301, 10 ** 6)],
    "oll37": [(2, 5), (6, 20), (21, 100), (101, 300), (301, 10 ** 6)],
}


def bucket_label(lo, hi, nmax):
    hi = min(hi, nmax)
    return f"{lo}" if lo == hi else f"{lo}--{hi}"


def load(name):
    p = os.path.join(RES, name)
    df = pd.read_csv(p, keep_default_na=False, na_values=[""], dtype={"param": str})
    meta = json.load(open(p + ".meta.json")) if os.path.exists(p + ".meta.json") else {}
    df["value"] = df["value"].astype(float)
    df["pnum"] = df["param"].map(lambda x: np.nan if (x is None or (isinstance(x, float) and np.isnan(x))) else (np.inf if x == "inf" else float(x)))
    return df, meta


def check_integrity(df, meta, label, expect_cardinal_all=True):
    """Assertions that must hold before any table is built.  Returns a dict of counts."""
    out = dict(file=label, rows=len(df))
    key = ["target", "rule", "measure", "gain", "param"]
    d = df.copy(); d["param"] = d["param"].fillna("")
    assert not d.duplicated(key).any(), "duplicate cells in " + label
    for c in ["target", "rule", "measure", "native_rank", "value", "status", "verified"]:
        assert d[c].notna().all(), f"missing {c} in {label}"
    assert d["verified"].all(), "unverified plans in " + label
    assert (d["value"] >= 0).all()
    # complete cells per (rule): every target has the same set of (measure,param)
    sets = d.groupby(["rule", "target"]).apply(lambda g: tuple(sorted(zip(g.measure, g.param))), include_groups=False)
    for rule, s in sets.groupby(level=0):
        assert s.nunique() == 1, f"incomplete cells for {rule} in {label}"
    out["status_counts"] = d["status"].value_counts().to_dict()
    opt = d[d.status == "optimal"]
    out["max_mip_gap_optimal"] = float(opt["gap"].max()) if len(opt) else 0.0
    out["n_targets_by_rule_kind"] = {k: int(d[d.rule.isin(v)].target.nunique()) for k, v in [("cardinal", CARD), ("ordinal", ORD)]}
    # invariants (row-wise)
    cnt = d[d.measure == "count"].copy()
    piv = cnt.pivot_table(index=["rule", "target"], columns="pnum", values="value", aggfunc="first")
    cols = sorted(piv.columns)
    viol = 0; tot = 0
    for a, b in zip(cols[:-1], cols[1:]):
        # allowance grid is ordered for the 'add' and 'prop' / 'logit' models alike (larger param = larger allowance)
        v = (piv[a] < piv[b] - 1e-9)
        viol += int(v.sum()); tot += len(v)
    out["monotone_in_allowance_violations"] = [viol, tot]
    # breadth of the cost-optimal plan >= minimal breadth with unbounded gains (cap only)
    cst = d[d.measure == "cost"].set_index(["rule", "target"])
    if len(cst) and np.inf in cols:
        kinf = piv[np.inf]
        j = cst.join(kinf.rename("kinf"), how="inner")
        j = j[(j.value < np.inf) & (~j.first0)]
        out["planbreadth_below_kmin_violations"] = [int((j.plan_k < j.kinf - 1e-9).sum()), len(j)]
    return out


def boot_ci(x, stat=np.median, B=2000, seed=0, alpha=0.05):
    x = np.asarray(x, float)
    if len(x) == 0:
        return (np.nan, np.nan, np.nan)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), size=(B, len(x)))
    # stat over resamples; inf handled by np.median (inf allowed)
    bs = stat(x[idx], axis=1)
    lo, hi = np.quantile(bs[np.isfinite(bs)], [alpha / 2, 1 - alpha / 2]) if np.isfinite(bs).any() else (np.nan, np.nan)
    return (float(stat(x)), float(lo), float(hi))
