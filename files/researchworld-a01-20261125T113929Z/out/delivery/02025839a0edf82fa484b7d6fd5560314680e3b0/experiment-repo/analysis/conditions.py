"""results/release/conditions.csv: how each condition changes (i) the median rank-1 price of a rule and (ii) its price relative to the mean rule
(unit-free, so comparable across spread definitions). Score space, r=1, targets = the status-quo top targets common to both configurations,
CI = bootstrap over targets (blocks of 10 status ranks), ratio of medians.
metrics: I_star_median (headline/condition in the units of the respective configuration; ratio only meaningful when sigma is unchanged),
         I_star_over_mean_median (median over targets of I*_rule / I*_mean), spillover: median of coupled/uncoupled, noise: noise-aware/plain (mean rule)."""
import glob, os, sys
import numpy as np, pandas as pd
from scipy.stats import kendalltau
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

RULES = ["official", "mean", "geomean", "pm-1", "min", "median", "q_top", "q_low", "max", "pm0.5", "pm2", "borda", "copeland"]
LB = {"oll": "oll_results", "helm": "helm_mmlu"}
rows = []


def wide_r1(d, space="score"):
    d = d[(d.space == space) & (d.r == 1) & (d.target_set == "top")]
    out = {}
    for g, x in d.groupby("gamma"):
        out[g] = x.pivot_table(index=["target", "status_rank"], columns="rule", values="cost", aggfunc="first").replace(np.inf, np.nan)
    return out


