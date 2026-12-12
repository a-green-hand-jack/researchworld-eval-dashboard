"""C5: the exact worst-case bias B x int|K| of the fraction-map GATE estimate (run_diag_bound.py) scored beside the quantile-based S_B
bound of analyze_diag.py, by class of cell (in-class: one common h and no degree-dependent baseline; out-of-class otherwise).
Writes results/summary_c5_kernel_rule.csv (calls-safe share and false-safe rate with cell-clustered intervals) and
summary_c5_kernel_tightness.csv (bound / realised noise-free |bias|); summary_c5_kernel_followup.csv (per class and rule: share safe, false-safe
against |error| > .25 and against the noise-free bias, recall = share of the replicates truly within tolerance that the rule calls safe, for
the S_B, kernel, SE and combined 'kernel AND SE' rules); summary_c5_kernel_signed.csv (sign-constrained worst case B x max(int K+, int K-) for the
sign-definite mechanisms sat (h'' <= 0) and convex (h'' >= 0), beside the unsigned B x int|K|)."""
import glob
import os
import warnings

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
from gatelib import mechanisms as mechs

warnings.filterwarnings("ignore")
R = os.path.join(os.path.dirname(__file__), "..", "results")
df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{R}/diag_*.csv"))], ignore_index=True)
NBF = 2000
CELL = ["graph", "mech", "dbar", "beta_deg", "p"]
df["cell"] = df.groupby(CELL).ngroup()

# ---------------------------------------------------------------- exact worst-case bias B x int|K| (run_diag_bound.py), by class of cell
# K(t): kernel of the fraction-map OLS GATE estimate on noise-free outcomes (bias = int h'' K dt for one common h and a constant
# baseline), so over |h''| <= B the bias is at most B int|K|. S_B (above) is the quantile-based, conservative alternative.
bd_ = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{R}/diagbound_*.csv"))], ignore_index=True)
kc = ["graph", "dbar", "mech", "beta_deg", "p", "rep"]
dk = df.merge(bd_[kc + ["B", "intK", "intKp", "intKm", "bias_free", "bias_kernel"]], on=kc, how="left", validate="one_to_one")
dk["B"] = dk.mech.map({m: mechs.curvature_bound(m) for m in dk.mech.unique()})   # exact zero for linear (the run files hold rounding noise)
assert dk.intK.notna().all() and len(dk) == len(df)
ONE_H = ["linear", "sat", "convex", "thresh75"]
dk["klass"] = np.select([(dk.mech.isin(ONE_H)) & (dk.beta_deg == 0) & (dk.B > 0), (dk.mech == "linear") & (dk.beta_deg == 0),
                         (dk.B == 0)], ["in-class, B>0 (sat, convex, thresh75; no degree baseline)", "in-class, B=0 (linear; no degree baseline)",
                                              "out-of-class, B=0 (count, interact, linear with degree baseline)"],
                        default="out-of-class, B>0 (sat, convex, thresh75 with degree baseline)")
