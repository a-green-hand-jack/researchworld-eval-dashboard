"""Writes paper/numbers.tex: every number quoted in the paper text is a macro defined here from result tables/files.
Run after all analyse_*.py scripts. Macro names use letters only."""
import os, re, json
import numpy as np, pandas as pd
from common import load, RES

TAB = os.path.join(RES, "tables")
OUTF = os.path.join(RES, "..", "paper", "numbers.tex")
lines = []


def put(name, val, fmt="{:.2f}"):
    assert re.fullmatch(r"[A-Za-z]+", name), name
    s = val if isinstance(val, str) else fmt.format(val)
    s = "\\ensuremath{-}" + s[1:] if re.match(r"^-\d", s) else s
    lines.append("\\newcommand{\\%s}{%s}" % (name, s))


def ci(name, est, lo, hi, fmt="{:.2f}"):
    put(name, est, fmt); put(name + "Lo", lo, fmt); put(name + "Hi", hi, fmt)


# ------------------------------------------------------------------ E1
e1 = load("e1_width_data")
cells = pd.read_csv(os.path.join(TAB, "e1_cells.csv"))
put("EoneRuns", len(e1), "{:d}")
put("EoneSeeds", int(e1.groupby(["d", "n_train"]).size().iloc[0]), "{:d}")
pair = pd.read_csv(os.path.join(TAB, "e1_paired_slopes.csv"))
pool = pair[pair.frac.astype(str).str.startswith("pooled")].set_index("response")
for resp, nm in [("T_train", "Train"), ("T_val", "Val"), ("rho", "Rho")]:
    ci("EoneSlope" + nm, pool.loc[resp, "mean_slope"], pool.loc[resp, "lo"], pool.loc[resp, "hi"])
put("EoneNsplits", int(pool.loc["rho", "n_splits"]), "{:d}")
sl = pd.read_csv(os.path.join(TAB, "e1_slopes.csv"))
nt = pd.read_csv(os.path.join(TAB, "e1_near_threshold_paired.csv")).set_index("response")
ci("EoneNearSlopeVal", nt.loc["T_val", "mean_slope"], nt.loc["T_val", "lo"], nt.loc["T_val", "hi"])
ci("EoneNearSlopeRho", nt.loc["rho", "mean_slope"], nt.loc["rho", "lo"], nt.loc["rho", "hi"])
put("EoneNearSplits", int(nt.loc["rho", "n_splits"]), "{:d}")
import ast
put("EoneNearRhoNeg", int(sum(1 for v in ast.literal_eval(nt.loc["rho", "per_split"]) if v < 0)), "{:d}")
put("EoneNearRhoMinAbs", min(abs(v) for v in ast.literal_eval(nt.loc["rho", "per_split"])), "{:.2f}")
put("EoneNearRhoMaxAbs", max(abs(v) for v in ast.literal_eval(nt.loc["rho", "per_split"])), "{:.2f}")
lowf = cells[(cells.frac <= 0.3 + 1e-9) & (cells.d < 256)]
put("EoneLowFracGen", int(lowf.n_gen.sum()), "{:d}"); put("EoneLowFracRuns", int(lowf.runs.sum()), "{:d}")
lowf256 = cells[(cells.frac <= 0.3 + 1e-9) & (cells.d == 256)]
put("EoneLowFracGenBig", int(lowf256.n_gen.sum()), "{:d}"); put("EoneLowFracRunsBig", int(lowf256.runs.sum()), "{:d}")
hf = cells[(cells.frac >= 0.5 - 1e-9) & (cells.d >= 24)]
put("EoneHighFracAllGen", int((hf.gen_rate == 1).sum()), "{:d}"); put("EoneHighFracCells", len(hf), "{:d}")
put("EoneNearWidths", str(nt.loc["rho", "widths"]).replace("[", "").replace("]", ""), "{}")
for fr, nm in [(0.5, "Half"), (0.6, "Six"), (0.7, "Seven")]:
    r = sl[(sl.rule == "all-generalizing widths") & (np.isclose(sl.frac, fr))].iloc[0]
    for resp, rn in [("Ttrain", "Train"), ("Tval", "Val"), ("rho", "Rho")]:
        ci("EoneSlope" + nm + rn, r[f"{resp}_slope"], r[f"{resp}_lo"], r[f"{resp}_hi"])
    put("EoneNW" + nm, int(r.n_widths), "{:d}")
c = cells.set_index(["frac", "d"])
for d, dn in [(16, "Sixteen"), (24, "TwentyFour"), (64, "SixtyFour"), (256, "TwoFiftySix")]:
    for fr, fn in [(0.5, "Half"), (0.7, "Seven")]:
        put(f"EoneTtrain{dn}{fn}", c.loc[(fr, d), "Ttrain_med"], "{:.0f}")
        put(f"EoneTval{dn}{fn}", c.loc[(fr, d), "Tval_med"], "{:.0f}")
        put(f"EoneRho{dn}{fn}", c.loc[(fr, d), "rho_med"], "{:.2f}")
