"""LaTeX table fragments from results/tables/*.csv. usage: python make_tables.py TABLE_DIR OUT_DIR"""
import sys, os, numpy as np, pandas as pd
T, O = sys.argv[1], sys.argv[2]; os.makedirs(O, exist_ok=True)
g = pd.read_csv(f"{T}/gap.csv"); m = pd.read_csv(f"{T}/methods.csv"); c = pd.read_csv(f"{T}/claims.csv"); cp = pd.read_csv(f"{T}/compare.csv"); pr = pd.read_csv(f"{T}/gauss_pred.csv")
LAB = {"m0": "Naive (reuse $S$)", "m1_0.2": "Holdout 20\\%", "m1_0.5": "Holdout 50\\%", "m2": "5-fold cross-fit", "m3": "Bootstrap optimism corr.", "m4": "Max-$t$ band",
       "m5": "Hybrid conditional", "m5c": "Conditional", "m6": "Fresh $+50\\%$ items", "m8": "EB shrinkage$^\\dagger$"}
def w(name, s): open(f"{O}/{name}.tex", "w").write(s)

def tab_gap(world, name):
    d = g[(g.world == world) & (g["proc"] == "grid") & g.m.isin([2, 5, 15, 45, 90])].merge(pr[pr.world == world], on=["world", "n", "m"])
    s = "\\begin{tabular}{rrrrrr}\\toprule\n$m$ & " + " & ".join(f"$n={n}$" for n in [50, 100, 200, 400]) + " \\\\\\midrule\n"
    for mm in [2, 5, 15, 45, 90]:
        row = [f"{mm}"]
        for n in [50, 100, 200, 400]:
            r = d[(d.m == mm) & (d.n == n)].iloc[0]; row.append(f"{r.gap:.2f}\\,({r.pred:.2f})")
        s += " & ".join(row) + " \\\\\n"
    s = s.replace("rrrrrr", "rrrrr") + "\\bottomrule\\end{tabular}\n"; w(name, s)

def tab_methods(world, n, mm, name, proc="grid", keys=("m0", "m1_0.2", "m1_0.5", "m2", "m3", "m4", "m5", "m5c", "m6", "m8")):
    d = m[(m.world == world) & (m["proc"] == proc) & (m.n == n) & (m.m == mm)].set_index("method")
    s = "\\begin{tabular}{lrrrr}\\toprule\nReport & bias (pp) & RMSE (pp) & coverage & width (pp) \\\\\\midrule\n"
    for k in keys:
        if k not in d.index: continue
        r = d.loc[k]; b = f"{r.bias:+.2f}" if abs(r.bias) < 20 else "n/a"; rm = f"{r.rmse:.2f}" if r.rmse < 50 else "n/a"
        s += f"{LAB[k]} & {b}$\\pm${1.96*r.bias_se:.2f} & {rm} & {r.cover:.3f} & {r.width:.1f} \\\\\n" if b != "n/a" else f"{LAB[k]} & {b} & {rm} & {r.cover:.3f} & {r.width:.1f} \\\\\n"
    s += "\\bottomrule\\end{tabular}\n"; w(name, s)

def tab_methods_grid(world, keys, name, mms=(15, 90), proc="grid"):
    """bias / coverage for each method over n, for each m"""
    s = "\\begin{tabular}{ll" + "r" * 4 + "|" + "r" * 4 + "}\\toprule\n & & \\multicolumn{4}{c|}{bias (pp)} & \\multicolumn{4}{c}{coverage}\\\\\n$m$ & Report & " + " & ".join(f"{n}" for n in [50, 100, 200, 400]) * 1 + " & " + " & ".join(f"{n}" for n in [50, 100, 200, 400]) + " \\\\\\midrule\n"
    for mm in mms:
        d = m[(m.world == world) & (m["proc"] == proc) & (m.m == mm)]
        for i, k in enumerate(keys):
            x = d[d.method == k].set_index("n")
            if len(x) == 0: continue
            bs = [f"{x.loc[n].bias:+.2f}" if abs(x.loc[n].bias) < 20 else "n/a" for n in [50, 100, 200, 400]]
            cs = [f"{x.loc[n].cover:.2f}" for n in [50, 100, 200, 400]]
            s += (f"{mm}" if i == 0 else "") + f" & {LAB[k]} & " + " & ".join(bs) + " & " + " & ".join(cs) + " \\\\\n"
        s += "\\midrule\n"
    s = s.rsplit("\\midrule\n", 1)[0] + "\\bottomrule\\end{tabular}\n"; w(name, s)