dk["SB"] = 0.5 * ((1 - dk.qlo) ** 2 + dk.qhi ** 2)
dk["bound_SB"] = dk.B * dk.SB
dk["bound_K"] = dk.B * dk.intK
dk["bad"] = dk.err_frac.abs() > 0.25
rr_ = np.random.default_rng(2)
krows, trows = [], []
for kl, g in list(dk.groupby("klass")) + [("all cells", dk)]:
    cells = g.cell.unique()
    cidx = {c: np.where(g.cell.values == c)[0] for c in cells}
    for rule, safe in [("no rule", np.ones(len(g), bool)), ("S_B rule (quantile-based, conservative): B x S_B < .25", (g.bound_SB < 0.25).values),
                       ("exact kernel rule: B x int|K| < .25", (g.bound_K < 0.25).values),
                       ("SE rule: 1.96 SE < .20", (1.96 * g.se__frac < 0.20).values)]:
        bad = g.bad.values
        ns = np.array([safe[cidx[c]].sum() for c in cells], float)
        nb = np.array([(safe & bad)[cidx[c]].sum() for c in cells], float)
        nt = np.array([len(cidx[c]) for c in cells], float)
        fs_, sh_ = [], []
        for _ in range(NBF):
            pk = rr_.integers(0, len(cells), len(cells))
            sh_.append(ns[pk].sum() / nt[pk].sum())
            if ns[pk].sum() > 0:
                fs_.append(nb[pk].sum() / ns[pk].sum())
        krows.append(dict(klass=kl, rule=rule, cells=len(cells), replicates=len(g), n_safe=int(safe.sum()), share_safe=safe.mean(),
                          share_safe_lo=np.percentile(sh_, 2.5), share_safe_hi=np.percentile(sh_, 97.5),
                          false_safe=nb.sum() / ns.sum() if ns.sum() else np.nan,
                          false_safe_lo=np.percentile(fs_, 2.5) if len(fs_) > 50 else np.nan, false_safe_hi=np.percentile(fs_, 97.5) if len(fs_) > 50 else np.nan,
                          share_bad=bad.mean(),
                          # share of called-safe replicates whose noise-free (expected-outcome) bias exceeds .25: zero where the bound applies
                          bias_false_safe=(np.abs(g.bias_free.values)[safe] > 0.25).mean() if safe.any() else np.nan))
    ab = g.bias_free.abs()
    ok = (g.B > 0) & (ab > 1e-3)
    if ok.any():
        for nm, bnd in [("B x S_B", g.bound_SB), ("B x int|K|", g.bound_K)]:
            q = (bnd[ok] / ab[ok])
            trows.append(dict(klass=kl, bound=nm, replicates=int(ok.sum()), median_bound=bnd[ok].median(), median_abs_bias_noise_free=ab[ok].median(),
                              ratio_median=q.median(), ratio_q25=q.quantile(.25), ratio_q75=q.quantile(.75),
                              valid_share=(ab[ok] <= bnd[ok] + 1e-6).mean()))
ks = pd.DataFrame(krows)
ks.to_csv(f"{R}/summary_c5_kernel_rule.csv", index=False)
ts = pd.DataFrame(trows)
ts.to_csv(f"{R}/summary_c5_kernel_tightness.csv", index=False)
print("\nexact worst-case bias B x int|K| beside S_B, threshold .25, fraction map, B = true max|h''| (replicates of the diag files)")
print(ks.round(3).drop(columns=["share_safe_lo", "share_safe_hi"]).to_string())
print("\nratio of the bound to the realised noise-free |bias| (replicates with B>0 and |bias|>.001)")
print(ts.round(3).to_string())
chk = dk[dk.klass.str.startswith("in-class, B>0")]
print("kernel identity on in-class B>0 replicates: max |bias_free - int h'' K dt| =", float((chk.bias_free - chk.bias_kernel).abs().max()).__round__(4))


# ---------------------------------------------------------------- follow-up: recall, noise-free-bias false-safe, combined rule, signed classes
dk["se_ok"] = 1.96 * dk.se__frac < 0.20
dk["tol_bias"] = dk.bias_free.abs() <= 0.25        # truly within tolerance, noise-free
dk["tol_err"] = ~dk.bad                            # within tolerance, realised error
dk["bound_signed"] = dk.B * np.maximum(dk.intKp, dk.intKm)
rr2 = np.random.default_rng(3)


def ratio_ci(cells_idx, num, den, nb=NBF):
    """ratio sum(num)/sum(den) over replicates, with cell-clustered bootstrap interval; num, den: per-cell sums (arrays)."""
    est = num.sum() / den.sum() if den.sum() > 0 else np.nan
    bs = []
    for _ in range(nb):
        pk = rr2.integers(0, len(num), len(num))
        if den[pk].sum() > 0:
            bs.append(num[pk].sum() / den[pk].sum())
    lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) > 50 else (np.nan, np.nan))
    return est, lo, hi