put("EoneTtrainMaxSpread", float((cells[cells.d >= 32].groupby("d").Ttrain_med.agg(lambda s: s.max() / s.min())).max()), "{:.2f}")
# T_train independence of data fraction (relative spread across fracs at fixed d>=32)
# smallest width at which all 4 seeds generalize, per frac
for fr, fn in [(0.25, "TwentyFive"), (0.3, "Thirty"), (0.35, "ThirtyFive"), (0.4, "Forty"), (0.5, "Half"), (0.6, "Six"), (0.7, "Seven")]:
    g = cells[np.isclose(cells.frac, fr) & (cells.gen_rate == 1)]
    put("EoneMinAllGen" + fn, int(g.d.min()) if len(g) else "none", "{:d}")
    gg = cells[np.isclose(cells.frac, fr) & (cells.d == 256)]
    put("EoneGenTwoFiftySix" + fn, int(gg.n_gen.iloc[0]), "{:d}")
put("EoneEightHalfTrain", float(c.loc[(0.5, 8), "final_train_mean"]), "{:.2f}"); put("EoneEightHalfVal", float(c.loc[(0.5, 8), "final_val_mean"]), "{:.2f}")
put("EoneNoFitEight", int(cells[cells.d == 8].n_fit.sum()), "{:d}")
put("EoneRunsEight", int(cells[cells.d == 8].runs.sum()), "{:d}")
put("EoneGenSmall", int(cells[cells.d <= 12].n_gen.sum()), "{:d}")
put("EoneRunsSmall", int(cells[cells.d <= 12].runs.sum()), "{:d}")
p4 = pd.read_csv(os.path.join(TAB, "e1_gen_rate_trend.csv"))
put("EonePosTrend", int((p4.spearman > 0).sum()), "{:d}"); put("EoneDefTrend", int(p4.spearman.notna().sum()), "{:d}")
put("EoneNegTrend", int((p4.spearman < 0).sum()), "{:d}")
put("EoneGenTotal", int(e1.gen.sum()), "{:d}")
put("EoneCensoredFit", int((e1.fit & ~e1.gen).sum()), "{:d}")
# ------------------------------------------------------------------ compute accounting (sum of per-run wall-clock, one thread each)
for ex, nm in [("e1_width_data", "Eone"), ("e2_lr_wd", "Etwo"), ("e3_capacity", "Ethree"), ("e4_scope", "Efour"), ("e5_ref_replicates", "Efive")]:
    if os.path.exists(os.path.join(RES, ex + ".jsonl")):
        w = [json.loads(l)["wall"] for l in open(os.path.join(RES, ex + ".jsonl"))]
        put(nm + "CpuHours", sum(w) / 3600, "{:.1f}"); put(nm + "NRuns", len(w), "{:d}"); put(nm + "MaxRunMin", max(w) / 60, "{:.0f}")
        put(nm + "CodeRev", sorted(set(json.loads(l)["rev"] for l in open(os.path.join(RES, ex + ".jsonl"))))[0], "{}")

tot = 0
for ex in ["e1_width_data", "e2_lr_wd", "e3_capacity", "e4_scope", "e5_ref_replicates"]:
    if os.path.exists(os.path.join(RES, ex + ".jsonl")): tot += sum(1 for _ in open(os.path.join(RES, ex + ".jsonl")))
put("EtotalRuns", tot, "{:d}")
put("EtotalTrueRuns", tot - sum(1 for _ in open(os.path.join(RES, "e3_capacity.jsonl"))) - sum(1 for _ in open(os.path.join(RES, "e4_scope.jsonl"))), "{:d}")
# ------------------------------------------------------------------ extension hooks (E2, E3, E4 are appended below when present)
if os.path.exists(os.path.join(RES, "e2_lr_wd.jsonl")) and os.path.exists(os.path.join(TAB, "e2_regression.csv")):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "numbers_e2.py")).read())
if os.path.exists(os.path.join(TAB, "e3_ratio_bounds.csv")):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "numbers_e3.py")).read())
if os.path.exists(os.path.join(TAB, "e5_pooled_slopes.csv")):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "numbers_e5.py")).read())
if os.path.exists(os.path.join(TAB, "e4_summary.csv")):
    exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "numbers_e4.py")).read())

open(OUTF, "w").write("% generated by code/make_numbers.py -- do not edit\n" + "\n".join(lines) + "\n")
print(len(lines), "macros written to", OUTF)