def tab_claims(world, name):
    d = c[(c.world == world) & (c.m == 89)]
    s = "\\begin{tabular}{llrrrr}\\toprule\nBaseline & Claim rule & $n=50$ & $100$ & $200$ & $400$ \\\\\\midrule\n"
    for b in ["default", "oracle"]:
        for k, l in [("claim_naive", "naive"), ("claim_holdout", "holdout 50\\%"), ("claim_maxt", "max-$t$ band")]:
            x = d[(d.baseline == b) & (d.method == k)].set_index("n")
            s += f"{b} & {l} & " + " & ".join(f"{100*x.loc[n].false_claim_rate:.1f}\\% ({100*x.loc[n].claim_rate:.0f}\\%)" for n in [50, 100, 200, 400]) + " \\\\\n"
    s += "\\bottomrule\\end{tabular}\n"; w(name, s)

def tab_compare(world, name):
    d = cp[cp.world == world]
    s = "\\begin{tabular}{llrrrr}\\toprule\nComparison & Report & $n=50$ & $100$ & $200$ & $400$ \\\\\\midrule\n"
    for dsg, l in [("unequal", "A: $m{=}90$ vs B: $m{=}5$"), ("equal", "A,B: $m{=}15$ each")]:
        for rp, rl in [("naive", "naive"), ("holdout50", "holdout 50\\%")]:
            x = d[(d.design == dsg) & (d.report == rp)].set_index("n")
            s += f"{l} & {rl} & " + " & ".join(f"{x.loc[n].overstatement:+.2f}" for n in [50, 100, 200, 400]) + " \\\\\n"
    s += "\\bottomrule\\end{tabular}\n"; w(name, s)

if __name__ == "__main__":
    for wd in ["r15", "r05", "null15"]:
        if not (g.world == wd).any(): continue
        tab_gap(wd, f"gap_{wd}")
        for n, mm in [(100, 90), (200, 15), (50, 90), (400, 90), (100, 15), (200, 90), (400, 15), (50, 15)]: tab_methods(wd, n, mm, f"methods_{wd}_n{n}_m{mm}")
        tab_methods_grid(wd, ["m0", "m1_0.2", "m1_0.5", "m2", "m3", "m4", "m5", "m6", "m8"], f"methods_grid_{wd}")
    for wd in ["r15", "r05"]:
        if (c.world == wd).any(): tab_claims(wd, f"claims_{wd}"); tab_compare(wd, f"compare_{wd}")

# ---------------------------------------------------------------- appendix tables
import json
def tab_synth(name, n=100, mm=90):
    s = pd.read_csv(f"{T}/synth_summary.csv")
    d = s[(s.n == n) & (s.m == mm)]
    rows = "\\begin{tabular}{rr|rr|rr|rr|rr|rr}\\toprule\n$\\tau$ & $s_e$ & \\multicolumn{2}{c|}{naive} & \\multicolumn{2}{c|}{holdout 50\\%} & \\multicolumn{2}{c|}{bootstrap corr.} & \\multicolumn{2}{c|}{max-$t$} & \\multicolumn{2}{c}{hybrid cond.} \\\\\n & & bias & cov. & bias & cov. & bias & cov. & bias & cov. & bias & cov. \\\\\\midrule\n"
    for tau in ["0.0", "0.1", "0.3"]:
        for se in ["0.3", "1.0"]:
            x = d[d.world == f"synth_{tau}_{se}"].set_index("method")
            rows += f"{tau} & {se} & " + " & ".join(f"{x.loc[k].bias:+.2f} & {x.loc[k].cover:.2f}" for k in ["m0", "m1_0.5", "m3", "m4", "m5"]) + " \\\\\n"
    w(name, rows + "\\bottomrule\\end{tabular}\n")

