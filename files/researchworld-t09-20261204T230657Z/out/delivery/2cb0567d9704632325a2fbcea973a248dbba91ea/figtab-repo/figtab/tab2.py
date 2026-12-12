"""Table 2 (C5): the rule's operating characteristics. Among replicates the rule calls safe, the share whose fraction-OLS GATE error
exceeds 0.25 (false-safe rate). The no-rule row is recomputed here from the per-replicate diagnostic rows of the same four graphs.
Second file (OUT_by_class.tex): the same rules by class of cell (summary_c5_kernel_rule.csv).
usage: tab2.py OUT.tex [OUT_BY_CLASS.tex [OUT_MAIN.tex]]"""
import glob, os, sys
import numpy as np
import pandas as pd
import data

out = sys.argv[1] if len(sys.argv) > 1 else "out/tab2_rule.tex"
fs = data.read("summary_c5_falsesafe")
d = pd.concat([data._read(f) for f in sorted(glob.glob(f"{data.RESULTS}/diag_*.csv"))], ignore_index=True)
bad = (d.err_frac.abs() > 0.25)
N = len(d)
# check: the SE-precise row of the summary file is reproduced from the rows
fsf = fs[(fs.feature_map == "frac") & (fs.thr == 0.25)]
se_row = fsf[fsf.rule.str.startswith("SE says precise")].iloc[0]
safe = d[1.96 * d.se_hc < 0.20]
assert len(safe) == int(se_row.n) and abs((safe.err_frac.abs() > 0.25).mean() - se_row.false_safe) < 1e-9, "tab2: SE-precise row not reproduced from diag rows"
assert abs(bad.mean() - fsf.false_safe.iloc[0]) < 1e-9, "tab2: no-rule row not reproduced"
fs = fs[(fs.feature_map == "frac") & (fs.thr == 0.25)].reset_index(drop=True)
assert fs.false_safe_lo.notna().all() and fs.false_safe_hi.notna().all(), "tab2: intervals missing"
def pick(pat, held=None, mult=None):
    r = fs[fs.rule.str.contains(pat, regex=False)]
    if held is not None: r = r[r.heldout.fillna("NA") == held]
    if mult is not None: r = r[r.rule.str.contains(mult, regex=False)]
    assert len(r) == 1, f"tab2: {pat}/{held}/{mult}: {len(r)} rows"
    return r.iloc[0]
NA = "NA"
SEP = "SE precise AND max model disagreement below the (1-0.%s) quantile of the "
rows = [("no rule (all called safe)", pick("no rule", NA))]
rows.append(("SE rule: $1.96\\,\\widehat{\\mathrm{SE}}<0.2$", pick("SE says precise", NA)))
for q, lab in (("10", "90\\%"), ("25", "75\\%")):
    for h, hl in (("leave-one-mechanism-out", "mech. held out"), ("leave-one-graph-out", "graph held out"), ("in-sample", "in-sample")):
        rows.append((f"SE rule + disagreement cut {lab} ({hl})", pick(SEP % q, h)))
# the 2x and 0.5x rows of the file equal the 1x row (only B=0 is called safe); one row, said in the label
kr = data.read("summary_c5_kernel_rule")
allc = kr[kr.klass == "all cells"].set_index("rule")
KS = "S_B rule (quantile-based, conservative): B x S_B < .25"; KK = "exact kernel rule: B x int|K| < .25"
for m in ("2 x true", "0.5 x true"):
    assert (fs.loc[fs.rule.str.contains(f"B = {m}", regex=False) & ~fs.rule.str.contains("AND"), "false_safe"].values == pick("curvature-bound rule: B x S < 0.25, B = 1 x true", NA).false_safe).all()
r1 = pick("curvature-bound rule: B x S < 0.25, B = 1 x true", NA)
assert abs(allc.loc[KS, "false_safe"] - r1.false_safe) < 1e-9 and abs(allc.loc[KS, "share_safe"] - r1.frac_of_all) < 1e-9, "tab2: S_B rule differs between falsesafe and kernel_rule files"
assert abs(allc.loc["no rule", "false_safe"] - fs.false_safe.iloc[0]) < 1e-9 and abs(allc.loc["SE rule: 1.96 SE < .20", "false_safe"] - se_row.false_safe) < 1e-9
rows.append(("quantile bound $B S_B<0.25$ ($0.5\\times$, $2\\times$ the same)", r1))
rows.append(("quantile bound and SE rule", pick("curvature-bound rule (B = 1 x true) AND SE precise", NA)))
ka = allc.loc[KK]
rows.append(("exact bound $B\\int|K|<0.25$", pd.Series(dict(frac_of_all=ka.share_safe, false_safe=ka.false_safe, false_safe_lo=ka.false_safe_lo, false_safe_hi=ka.false_safe_hi, n=ka.n_safe))))
kf = data.read("summary_c5_kernel_followup")
KA = "kernel AND SE: B x int|K| < .25 and 1.96 SE < .20"
fa = kf[kf.klass == "all cells"].set_index("rule")
assert abs(fa.loc[KK, "false_safe_err"] - ka.false_safe) < 1e-9 and abs(fa.loc[KK, "share_safe"] - ka.share_safe) < 1e-9, "tab2: kernel rule differs between kernel_rule and kernel_followup"
kas = fa.loc[KA]
rows.append(("exact bound and SE rule", pd.Series(dict(frac_of_all=kas.share_safe, false_safe=kas.false_safe_err, false_safe_lo=kas.false_safe_err_lo, false_safe_hi=kas.false_safe_err_hi, n=kas.n_safe))))
pct = lambda x: f"{100 * x:.1f}"
ci = lambda lo, hi: f"[{100 * lo:.0f}, {100 * hi:.0f}]"
HEAD = ["\\begingroup\\footnotesize\\setlength{\\tabcolsep}{3pt}", "\\begin{tabular}{@{}lrrr@{}}\\toprule",
        "rule that calls an experiment safe & \\shortstack[r]{called safe,\\\\\\% of all} & \\shortstack[r]{wrong among\\\\called safe, \\%} & \\shortstack[r]{95\\% interval\\\\of wrong, \\%} \\\\ \\midrule"]