def rule_stats(g, rules, label):
    cells = g.cell.unique()
    cidx = {c: np.where(g.cell.values == c)[0] for c in cells}
    cs = lambda v: np.array([v[cidx[c]].sum() for c in cells], float)
    nt = cs(np.ones(len(g), bool))
    tb, te = g.tol_bias.values, g.tol_err.values
    out = []
    for rname, safe in rules:
        ns = cs(safe)
        row = dict(klass=label, rule=rname, cells=len(cells), replicates=len(g), n_safe=int(safe.sum()))
        for k, (num, den) in dict(share_safe=(ns, nt),
                                  false_safe_err=(cs(safe & ~te), ns),            # called safe and |error| > .25
                                  false_safe_bias=(cs(safe & ~tb), ns),           # called safe and noise-free |bias| > .25
                                  recall_bias=(cs(safe & tb), cs(tb)),            # of the replicates with noise-free |bias| <= .25, share called safe
                                  recall_err=(cs(safe & te), cs(te))).items():    # of the replicates with |error| <= .25, share called safe
            e, lo, hi = ratio_ci(cidx, num, den)
            row.update({k: e, k + "_lo": lo, k + "_hi": hi})
        row["n_within_tol_bias"] = int(tb.sum()); row["n_within_tol_err"] = int(te.sum())
        out.append(row)
    return out


frows = []
for kl, g in list(dk.groupby("klass")) + [("all cells", dk)]:
    rules = [("no rule", np.ones(len(g), bool)),
             ("S_B rule (quantile-based, conservative): B x S_B < .25", (g.bound_SB < 0.25).values),
             ("exact kernel rule: B x int|K| < .25", (g.bound_K < 0.25).values),
             ("SE rule: 1.96 SE < .20", g.se_ok.values),
             ("kernel AND SE: B x int|K| < .25 and 1.96 SE < .20", ((g.bound_K < 0.25) & g.se_ok).values)]
    frows += rule_stats(g, rules, kl)
fu = pd.DataFrame(frows)
fu.to_csv(f"{R}/summary_c5_kernel_followup.csv", index=False)
print("\nfollow-up: share safe, false-safe (|error| and noise-free bias), recall (share of within-tolerance replicates called safe)")
print(fu[["klass", "rule", "n_safe", "share_safe", "false_safe_err", "false_safe_bias", "recall_bias", "recall_bias_lo", "recall_bias_hi", "recall_err"]].round(3).to_string())

# signed classes: sat is concave (h'' < 0 everywhere), convex has h'' > 0 everywhere; thresh75 changes sign (not sign-definite, not reported)
srows = []
for (mn, kl), g in dk[dk.mech.isin(["sat", "convex"])].groupby(["mech", "klass"]):
    rules = [("unsigned: B x int|K| < .25", (g.bound_K < 0.25).values),
             ("signed: B x max(int K+, int K-) < .25", (g.bound_signed < 0.25).values),
             ("signed AND SE", ((g.bound_signed < 0.25) & g.se_ok).values)]
    ab = g.bias_free.abs(); ok = ab > 1e-3
    for rname, safe in rules:
        r = rule_stats(g, [(rname, safe)], kl)[0]
        r.update(mech=mn, median_bound_unsigned=g.bound_K[ok].median(), median_bound_signed=g.bound_signed[ok].median(),
                 ratio_unsigned_median=(g.bound_K[ok] / ab[ok]).median(), ratio_signed_median=(g.bound_signed[ok] / ab[ok]).median(),
                 ratio_signed_q25=(g.bound_signed[ok] / ab[ok]).quantile(.25), ratio_signed_q75=(g.bound_signed[ok] / ab[ok]).quantile(.75),
                 signed_valid_share=(ab[ok] <= g.bound_signed[ok] + 1e-6).mean(), median_abs_bias=ab[ok].median())
        srows.append(r)
sg = pd.DataFrame(srows)
sg.to_csv(f"{R}/summary_c5_kernel_signed.csv", index=False)
print("\nsigned-class worst case (sat: h'' <= 0, convex: h'' >= 0)")
print(sg[["mech", "klass", "rule", "n_safe", "share_safe", "false_safe_err", "false_safe_bias", "recall_bias", "ratio_unsigned_median", "ratio_signed_median", "ratio_signed_q25", "ratio_signed_q75", "signed_valid_share"]].round(3).to_string())