def tab_adapt(world, name):
    d = m[(m.world == world) & (m["proc"].isin(["grid", "sh", "coord"])) & (m.m == 90) & (m.n.isin([100, 200, 400])) & m.method.isin(["m0", "m1_0.5", "m2", "m3", "m4", "m8"])]
    s = "\\begin{tabular}{llrrr|rrr}\\toprule\n & & \\multicolumn{3}{c|}{bias (pp)} & \\multicolumn{3}{c}{coverage} \\\\\nProcedure & Report & 100 & 200 & 400 & 100 & 200 & 400 \\\\\\midrule\n"
    names = {"grid": "grid", "sh": "succ.\\ halving", "coord": "coord.\\ ascent"}
    for p in ["grid", "sh", "coord"]:
        for i, k in enumerate(["m0", "m1_0.5", "m2", "m3", "m4", "m8"]):
            x = d[(d["proc"] == p) & (d.method == k)].set_index("n")
            if len(x) < 3: continue
            s += (names[p] if i == 0 else "") + f" & {LAB[k]} & " + " & ".join(f"{x.loc[n].bias:+.2f}" for n in [100, 200, 400]) + " & " + " & ".join(f"{x.loc[n].cover:.2f}" for n in [100, 200, 400]) + " \\\\\n"
        s += "\\midrule\n"
    w(name, s.rsplit("\\midrule\n", 1)[0] + "\\bottomrule\\end{tabular}\n")

def tab_hyp(name):
    H = json.load(open(f"{T}/hypotheses.json")); r = H["H5_r15"]
    def st(b): return "supported" if b else "not supported"
    rows = [
     ("H1 gap $\\ge2$ pp, CI$>0$ ($n{=}100,m{=}90$)", f"{H['H1_r15']['gap']:.2f} [{H['H1_r15']['ci'][0]:.2f}, {H['H1_r15']['ci'][1]:.2f}] pp", st(H['H1_r15']['supported'])),
     ("H2a slope of log gap on log $n$ in $[-0.8,-0.3]$", f"{H['H2a_r15']['slope']:.2f} [{H['H2a_r15']['ci'][0]:.2f}, {H['H2a_r15']['ci'][1]:.2f}]", st(H['H2a_r15']['supported'])),
     ("H2b gap($m{=}90$)$-$gap($m{=}5$)$>0$, monotone in $m$", f"{H['H2b_r15_n100']['diff']:.2f} pp ($n{{=}}100$), {H['H2b_r15_n200']['diff']:.2f} pp ($n{{=}}200$); monotone: {H['H2b_r15_monotone']}", st(H['H2b_r15_n100']['supported'] and H['H2b_r15_n200']['supported'] and H['H2b_r15_monotone'])),
     ("H2c Gaussian prediction within $\\max(0.5\\text{pp},25\\%)$ in $\\ge80\\%$ cells", f"{100*H['H2c_r15']['frac_ok']:.0f}\\% of {H['H2c_r15']['cells']} cells; max abs. err. {H['H2c_r15']['max_abs_err']:.2f} pp", st(H['H2c_r15']['supported'])),
     ("H2d gap(low spread)$-$gap(random 18)$>0$ ($n{=}100$)", f"{H['H2d_r15_n100']['low_minus_high']:.2f} [{H['H2d_r15_n100']['ci'][0]:.2f}, {H['H2d_r15_n100']['ci'][1]:.2f}] pp", st(H['H2d_r15_n100']['supported'])),
    ]
    s = "\\begin{tabular}{p{6.2cm}p{4.6cm}l}\\toprule\nPre-specified rule & Result (Qwen2.5-1.5B) & Verdict \\\\\\midrule\n"
    for a, b, c_ in rows: s += f"{a} & {b} & {c_} \\\\\n"
    s += "\\midrule\n\\multicolumn{3}{l}{H5 reliability (|bias| interval within $\\pm1$ pp and coverage $\\ge94\\%$ in all 12 cells, grid, $m\\in\\{15,45,90\\}$)}\\\\\n"
    for k in ["m0", "m1_0.2", "m1_0.5", "m2", "m3", "m4", "m5", "m6", "m8"]:
        if k in r: s += f"\\quad {LAB[k]} & max $|$bias$|$ {r[k]['max_abs_bias']:.2f} pp; min coverage {r[k]['min_cover']:.2f} & {'reliable' if r[k]['reliable'] else 'not reliable'} \\\\\n"
    w(name, s + "\\bottomrule\\end{tabular}\n")

if __name__ == "__main__":
    tab_synth("synth_n100_m90"); tab_synth("synth_n50_m90", n=50)
    for wd in ["r15", "r05"]:
        if (m.world == wd).any(): tab_adapt(wd, f"adapt_{wd}")
    tab_hyp("hyp_r15")