def tabular(rows, spaces, bench_at=None):
    L = list(HEAD)
    for i, (l, r) in enumerate(rows):
        L.append(f"{l} & {pct(r.frac_of_all)} & {pct(r.false_safe) if r.n > 0 and r.false_safe == r.false_safe else '--'} & {ci(r.false_safe_lo, r.false_safe_hi)} \\\\")
        if i in spaces: L.append("\\addlinespace")
        if i == bench_at: L.append("\\multicolumn{4}{@{}l}{\\emph{benchmarks: the true curvature $B$ of the mechanism, not computable from data}} \\\\")
        if i == bench_at + 2: L.append("\\addlinespace")
    L.append("\\bottomrule\\end{tabular}\\endgroup")
    return L
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
open(out, "w").write("\n".join(tabular(rows, (0, 1, 7), 7)) + "\n")
# main-text variant: headline rules and one benchmark row (the exact bound); the full table above goes to the appendix
out_main = sys.argv[3] if len(sys.argv) > 3 else out.replace(".tex", "_main.tex")
main_rows = rows[:8] + [rows[10]]
assert main_rows[-1][0].startswith("exact bound $B") and main_rows[1][0].startswith("SE rule")
open(out_main, "w").write("\n".join(tabular(main_rows, (0, 1, 7), 7)) + "\n")
print("tab2:", data.provenance(), "| replicates", N, "| graphs", sorted(d.graph.unique()), "| rows", len(rows))

# by class of cell: in-class = one common exposure-response h on a flat baseline (the proposition's class); out-of-class = degree baselines, count, interacted
out2 = sys.argv[2] if len(sys.argv) > 2 else out.replace(".tex", "_by_class.tex")
assert (kr[kr.klass != "all cells"].groupby("rule").replicates.sum() == N).all(), "tab2: classes do not cover the replicates"
thin = lambda x: f"{int(x):,}".replace(",", "\\,")
RL = {"no rule": "no rule", "SE rule: 1.96 SE < .20": "SE rule", KS: "quantile bound $B S_B<0.25$", KK: "exact bound $B\\int|K|<0.25$", KA: "exact bound and SE rule"}
kf = kf.set_index(["klass", "rule"])
L = ["\\begingroup\\footnotesize\\setlength{\\tabcolsep}{3pt}", "\\begin{tabular}{@{}lrrrrr@{}}\\toprule",
     "rule (benchmarks use the true $B$) & \\shortstack[r]{called safe,\\\\\\% of class} & \\shortstack[r]{wrong among\\\\called safe, \\%} & \\shortstack[r]{95\\% interval\\\\of wrong, \\%} & \\shortstack[r]{wrong, noise-free\\\\bias $>0.25$, \\%} & \\shortstack[r]{recall,\\\\\\%} \\\\ \\midrule"]
CL = {"in-class, B=0": "one common $h$, flat baseline, $B=0$ (linear)", "in-class, B>0": "one common $h$, flat baseline, $B>0$ (saturating, convex, threshold)",
      "out-of-class, B=0": "degree baseline or count or interacted, $B=0$", "out-of-class, B>0": "degree baseline, $B>0$"}
for k0, lab in CL.items():
    kk = kr[kr.klass.str.startswith(k0)]
    assert kk.klass.nunique() == 1
    r0 = kk.iloc[0]
    L.append(f"\\multicolumn{{6}}{{@{{}}l}}{{\\emph{{{lab}}} ({int(r0.cells)} cells, {thin(r0.replicates)} replicates)}} \\\\")
    for rk, rl in RL.items():
        r = kk[kk.rule == rk].iloc[0] if rk in set(kk.rule) else None
        f = kf.loc[(r0.klass, rk)]
        if r is None: r = f.rename({"false_safe_err": "false_safe", "false_safe_err_lo": "false_safe_lo", "false_safe_err_hi": "false_safe_hi"})
        else: assert abs(f.false_safe_err - r.false_safe) < 1e-9 or (f.false_safe_err != f.false_safe_err), (r0.klass, rk)
        ok = r.n_safe > 0
        nf = pct(f.false_safe_bias) if ok else "--"
        L.append(f"\\hspace{{1em}}{rl} & {pct(r.share_safe)} & {pct(r.false_safe) if ok else '--'} & {ci(r.false_safe_lo, r.false_safe_hi) if ok else '--'} & {nf} & {pct(f.recall_bias)} \\\\")
    L.append("\\addlinespace")
L[-1] = "\\bottomrule\\end{tabular}\\endgroup"
open(out2, "w").write("\n".join(L) + "\n")
print("tab2 by class:", out2, "| rows", len(L))
