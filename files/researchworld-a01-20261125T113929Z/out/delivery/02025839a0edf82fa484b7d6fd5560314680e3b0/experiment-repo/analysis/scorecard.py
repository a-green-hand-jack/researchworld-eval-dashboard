"""Scorecard: one row per pre-registered sub-claim of H1-H6 (idea Brief r3) -> results/release/scorecard.csv.
Reads the tables written by h1_h4.py, h2.py, h2_release.py, h3.py, h5.py, h6.py and the main grid; recomputes only the H1 per-target statistics.
Verdict rule: 'supported' = the pre-registered threshold is met (point estimate; CI reported); 'falsified' = the pre-registered falsifier fires or the claimed
direction is reversed; 'inconclusive' = neither. threshold_text is copied from the Brief (r3). Run after the other analysis scripts."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from h1_h4 import kstar_mean, FAMILY

T = f"{ROOT}/results/tables"
OUT = f"{ROOT}/results/release/scorecard.csv"
ROWS = []
BN = {"oll": "oll_results", "helm": "helm_mmlu"}

TXT = {
    "H1a": "At gamma=1 the mean's cheapest attack has count-breadth k* <= ceil(n/4) for >=50% of targets (top-100 status-quo targets)",
    "H1b": "At gamma=2 the mean's effective breadth n_eff >= n/2 for >=50% of targets after ceilings",
    "H1c": "the median-rule attack's n_eff at gamma=2 stays < n_eff of the mean",
    "H1d": "Falsified if n_eff(mean, gamma=2) < n/4 for >=50% of targets, or if n_eff(mean, gamma=2) - k*(mean) < 0.25 n at the median target",
    "H2a": "closed-form I*_mean(gamma), I*_median(gamma) agree with the exact solvers; max relative discrepancy <= 1e-6 (theorem check, no hypothesis)",
    "H2b-flip": "Falsified if one rule (mean or median) is cheaper in >95% of targets at every gamma (no flip in practice)",
    "H2b-auc": "skew-profile predicts which of mean/median is cheaper with AUC >= 0.8 cross-leaderboard and on held-out task halves; falsified if AUC < 0.7",
    "H2b-dauc": "beats the best of two baselines by delta-AUC >= 0.05 with a blocked CI; falsified if the delta-AUC CI includes 0",
    "H3": "density has a larger standardised coefficient than the target's initial rank, with CIs excluding equality, in >=2 of 3 leaderboards/settings",
    "H4": "max-to-min ratio of I*_1 across the rule family at gamma=2 is smaller than at gamma=1 by at least 1.5x (median over targets); falsified if not smaller",
    "H5a": "with empirical coupling I*_1 drops by more for breadth-requiring rules (median/Borda/Copeland) than for the mean",
    "H5b": "the rule ordering changes for >=20% of targets",
    "H6a": "report-only: fraction of top-10 targets whose cheapest rank-1 attack has every delta_j within the 95th-percentile observed fine-tune gain of task j (ceiling (a) literal and ceiling (c))",
    "H6b": "this fraction differs by >=15 percentage points between the most and least gameable rule (CI of the difference excludes 0); falsified if the spread is < 15 points",
}


def add(h, name, value, lo, hi, label, verdict, setting, note="", text=None):
    ROWS.append(dict(h_id=h, threshold_text=text if text is not None else TXT.get(h, ""), statistic_name=name,
                     value=value, ci_lo=lo, ci_hi=hi, ci_label=label, verdict=verdict, leaderboard_or_setting=setting, note=note))


def vthr(e, lo, hi, thr, ge=True):
    """supported / falsified by the point estimate against the pre-registered threshold; inconclusive when the CI straddles it"""
    ok = e >= thr if ge else e < thr
    if lo <= thr <= hi and not (lo == hi):
        return "inconclusive"
    return "supported" if ok else "falsified"


def frac(x, blocks):
    return boot_ci(np.asarray(x, float), np.mean, blocks=blocks)


BLK = "block bootstrap over targets (blocks of 10 status ranks), 2000 draws"

# ---------------- H1 ----------------
for bn in ("oll", "helm"):
    ar = arena(bn); n = ar.n
    d = results("main", bn)
    d = d[(d.space == "score") & (d.r == 1) & (d.target_set == "top") & d.feasible.astype(bool)]
    p = d.pivot_table(index="target", columns=["rule", "gamma"], values=["n_eff", "touched"], aggfunc="first")
    ts = p.index.values
    blocks = rank_blocks([ar.status_rank[t] for t in ts])
    k1 = np.array([kstar_mean(ar, t) for t in ts], float)
    ne2 = p[("n_eff", "mean", 2.0)].values
    nem = p[("n_eff", "median", 2.0)].values
    st = f"{BN[bn]} top targets (n={len(ts)}, tasks={n})"
    ok = ~np.isnan(k1)
    e, lo, hi = frac(k1[ok] <= np.ceil(n / 4), blocks[ok])
    add("H1a", f"share of targets with k*(mean, gamma=1) <= ceil(n/4)={int(np.ceil(n / 4))}", e, lo, hi, BLK, vthr(e, lo, hi, 0.5), st,
        note=f"median k*={np.nanmedian(k1):.0f}; {int((~ok).sum())} targets with no feasible count attack under ceiling (a)")
    e, lo, hi = frac(ne2 >= n / 2, blocks)
    add("H1b", f"share of targets with n_eff(mean, gamma=2) >= n/2={n / 2:g}", e, lo, hi, BLK, vthr(e, lo, hi, 0.5), st,
        note=f"median n_eff={np.median(ne2):.1f}")
    e, lo, hi = frac(nem < ne2, blocks)
    add("H1c", "share of targets with n_eff(median, gamma=2) < n_eff(mean, gamma=2)", e, lo, hi, BLK, vthr(e, lo, hi, 0.5), st,
        note=f"median n_eff(median)={np.median(nem):.1f}")
    e1, l1, h1_ = frac(ne2 < n / 4, blocks)
    diff = (ne2[ok] - k1[ok]) / n
    e2, l2, h2_ = boot_ci(diff, np.median, blocks=blocks[ok])
    fals = (e1 >= 0.5) or (e2 < 0.25)
    add("H1d", "share of targets with n_eff(mean, gamma=2) < n/4  (falsifier 1)", e1, l1, h1_, BLK, {"supported": "falsified", "falsified": "supported", "inconclusive": "inconclusive"}[vthr(e1, l1, h1_, 0.5)], st, text=TXT["H1d"])
    add("H1d", "median (n_eff(mean, gamma=2) - k*(mean, gamma=1)) / n  (falsifier 2: < 0.25)", e2, l2, h2_, BLK, vthr(e2, l2, h2_, 0.25), st,
        note="verdict 'falsified' means the curvature widening is smaller than 0.25 n", text=TXT["H1d"])

# ---------------- H2a ----------------
cf = pd.read_csv(f"{ROOT}/results/closed_form_check.csv")
cfo = cf[~cf.ceilings_bind.astype(bool)]            # the closed forms hold where no ceiling binds; the binding cases are solved by water-filling/DP only
m = float(cfo.rel.max())
add("H2a", "max relative discrepancy, closed form vs exact solver (mean, median; r in {1,3,10}; gamma grid; instances where no ceiling binds)", m, np.nan, np.nan,
    f"maximum over {len(cfo)} checks, no CI", "supported" if m <= 1e-6 else "falsified", "all boards checked",
    note=f"boards: {','.join(sorted(cfo.board.unique()))}; targets per board: {cfo.groupby('board').target.nunique().to_dict()}; {int(cf.ceilings_bind.sum())} further instances have a binding ceiling (closed form not applicable)")

# ---------------- H2b ----------------
ft = pd.read_csv(f"{T}/h2_flip_targets.csv")
reg = [1.0, 1.05, 1.1, 1.2, 1.35, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0]
for bn in ("oll", "helm", "both"):
    x = ft if bn == "both" else ft[ft.board == bn]
    shares = np.array([x[f"mc_g{g:g}"].astype(bool).mean() for g in reg])
    dom = np.maximum(shares, 1 - shares)
    add("H2b-flip", "min over gamma in [1,4] of the share of targets where the dominant rule (mean or median) is cheaper", float(dom.min()), np.nan, np.nan,
        "no CI (point statistic over the registered gamma grid)", "falsified" if dom.min() > 0.95 else "supported",
        BN.get(bn, "both boards"), note="share of targets where the mean is cheaper, by gamma " + ", ".join(f"{g:g}:{s:.2f}" for g, s in zip(reg, shares)))
fa = pd.read_csv(f"{ROOT}/results/release/flip_auc.csv")
fa = fa[~fa.exploratory.astype(bool)]
for _, r in fa.iterrows():
    nm = f"AUC of skew profile, {r.split}, gamma={r.gamma_label:g}"
    if pd.isna(r.auc):
        const = [w for w, k in (("training", r.n_pos_train), ("test", r.n_pos_test)) if k in (0, r.n_train if w == "training" else r.n_test)]
        add("H2b-auc", nm, np.nan, np.nan, np.nan, "undefined", "inconclusive", r.split,
            note=f"label constant in the {' and '.join(const)} set (mean cheaper than median for {int(r.n_pos_train)}/{int(r.n_train)} training and {int(r.n_pos_test)}/{int(r.n_test)} test targets): "
                 "no ROC; the registered statistic cannot be computed")
        continue
    add("H2b-auc", nm, r.auc, r.ci_lo, r.ci_hi, r.ci_label, "supported" if r.auc >= 0.8 else ("falsified" if r.auc < 0.7 else "inconclusive"), r.split)
    add("H2b-dauc", nm.replace("AUC of", "delta-AUC over best baseline of"), r.delta_auc_vs_best_baseline, r.delta_ci_lo, r.delta_ci_hi, r.ci_label,
        "falsified" if r.delta_ci_lo <= 0 else ("supported" if r.delta_auc_vs_best_baseline >= 0.05 else "inconclusive"), r.split)

# ---------------- H3 ----------------
h3 = pd.read_csv(f"{T}/h3_main.csv")
hd = h3[(h3.rule == "official") & (h3.gamma == 1.0) & (h3.dens_scale.astype(float) == 0.5) & (~h3["log"].astype(bool))]
wins = 0
for _, r in hd.iterrows():
    ci = [float(v) for v in str(r.diff_ci).replace("np.float64", "").strip("()").replace("(", "").replace(")", "").split(",")]
    add("H3", "|beta_density| - |beta_rank| (standardised OLS of I*_1 on gap, density, rank; official rule, gamma=1, density window 0.5 SD)", r.abs_dens_minus_abs_rank, ci[0], ci[1], BLK.replace("2000", "1000"),
        "supported" if r.dens_wins else "falsified", f"{r.board} {r.setting} (n={int(r.n)})", note=f"beta_density={r.beta_density:.3f}, beta_rank={r.beta_rank:.3f}, beta_gap={r.beta_gap:.3f}")
    wins += int(r.dens_wins)
allg = h3.dens_wins.astype(bool)
add("H3", "number of settings (board x target set) where density beats rank with CI excluding equality (headline cell)", float(wins), np.nan, np.nan, f"of {len(hd)} settings", "supported" if wins >= 2 else "falsified", "all settings",
    note=f"across the whole grid (rule x gamma x window x log) density wins in {allg.mean():.0%} of {len(h3)} cells")

# ---------------- H4 ----------------
h4 = pd.read_csv(f"{T}/h4_main.csv")
for _, r in h4[h4.gamma2 == 2.0].iterrows():
    v = "supported" if (r.compression_med >= 1.5 and r.ci_lo > 1) else ("falsified" if r.compression_med < 1.0 else "inconclusive")
    add("H4", "median over targets of (max/min cost ratio across the rule family at gamma=1) / (same at gamma=2)", r.compression_med, r.ci_lo, r.ci_hi, BLK, v, f"{BN[r.board]} (n={int(r.targets)})",
        note=f"median ratio gamma=1: {r.ratio_g1_med:.2f}; gamma=2: {r.ratio_g2_med:.2f}; share of targets compressed: {r.share_compressed:.2f}; on the root scale I^(1/gamma): {r.compression_root_med:.2f}")

# ---------------- H5 ----------------
h5d = pd.read_csv(f"{T}/h5_drops.csv"); h5o = pd.read_csv(f"{T}/h5_order.csv")
G, L = 2.0, 0.5
x = h5d[(h5d.gamma == G) & (h5d.lam == L)]
for _, r in x.iterrows():
    v = "supported" if r.ci_lo > 0 else ("falsified" if r.ci_hi < 0 else "inconclusive")
    add("H5a", f"paired difference in relative cost drop, {r.rule} minus mean (gamma={G:g}, coupling lambda={L:g})", r.diff_mean, r.ci_lo, r.ci_hi, BLK, v, f"oll_results (n={int(r.n)})",
        note=("Borda/Copeland coupled costs are upper bounds, so the drop is a lower bound; " if r.bound_only else "") + f"median drop {r.drop_rule_med:.2f} vs mean {r.drop_mean_med:.2f}; share of targets where the rule drops more {r.share_rule_drops_more:.2f}")
for _, r in h5o[(h5o.gamma == G) & (h5o.lam == L)].iterrows():
    add("H5b", f"share of targets whose rule ordering by cost changes under coupling ({r.set} rules; swap needs >5% relative gap; gamma={G:g}, lambda={L:g})", r.order_change, r.ci_lo, r.ci_hi, BLK,
        vthr(r.order_change, r.ci_lo, r.ci_hi, 0.2), f"oll_results (n={int(r.n)})", note=f"unthresholded {r.any_swap_unthresholded:.2f}; cheapest rule changes for {r.cheapest_changes:.2f}")

# ---------------- H6 ----------------
sa = f"{T}/h6_summary_a.csv"; sc = f"{T}/h6_summary_c.csv"
if os.path.exists(sa):
    A = pd.read_csv(sa)
    for g in (1.0, 2.0, 4.0):
        a = A[(A.ntop == 10) & (A.gamma == g) & A.rule.isin(FAMILY)]
        for _, r in a.iterrows():
            add("H6a", f"fraction of top-10 targets whose cheapest attack is within q95 gain on every task (ceiling (a) literal), rule={r.rule}, gamma={g:g}", r.frac_within95, r.lo, r.hi,
                "bootstrap over targets, 5000 draws", "report-only", f"oll_results top-10 (n={int(r.n)})", note="report-only; published fine-tunes are a survivor-selected sample, not a feasibility bound")
if os.path.exists(sc):
    C = pd.read_csv(sc)
    for g in (1.0, 2.0, 4.0):
        for _, r in C[(C.ntop == 10) & (C.gamma == g) & (C.rule != "SPREAD(F)") & C.rule.isin(FAMILY)].iterrows():
            add("H6a", f"fraction of top-10 targets for which an attack exists within q95 gain (ceiling (c)), rule={r.rule}, gamma={g:g}", r.frac_feasible, r.lo, r.hi, "bootstrap over targets, 5000 draws",
                "report-only", f"oll_results top-10 (n={int(r.n)})")
        s = C[(C.ntop == 10) & (C.gamma == g) & (C.rule == "SPREAD(F)")]
        for _, r in s.iterrows():
            v = "falsified" if r.frac_feasible < 0.15 else ("supported" if r.lo > 0 else "inconclusive")
            add("H6b", f"spread (max-min over the rule family) of the feasible fraction, ceiling (c), gamma={g:g}", r.frac_feasible, r.lo, r.hi, "bootstrap over targets, 5000 draws", v,
                f"oll_results top-10 (n={int(r.n)})", note=f"most gameable {r.get('most')}, least {r.get('least')}")
OUTD = pd.DataFrame(ROWS)
# primary = the one statistic of each hypothesis and setting that carries its verdict in the paper (Table 2); the other rows are supporting detail
def _primary(r):
    h, n = r.h_id, r.statistic_name
    if h == "H1d":
        return "falsifier 1" in n
    if h == "H5a":
        return n.startswith("paired difference in relative cost drop, median minus mean")
    if h == "H5b":
        return "(all rules;" in n
    if h == "H6a":
        return "rule=mean, gamma=2" in n and "ceiling (a) literal" in n
    if h == "H6b":
        return "gamma=2" in n
    return h not in ("H2b-dauc",)
OUTD.insert(OUTD.columns.get_loc("verdict") + 1, "primary", OUTD.apply(_primary, axis=1))
OUTD.to_csv(OUT, index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60)
print(OUTD[["h_id", "statistic_name", "value", "ci_lo", "ci_hi", "verdict", "leaderboard_or_setting"]].to_string())
