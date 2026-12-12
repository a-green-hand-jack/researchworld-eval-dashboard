"""T2: scorecard of the claims, one row per claim and arm: estimate with its 95 % interval and the verdict of the frozen rule.

Every number and verdict word is read from experiment-repo's delivered files (claims_v2b.json, claims_v2c.json, <arm>/summary.json,
boundary_delta.json). For C1 and C2 (v1) the verdict is the rule applied to the file's own flags (r_excludes_1, beta_excludes).
C8 position, delta_ws - delta_std, the C10b detectable shift and the C11 decomposition are read from experiment-repo's requests_rev21*.json (analysis/requests_rev21*.py);
they are looked up in RESULTS_DIR/claims, else in the optional third argument.
Where analysis has not delivered an output for a clause of a rule, the cell says so (see `open_items` in the log); nothing is computed here.
Claims are named as the paper names them (paper-repo requests on figtab-repo#4); no process column (the Setup says which amendment froze what).
writes OUT_TEX (part a) and OUT_TEXb.tex (part b, from the width-stable contrasts on).
C11 time exponents (2-step rerun and 20-step bounds) are read from c11_time_exponents_fine.json in RESULTS_DIR/claims (or the third argument) when it exists.
usage: python -I figtab/t2_scorecard.py RESULTS_DIR OUT_TEX [REQUESTS_DIR]      (RESULTS_DIR = paper-repo results/; REQUESTS_DIR = experiment-repo tables/claims)
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

R, out = Path(sys.argv[1]), sys.argv[2]
J = lambda p: json.load(open(R / p))
def Q(name):
    for d in (R / "claims", Path(sys.argv[3]) if len(sys.argv) > 3 else None):
        if d is not None and (d / name).exists(): return json.load(open(d / name))
    sys.exit(f"{name} not found (pass experiment-repo tables/claims as the third argument)")
c8 = Q("requests_rev21_c8_position.json")["c8_position"]
dws = Q("requests_rev21_delta_ws_std.json")["delta_ws_std"]["matched_cells_paired"]
d32 = Q("requests_rev21b_delta32.json")["delta_ws_std_d_ge_32"]
dec = Q("requests_rev21_c11_decomp.json")
pw = Q("requests_rev21b_power.json")["C10b_power"]
b, c = J("claims/claims_v2b.json"), J("claims/claims_v2c.json")
S = {a: J(f"{a}/summary.json") for a in ("std53", "p43", "ws")}
dl = {a: J(f"{a}/boundary_delta.json") for a in ("std53", "p43", "ws")}
num = lambda v, d=2: f"{v:.{d}f}".replace("-", "$-$")
cis = lambda v, d=2: f"[{num(v[0], d)}, {num(v[1], d)}]"
est = lambda x, d=2: f"{num(x['est'], d)} {cis(x['ci'], d)}"
esc = lambda s: s.replace("_", r"\_").replace("&", r"\&").replace("%", r"\%").replace("<", "$<$").replace(">", "$>$")
CONF, EXPL = "confirmatory", "exploratory"
rows, open_items = [], []   # (claim, arm, estimate, verdict); a blank claim continues the one above
ARM = {"std53": "$p$=53 standard", "p43": "$p$=43", "ws": "width-stable"}
LAB = {"std53": EXPL, "p43": CONF, "ws": CONF}
arm = lambda a: f"{ARM[a]}, {LAB[a]}"
# the capacity statistics r-hat and beta-hat of the p=53 standard arm were frozen in v1 before any Tier-1 run (experiment-repo#13): confirmatory
LAB_CAP = {**LAB, "std53": CONF}
arm_cap = lambda a: f"{ARM[a]}, {LAB_CAP[a]}"
ORDER = ("std53", "p43", "ws")
for k, a in enumerate(ORDER):
    s = S[a]
    rows.append(("capacity edge tracks $d_{\\rm mem}$ ($r=\\hat\\beta\\hat\\gamma=1$); refuted if the CI of $r$ excludes 1" if k == 0 else "", arm_cap(a), f"$\\hat r$ {num(s['r_hat'], 1)} {cis(s['r_ci'], 1)}", "refuted" if s["r_excludes_1"] else "not refuted"))
for k, a in enumerate(ORDER):
    s = S[a]
    rows.append(("edge exponent $\\beta$; refuted if the CI excludes $0.5$, $1$ and $1.2$" if k == 0 else "", arm_cap(a), f"$\\hat\\beta$ {num(s['beta_hat'], 1)} {cis(s['beta_ci'], 1)}", "refuted" if all(s["beta_excludes"].values()) else "not refuted"))
V1 = {a: J(f"claims/v1_verdicts_{a}.json")[a] for a in ("std53_all", "p43", "ws")}
for k, a in enumerate(("std53_all", "ws", "p43")):
    g = V1[a]["P2_G"]; ar = {"std53_all": "std53", "ws": "ws", "p43": "p43"}[a]
    if g["f_on_grid_and_ge_f_min"]:
        gs = [g[f"G@{f}"]["est"] for f in g["f_on_grid_and_ge_f_min"]]
        assert "not triggered" in g["verdict"] and not any(q["ci_wholly_beyond_0p02"] for q in g["pairs"])
        e_, o_ = f"$G={num(min(gs))}$ at $f\\in\\{{{','.join(str(f).lstrip('0') for f in g['f_on_grid_and_ge_f_min'])}\\}}$; pair differences {num(max(abs(q['diff']) for q in g['pairs']))}", "not triggered (ceiling)"
    else:
        assert "not computable" in g["verdict"]; e_, o_ = "---", "not computable"
    rows.append(("generalization floor $G(f)$ at $d\\ge91$: refuted if a pair of $f$ differs by $>0.02$, CI wholly beyond" if k == 0 else "", f"{ARM[ar]}, {EXPL}", e_, o_))
d43 = dl["p43"]
dfs = {k: v for k, v in c8.items() if k.startswith("df_hi@") and not np.isnan(v["est"])}
bad = [k for k, v in dfs.items() if abs(v["est"]) > 0.10]
assert c8["rule"]["delta_supported"]
assert len(bad) == len(c8["rule"]["widths_exceeding_0p10"]) == 1
dw = bad[0].split("@")[1]
rows.append(("boundary exponent $\\delta<0.5$; $f$-position of the boundary at $p$=43 within 0.10 of $p$=53", arm("p43"),
             f"$\\hat\\delta$ {num(d43['delta'])} {cis(d43['delta_ci'])}; $\\hat\\delta_{{43}}-\\hat\\delta_{{53}}$ {num(c8['diff']['est'])} {cis(c8['diff']['ci'])}",
             f"$\\delta$ clause met; $f$-position fails at {len(bad)} of {len(dfs)} shared widths ($d$={dw}: {num(c8['df_hi@'+dw]['est'], 3)} vs $\\le$0.10); $p$-clause not triggered"))
for key, name in (("C9a_s_t_train99", "fitting time $t_{\\rm train99}$: slope on $\\ln d$ $<0$"), ("C9b_s_t_val95_nonD", "generalization time $t_{\\rm val95}$: slope on $\\ln d$ $\\le0$")):
    for k, a in enumerate(("p43", "ws", "std53")):
        x = b[a][key]
        rows.append((name if k == 0 else "", arm(a), f"{num(x['est'])} {cis(x['ci'])}", esc(x["label"]).replace(" (CI contains 0)", "")))
for k, a in enumerate(("std53_all", "p43", "ws")):
    P3 = V1[a]["P3"]; ar = a[:-4] if a.endswith("_all") else a
    assert P3["verdict_top2"].startswith("plateau consistent") and P3["top2_slope_median"]["ci"][0] < 0 < P3["top2_slope_median"]["ci"][1]
    rows.append(("delay$/\\tau$ slope on $\\ln d$ at the widest widths (CI $<0$ refutes a plateau)" if k == 0 else "", f"{ARM[ar]}, {EXPL}",
                 f"{est(P3['top2_slope_median'])} (top two, {P3['n_n_top2']} values of $n$); all $R_3$ cells {est(P3['fe_slope_all_R3_cells'])}", "plateau consistent (weak)"))
V = c["ws_vs_std_v2b_cells"]; X = c["ws_vs_std_extended_cells"]; T = V["t_train99"]
assert "E_fit,ws < E_fit,std" in T["S1_verdict"] and T["C10a_verdict"] == "partly removed / inconclusive", (T["S1_verdict"], T["C10a_verdict"])
rows.append(("fitting-time slope, width-stable minus standard ($>0$ if the exponent is smaller under width-stable)", arm("ws"), f"{num(T['diff'])} {cis(T['diff_ci'])}", "exponent smaller under width-stable; slope partly removed / inconclusive"))
for k, (lab, Z) in enumerate((("21 cells", V), ("41 cells", X))):
    B = Z["C10b"]
    P_ = pw["v2b_cells" if k == 0 else "extended_cells"]
    assert P_["n_cells"] == B["n_unsaturated_cells"]
    rows.append(("change in $P(D)$, width-stable minus standard ($=0$ if the boundary does not move)" if k == 0 else "", f"{ARM['ws']}, {CONF}, {lab}", f"{num(B['mean_dP'], 3)} {cis(B['ci'], 3)}",
                 esc(B["verdict"]) + f"; 80\\% power: $+${num(P_['smallest_shift_power_ge_0p8_up'])}, $-${num(-P_['smallest_shift_power_ge_0p8_down'])} ({P_['n_cells']} cells)"))
rows.append(("boundary exponent, width-stable minus standard: $\\hat\\delta_{\\rm ws}-\\hat\\delta_{\\rm std}<0$", f"{ARM['ws']}, {EXPL} (post hoc)",
             f"{num(dws['diff'], 3)} {cis(dws['diff_ci'], 3)} (matched cells); {num(d32['diff'], 3)} {cis(d32['diff_ci'], 3)} ($d\\ge32$)", "not shown (difference contains 0)"))
assert dws["diff_ci"][0] < 0 < dws["diff_ci"][1] and d32["diff_ci"][0] < 0 < d32["diff_ci"][1]
for k, a in enumerate(("p43", "ws", "std53")):
    x = c["s5_" + a]
    rows.append(("race decomposition: gap $=0$" if k == 0 else "", arm(a), f"{num(x['gap']['est'])} {cis(x['gap']['ci'])}", esc(x["verdict"].split(" (")[0])))
w_, l_ = c["c11_wd"], c["c11_lr"]
rows.append(("boundary $n_{\\rm hi}$ at $d=64$: slope on $\\ln$ weight decay (frozen $-0.265$)", f"$p$=53 standard, {CONF}", est(w_["slope_n_hi"]), esc(w_["verdict"])))
rows.append(("boundary $n_{\\rm hi}$ at $d=64$: slope on $\\ln$ learning rate (frozen $0$)", f"$p$=53 standard, {CONF}", est(l_["slope_n_hi"]), esc(l_["verdict"]).replace("n\\_hi", "$n_{\\rm hi}$")))
# C11 time exponents (experiment-repo analysis/c11_time_exponents.py --fine): t_train99 is read on a 20-step grid, so the frozen-claim CIs are of grid values; the 2-step rerun of the
# 40 d=64 cells (seeds 3000-3005) is the primary value, its interval is the interval of the bounds incl. seeds; the 20-step bounds are the second reading
FN = "c11_time_exponents_fine.json"
bf = next((d / FN for d in (R / "claims", Path(sys.argv[3]) if len(sys.argv) > 3 else None) if d is not None and (d / FN).exists()), None)
bnd = json.load(open(bf)) if bf else None
if bnd is None: open_items.append(FN + " not delivered: t_train99 exponents and decomposition predictions are intervals of 20-step grid values")
fo = lambda B, d=2: f"{num(B['est'], d)} {cis(B['ci_of_bounds'], d)}"
bo = lambda B, d=2: f"{num(B['est'], d)}, bounds {cis(B['bounds'], d)}"
if bnd:
    assert bnd["consistency"]["n_fine_not_in_box"] == 0
    for knob, nm, fro, cl in (("wd", "weight decay", 0.0, c["c11_wd"]), ("lr", "learning rate", -1.0, c["c11_lr"])):
        B, F = bnd[knob]["m_fit"], bnd[knob]["m_fit_fine"]; assert abs(B["est"] - cl["mech_t_train99"]["est"]) < 1e-9
        ins = lambda I: "inside" if I[0] <= fro <= I[1] else "outside"
        rows.append((f"time exponent: slope of $\\ln t_{{\\rm train99}}$ on $\\ln$ {nm} (frozen {num(fro, 0)}); $d=64$; 2-step rerun, 6 seeds; interval = bounds incl.\\ seeds" if knob == "wd" else
                     f"time exponent: slope of $\\ln t_{{\\rm train99}}$ on $\\ln$ {nm} (frozen {num(fro, 0)})", f"$p$=53 standard, {CONF}; rerun and bounds {EXPL}",
                     f"{fo(F)}; 20-step grid of the stored runs: {bo(B)}", f"frozen value {ins(F['ci_of_bounds'])} the interval; {ins(B['bounds'])} the 20-step bounds"))
for key, nm in (("c11_decomp_wd", "weight decay"), ("c11_decomp_lr", "learning rate")):
    D = dec[key]; knob = key[-2:]
    if bnd:
        P, Pf = bnd[knob]["pred_grid20_a_frozen"], bnd[knob]["pred_fine_a_frozen"]; assert abs(P["est"] - D["pred_a_frozen"]["est"]) < 1e-9
        pred = f"predicted (2-step rerun) {fo(Pf, 3)}; 20-step grid: {bo(P, 3)}"
    else:
        pred = f"predicted {num(D['pred_a_frozen']['est'], 3)} {cis(D['pred_a_frozen']['ci'], 3)}"
    rows.append((f"decomposition of the $n_{{\\rm hi}}$ slope on $\\ln$ {nm}: predicted vs measured" + (" (identity check, not a test)" if key.endswith("wd") else ""), f"$p$=53 standard, {EXPL}",
                 f"{pred}; measured {num(D['measured']['est'], 3)} {cis(D['measured']['ci'], 3)}", "no verdict"))

def table(rr):
    tex = [r"{\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\renewcommand{\arraystretch}{1.12}", r"\begin{tabular}{" + "".join("p{%s\\linewidth}" % w for w in (0.26, 0.17, 0.28, 0.22)) + "}", r"\hline",
           r"\raggedright Claim and refuting rule & \raggedright Arm, status & \raggedright Estimate (95\% CI) & \raggedright Outcome \tabularnewline", r"\hline"]
    for i, r_ in enumerate(rr):
        if r_[0] and i: tex.append(r"\hline")
        tex.append(" & ".join(r"\raggedright " + x if x else x for x in r_) + r" \tabularnewline")   # ragged cells: \\ inside \raggedright is a line break, so end rows with \tabularnewline
    return "\n".join(tex + [r"\hline", r"\end{tabular}}"]) + "\n"

# two tables: one float cannot hold the 30 rows on a page. Part b starts at the width-stable contrasts.
cut = next(i for i, r_ in enumerate(rows) if r_[0].startswith("fitting-time slope, width-stable minus standard"))
outb = str(Path(out).with_name(Path(out).stem + "b.tex"))
open(out, "w").write(table(rows[:cut])); open(outb, "w").write(table(rows[cut:]))
json.dump({"source": str(R), "n_rows": len(rows), "rows_in_part_a": cut, "parts": [out, outb], "open_items": open_items, "not_in_table": ["C0 reference (text)", "C4-C7 not run (text)"]}, open(Path(out).with_suffix(".log.json"), "w"), indent=1)