def ratio_ci(a, b, blocks, B=1000, seed=SEED):
    """median(a)/median(b) with paired block bootstrap (a, b aligned arrays)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = np.isfinite(a) & np.isfinite(b); a, b, blocks = a[ok], b[ok], np.asarray(blocks)[ok]
    if len(a) < 3 or np.median(b) <= 0:
        return np.nan, np.nan, np.nan
    ub = np.unique(blocks); groups = [np.where(blocks == k)[0] for k in ub]
    rng = np.random.default_rng(seed); st = []
    for _ in range(B):
        idx = np.concatenate([groups[i] for i in rng.integers(0, len(ub), len(ub))])
        mb = np.median(b[idx]); st.append(np.median(a[idx]) / mb if mb > 0 else np.nan)
    return float(np.median(a) / np.median(b)), float(np.nanpercentile(st, 2.5)), float(np.nanpercentile(st, 97.5))


def add(lb, cond, space, sigma, ceiling, g, rule, metric, hv, cv, ratio, lo, hi, n, label="paired bootstrap over targets (blocks of 10 status ranks)"):
    rows.append(dict(leaderboard=lb, cost_space=space, sigma_def=sigma, ceiling=ceiling, gamma=g, condition=cond, rule=rule, metric=metric,
                     headline_value=hv, condition_value=cv, ratio=ratio, ci_lo=lo, ci_hi=hi, ci_label=label, n_targets=n))


def compare(lb, cond, hw, cw, sigma, ceiling, space="score", paired=True, tag_note=None):
    """hw, cw: {gamma: targets x rules} wide tables for headline and condition."""
    for g in cw:
        if g not in hw:
            continue
        H, C = hw[g], cw[g]
        if paired:
            idx = H.index.intersection(C.index); H, C = H.loc[idx], C.loc[idx]
        for rule in RULES:
            if rule not in H or rule not in C:
                continue
            blocks_h = rank_blocks(H.index.get_level_values("status_rank").values)
            blocks_c = rank_blocks(C.index.get_level_values("status_rank").values)
            if paired:
                r, lo, hi = ratio_ci(C[rule].values, H[rule].values, blocks_h)
                add(lb, cond, space, sigma, ceiling, g, rule, "I_star_median", float(np.nanmedian(H[rule])), float(np.nanmedian(C[rule])), r, lo, hi, len(H))
                if rule != "mean" and "mean" in H and "mean" in C:
                    hm = (H[rule] / H["mean"].replace(0, np.nan)).values; cm = (C[rule] / C["mean"].replace(0, np.nan)).values
                    r2, lo2, hi2 = ratio_ci(cm, hm, blocks_h)
                    add(lb, cond, space, sigma, ceiling, g, rule, "I_star_over_mean_median", float(np.nanmedian(hm)), float(np.nanmedian(cm)), r2, lo2, hi2, len(H))
            else:   # different target sets: independent bootstrap of the two medians
                a, b = C[rule].dropna().values, H[rule].dropna().values
                rng = np.random.default_rng(SEED)
                st = [np.median(rng.choice(a, len(a))) / max(np.median(rng.choice(b, len(b))), 1e-12) for _ in range(1000)]
                add(lb, cond, space, sigma, ceiling, g, rule, "I_star_median", float(np.median(b)), float(np.median(a)), float(np.median(a) / max(np.median(b), 1e-12)),
                    float(np.percentile(st, 2.5)), float(np.percentile(st, 97.5)), len(a), label="independent bootstrap over targets (different target sets)")
        # rule order stability (Kendall tau of the rule order by median price)
        ma = C.median(); mb_ = H.median(); cr = [c for c in RULES if c in ma and c in mb_ and np.isfinite(ma[c]) and np.isfinite(mb_[c])]
        if len(cr) > 3:
            add(lb, cond, space, sigma, ceiling, g, "ALL", "kendall_tau_rule_order", 1.0, float(kendalltau(ma[cr], mb_[cr]).statistic), np.nan, np.nan, np.nan, len(H), label="point estimate")


if __name__ == "__main__":
    for bn in ("oll", "helm"):
        try:
            main = results("main", bn)
        except ValueError:
            continue
        hw = wide_r1(main)
        # restrict headline to the top-40 targets for the sensitivity runs (same targets)
        for tag, cond, sigma, ceiling in [("sens_cb", "ceiling_b", "top50", "b"), ("sens_cc", "ceiling_c", "top50", "c"), ("sens_n20", "sigma_N20", "top20", "a"),
                                          ("sens_n100", "sigma_N100", "top100", "a"), ("sens_iqr", "sigma_iqr", "iqr", "a"), ("sens_raw", "sigma_raw", "raw", "a")]:
            fs = glob.glob(f"{ROOT}/results/raw/{tag}_{bn}_s*.parquet")
            if not fs:
                continue
            cdat = results(tag, bn)
            ordtag = tag.replace("sens_", "sensord_")      # Borda/Copeland under the same condition (run_arena.py --only-ordinal), same top-40 targets
            if glob.glob(f"{ROOT}/results/raw/{ordtag}_{bn}_s*.parquet"):
                cdat = pd.concat([cdat, results(ordtag, bn)], ignore_index=True)
            compare(LB[bn], cond, hw, wide_r1(cdat), sigma, ceiling)
        # saturation: logit-space prices relative to the mean rule vs score space (main grid, gamma 1 and 2 only)
        wl = wide_r1(main, "logit")
        compare(LB[bn], "saturation_logit", {g: hw[g] for g in wl if g in hw}, wl, "top50", "a", space="logit")
        # crowded top (OLL): independent target sets
        if bn == "oll":
            for sub, cond in (("no_merge", "crowded_notflagged"), ("base_only", "crowded_baseonly")):
                f = f"{ROOT}/results/raw/crowd_{sub}_oll_s0.parquet"
                if os.path.exists(f):
                    c = pd.read_parquet(f); c["cost"] = c.cost.astype(float)
                    cw = wide_r1(c)
                    top30 = {g: v[v.index.get_level_values("status_rank") <= 30] for g, v in hw.items()}
                    compare(LB[bn], cond, top30, cw, "top50", "a", paired=False)
    # spillover (OLL cardinal stage, + ordinal upper bounds when available)
    fs = glob.glob(f"{ROOT}/results/raw/spill*_oll_s*.parquet")
    if fs:
        s = pd.concat([pd.read_parquet(f) for f in fs]); s = s[s.verified.astype(bool) & (s.cost_uncoupled > 1e-9)]
        for (g, lam, rule), x in s.groupby(["gamma", "lam", "rule"]):
            r, lo, hi = ratio_ci(x.cost_coupled.values, x.cost_uncoupled.values, rank_blocks(x.status_rank.values))
            add("oll_results", f"spillover_lam{lam:g}", "score", "top50", "a", g, rule, "I_star_median" + ("_upper_bound" if rule in ("borda", "copeland") else ""),
                float(x.cost_uncoupled.median()), float(x.cost_coupled.median()), r, lo, hi, len(x))
    # noise (mean rule): noise-aware first place (margin 1.645 SE of the difference) vs plain
    for bn in ("oll", "helm"):
        f = f"{ROOT}/results/tables/noise_{bn}.csv"
        if os.path.exists(f):
            n = pd.read_csv(f); n = n[n.cost > 0]
            r, lo, hi = ratio_ci(n.cost_noise_aware.values, n.cost.values, rank_blocks(n.status_rank.values))
            add(LB[bn], "noise_1se", "score", "top50", "a", 2.0, "mean" if bn == "helm" else "official", "I_star_median", float(n.cost.median()), float(n.cost_noise_aware.median()), r, lo, hi, len(n))
    out = pd.DataFrame(rows); out.to_csv(f"{ROOT}/results/release/conditions.csv", index=False)
    print(out.groupby(["leaderboard", "condition"]).size())
