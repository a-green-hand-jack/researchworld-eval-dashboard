"""E7 conditions (Fig 6, C6): how the needed k and the design-vs-random gap move with history size M, extra MCAR missingness,
dense-block threshold (min observed cells of a history row) and split type, for the design selector Aout with the factor-model
imputer.  Only boards where sweep runs exist (results/raw/<board>__lofo__z_<tag>) get the M / missingness / threshold rows;
the split rows come for every board with LOMO / LOFO / temporal runs.
needed_k      smallest k in the grid with z-unit MSE (sse/nt pooled over test rows) <= TAU2 (declared tolerance; NaN = never within the grid);
needed_k_rel  smallest k whose skill reaches 90 % of the skill at the largest k of the grid (a tolerance relative to the board's plateau).
CI: family-cluster bootstrap (the resamples are shared by every level of a board within one split; levels differ in data, so they are not paired).
Output results/figtab/conditions.csv.     python3 src/analyze_conditions.py [--B 1000]"""
import argparse, glob, os, re, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, Boot, ci

TAU2 = 0.25
ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=1000); a = ap.parse_args()
LEVELS = {"M": {"M40": 40, "M80": 80, "M120": 120, "M160": 160, "": 250},
          "missingness": {"": 0.0, "miss20": 0.2, "miss40": 0.4, "miss60": 0.6},
          "dense_threshold": {"": 10, "mo20": 20, "mo30": 30, "mo41": 41}}
BASE_M = {"mteb_eng": 250}


def stat(bt, sel, imp, ks):
    """per-bootstrap and point needed_k / gap"""
    def curves(sel_):
        v = {k: bt.vec(sel_, imp, k) for k in ks}
        return v
    v = curves(sel)
    ks = [k for k in ks if v[k] is not None]
    if not ks:
        return None
    mse = np.stack([(bt.W @ v[k][0]) / (bt.W @ v[k][2]) for k in ks], 1)
    sk = np.stack([1 - (bt.W @ v[k][0]) / (bt.W @ v[k][1]) for k in ks], 1)
    mse0 = np.array([v[k][0].sum() / v[k][2].sum() for k in ks])
    sk0 = np.array([1 - v[k][0].sum() / v[k][1].sum() for k in ks])
    kk = np.array(ks)

    def need(m, ok):
        out = np.full(len(m), np.nan)
        hit = ok(m)
        has = hit.any(1)
        out[has] = kk[hit[has].argmax(1)]
        return out
    n_abs = need(mse, lambda m: m <= TAU2)
    n_rel = need(sk, lambda m: m >= 0.9 * m[:, -1:])
    p_abs = need(mse0[None], lambda m: m <= TAU2)[0]
    p_rel = need(sk0[None], lambda m: m >= 0.9 * m[:, -1:])[0]
    return kk, n_abs, n_rel, p_abs, p_rel


def gap(bt, imp, k):
    a_, r_ = bt.skill(("Aout", imp, k)), bt.skill(("random", imp, k))
    if a_ is None or r_ is None:
        return np.nan, np.nan, np.nan
    d = a_[1] - r_[1]
    return a_[0] - r_[0], *ci(d)


def pct(x):
    x = x[~np.isnan(x)]
    return tuple(np.percentile(x, [2.5, 97.5])) if len(x) > 20 else (np.nan, np.nan)


rows = []
paths = sorted(glob.glob("results/raw/*__lofo__z*.records.parquet")) + sorted(glob.glob("results/raw/*__lomo__z.records.parquet")) + sorted(glob.glob("results/raw/*__temporal__z.records.parquet"))
runs = {}
for p in paths:
    b = os.path.basename(p).replace(".records.parquet", "").split("__")
    tag = "__".join(b[2:])
    if tag in ("z_meta", "z_floor") or re.search(r"part\d|E1b|logit|rank", tag):
        continue
    runs[(b[0], b[1], tag[2:] if tag.startswith("z_") else "")] = p
for board in sorted({b for b, _, _ in runs}):
    boot = {}

    def get(split, tag):
        key = (board, split, tag)
        if key not in runs:
            return None
        if key not in boot:
            g = load(runs[key])
            boot[key] = Boot(g[g.sel.isin(["Aout", "random"]) & (g.imp == "fa")], a.B)
        return boot[key]
    # split levels
    for split in ("lomo", "lofo", "temporal"):
        bt = get(split, "")
        if bt is None:
            continue
        r = stat(bt, "Aout", "fa", sorted(bt.g.k.unique()))
        if r is None:
            continue
        kk, na, nr, pa, pr = r
        gp = gap(bt, "fa", 5 if 5 in set(bt.g.k) else 3)
        rows.append(dict(board=board, factor="split", level=split, needed_k=pa, needed_k_lo=pct(na)[0], needed_k_hi=pct(na)[1], needed_k_rel=pr,
                         needed_k_rel_lo=pct(nr)[0], needed_k_rel_hi=pct(nr)[1], design_vs_random_gap=gp[0], gap_lo=gp[1], gap_hi=gp[2], gap_k=5 if 5 in set(bt.g.k) else 3,
                         n_families=bt.F, n_units=bt.g.row.nunique()))
    for factor, lv in LEVELS.items():
        for tag, val in lv.items():
            bt = get("lofo", tag)
            if bt is None:
                continue
            if factor == "M" and not any(k[2].startswith("M") for k in runs if k[0] == board):
                continue
            if factor != "M" and not any(re.match({"missingness": "miss", "dense_threshold": "mo"}[factor], k[2]) for k in runs if k[0] == board):
                continue
            r = stat(bt, "Aout", "fa", sorted(bt.g.k.unique()))
            kk, na, nr, pa, pr = r
            gp = gap(bt, "fa", 5 if 5 in set(bt.g.k) else 3)
            rows.append(dict(board=board, factor=factor, level=val, needed_k=pa, needed_k_lo=pct(na)[0], needed_k_hi=pct(na)[1], needed_k_rel=pr,
                             needed_k_rel_lo=pct(nr)[0], needed_k_rel_hi=pct(nr)[1], design_vs_random_gap=gp[0], gap_lo=gp[1], gap_hi=gp[2], gap_k=5 if 5 in set(bt.g.k) else 3,
                             n_families=bt.F, n_units=bt.g.row.nunique()))
d = pd.DataFrame(rows)
os.makedirs("results/figtab", exist_ok=True)
d.to_csv("results/figtab/conditions.csv", index=False)
print(d.to_string())
