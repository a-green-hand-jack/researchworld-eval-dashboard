"""Write paper/numbers.tex: every number the text quotes, read from ../results/*.csv.

usage: python3 gen_numbers.py [RESULTS_DIR] [OUT.tex]
Macros: \\R{alias}{group}{k} (MSE ratio to uniform), \\Rlo, \\Rhi, \\E (ESS multiplier), \\Bs (bias^2 share of MSE),
\\Wo (share of targets worse than uniform), \\Kt (Kendall tau-b), \\Dk (Kendall minus uniform-sampling floor, from rank_contrasts),
\\N{name} (a scalar). All are looked up with \\csname, so a missing value fails the build.
"""
import sys, os
import numpy as np
import pandas as pd

RES = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "results")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "numbers.tex")

ALIAS = {
    "Srs": "srs/plain", "Strat": "strat/plain", "Clus": "clus/plain", "Pps": "pps/plain",
    "PC": "ney/plain", "PA": "ney/ridge-diff", "PB": "cf5/ridge-xf",
    "SrsRidge": "srs/ridge-diff", "SrsIrt": "srs/irt-diff", "SrsCal": "srs/cal-diff", "SrsSrc": "srs/src-diff",
    "SrsIrtMb": "srs/irt-mb", "NeyIrt": "ney/irt-diff", "NeyCal": "ney/cal-diff", "NeySrc": "ney/src-diff",
    "NeyRidgeReg": "ney/ridge-reg", "Rslearn": "srs/rslearn", "SrcMean": "none/srcmean",
    "CfTwo": "cf2/ridge-xf", "CfFive": "cf5/ridge-xf", "CfTen": "cf10/ridge-xf", "CfFiveIrt": "cf5/irt-xf",
    "CfTwoPlain": "cf2/plain", "CfFivePlain": "cf5/plain", "CfTenPlain": "cf10/plain",
    "Anchor": "pub/anchor", "Pirt": "pub/pirt", "Dopt": "pub/dopt", "Lasso": "pub/lasso", "Metalite": "pub/metalite",
    "Pcaproj": "pub/pcaproj", "Sortsearch": "pub/sortsearch",
}
KNAME = {10: "ten", 25: "tfive", 50: "fifty", 100: "hund", 200: "twohund"}
lines = []


def put(name, val):
    lines.append("\\expandafter\\gdef\\csname %s\\endcsname{%s}" % (name, val))


def sg(t):
    return t.replace("-", "$-$").replace("+", "$+$")


def f2(x):
    return "%.2f" % x


def f3(x):
    return "%.3f" % x


head = pd.read_csv(f"{RES}/pooled_mse_ratio_headline.csv")
bv = pd.read_csv(f"{RES}/bias_variance_share.csv")
pr = pd.read_csv(f"{RES}/pooled_rank.csv")
rc = pd.read_csv(f"{RES}/rank_contrasts.csv")
fl = pd.read_csv(f"{RES}/rank_floor_srs.csv")
mcn = pd.read_csv(f"{RES}/method_contrasts.csv")
pc = pd.read_csv(f"{RES}/primary_contrasts.csv")
ds = pd.read_csv(f"{RES}/data_summary.csv")
ss = pd.read_csv(f"{RES}/splits_summary.csv")
_rg = [head[(head.method == ALIAS[a]) & (head.group == g) & (head.k == 50)].iloc[0].ratio
       for a in ("PA", "PB", "PC") for g in ("random", "top", "family", "size")]
put("N@rngLo", f2(min(_rg))); put("N@rngHi", f2(max(_rg)))
mc = pd.read_csv(f"{RES}/mc_seed_sd.csv")
rg = pd.read_csv(f"{RES}/regime_regression.csv")
mr = pd.read_csv(f"{RES}/method_runs.csv")
unb = pd.read_csv(f"{RES}/unbiasedness_check.csv")
bs = pd.read_csv(f"{RES}/bias_sanity.csv")

GROUPS = ["random", "top", "family", "size", "pool10", "pool25", "pool50", "pool100"]
for al, m in ALIAS.items():
    for g in GROUPS:
        for k in (50, 100):
            h = head[(head.method == m) & (head.group == g) & (head.k == k)]
            if len(h):
                h = h.iloc[0]
                key = f"{al}@{g}@{k}"
                put("R@" + key, f2(h.ratio)); put("Rlo@" + key, f2(h.ratio_lo)); put("Rhi@" + key, f2(h.ratio_hi))
                put("E@" + key, f2(1 / h.ratio)); put("Nu@" + key, int(h.n_units)); put("Nt@" + key, f"{int(h.n_targets):,}".replace(",", "{,}"))
            b = bv[(bv.method == m) & (bv.group == g) & (bv.k == k)]
            if len(b):
                b = b.iloc[0]; key = f"{al}@{g}@{k}"
                put("Bs@" + key, f2(b.bias2_share)); put("Wo@" + key, "%d" % round(100 * b.frac_worse_than_srs))
            r = pr[(pr.method == m) & (pr.group == g) & (pr.k == k)]
            if len(r):
                r = r.iloc[0]; key = f"{al}@{g}@{k}"
                put("Kt@" + key, f2(r.kendall))
# rank floor and primary-cell rank deltas
for _, r in fl.iterrows():
    put("Floor@%s@%d" % (r.group, r.k), f2(r.kendall))
for _, r in rc.iterrows():
    al = {"P-a": "PA", "P-b": "PB", "P-c": "PC"}[r.contrast]
    put("Dk@%s@%s@%d" % (al, r.group, r.k), sg("%+.3f" % r.kendall))
    put("Dkse@%s@%s@%d" % (al, r.group, r.k), f3(r.kendall_se))
# paired contrasts of a cell against the preregistered best cell PA
for al, m in ALIAS.items():
    for g in GROUPS:
        for k in (50, 100):
            x = mcn[(mcn.method == m) & (mcn.group == g) & (mcn.k == k) & mcn.vs.str.startswith("P-a")]
            if len(x):
                x = x.iloc[0]; put(f"VsPA@{al}@{g}@{k}", f2(x.ratio)); put(f"VsPAlo@{al}@{g}@{k}", f2(x.ratio_lo)); put(f"VsPAhi@{al}@{g}@{k}", f2(x.ratio_hi))
put("N@nPBrandom", str(int(mcn[(mcn.method == ALIAS["PB"]) & (mcn.group == "random") & (mcn.k == 50) & mcn.vs.str.startswith("P-a")].n_targets.iloc[0])))

# exploratory analyses of the revision-5 preregistration: within-top dose-response, near-duplicate check, pre-test guard D2
dq = pd.read_csv(f"{RES}/top_dose_response.csv")
dq = dq[dq.model == "rank quartile"]
DQ = {"Lasso": "pub/lasso", "Metalite": "pub/metalite", "Pirt": "pub/pirt", "PA": "ney/ridge-diff", "PB": "cf5/ridge-xf", "PC": "ney/plain"}
for al, m in DQ.items():
    for k in (50, 100):
        for q in (1, 2, 3, 4):
            x = dq[(dq.method == m) & (dq.k == k) & dq.term.str.startswith("Q%d" % q)].iloc[0]
            put(f"DQ@{al}@{q}@{k}", f2(np.exp(x.coef)))
put("N@nTopTargets", int(dq[(dq.method == "ney/plain") & (dq.k == 50)].n.sum()))
nd = pd.read_csv(f"{RES}/near_duplicate.csv")
NDS = {"all": "all", "drop": "drop near-duplicate level", "lo": "< q25 (near-duplicate level)"}
for al, m in {**DQ, "Dopt": "pub/dopt"}.items():
    for g in ("family", "size"):
        for sk, sv in NDS.items():
            x = nd[(nd.method == m) & (nd.group == g) & (nd.k == 50) & (nd.subset == sv)]
            if len(x):
                x = x.iloc[0]; put(f"ND@{al}@{g}@{sk}", f2(x.ratio)); put(f"NDn@{al}@{g}@{sk}", int(x.n_targets))
# does dropping the near-duplicate-level targets move any ratio outside its own interval (all-target interval)?
mv = []
for _, r in nd[nd.subset == "all"].iterrows():
    d = nd[(nd.method == r.method) & (nd.group == r.group) & (nd.k == r.k) & (nd.subset == NDS["drop"])]
    if len(d):
        mv.append(not (r.ratio_lo <= d.iloc[0].ratio <= r.ratio_hi))
put("N@ndOutside", int(sum(mv))); put("N@ndCells", len(mv))
g2 = pd.read_csv(f"{RES}/guard2_pooled.csv")
G2 = {"G": "ney/g2", "Lasso": "pub/lasso", "PA": "ney/ridge-diff", "Oracle": [m for m in g2.method.unique() if m.startswith("oracle")][0]}
for al, m in G2.items():
    for g in ("random", "top", "family", "size"):
        for k in (50, 100):
            x = g2[(g2.method == m) & (g2.group == g) & (g2.k == k)].iloc[0]
            put(f"G2@{al}@{g}@{k}", f2(x.ratio)); put(f"G2lo@{al}@{g}@{k}", f2(x.ratio_lo)); put(f"G2hi@{al}@{g}@{k}", f2(x.ratio_hi))
g3 = pd.read_csv(f"{RES}/guard3_pooled.csv")
G3 = {"G": "ney/g3", "Gpaid": "ney/g3 (ratio to SRS at k + k//2)"}
for al, m in G3.items():
    for g in ("random", "top", "family", "size"):
        for k in (50, 100):
            x = g3[(g3.method == m) & (g3.group == g) & (g3.k == k)].iloc[0]
            put(f"G3@{al}@{g}@{k}", f2(x.ratio)); put(f"G3lo@{al}@{g}@{k}", f2(x.ratio_lo)); put(f"G3hi@{al}@{g}@{k}", f2(x.ratio_hi))
# regime regression
for _, r in rg.iterrows():
    cell = {"P-a": "PA", "P-c": "PC"}[r.contrast]
    rn = {"D_nn": "Dnn", "D_acc": "Dacc"}; tn = {"Dnn_c": "Dnn", "D_acc": "Dacc", "logk": "logk", "logn": "logn"}
    r = r.copy(); r["regressor"] = rn[r.regressor]; r["term"] = tn[r.term]
    put("Reg@%s@%s@%s" % (cell, r.regressor, r.term), sg("%.3f" % r.coef)); put("Regse@%s@%s@%s" % (cell, r.regressor, r.term), "%.3f" % r.se)

# scalars
oll = ds.iloc[:7]; helm = ds.iloc[7:]
put("N@nbench", len(ds)); put("N@nOLL", len(oll)); put("N@nHELM", len(helm))
put("N@mTotal", f"{int(ds.m.sum()):,}".replace(",", "{,}")); put("N@mRaw", f"{int(ds.m_raw.sum()):,}".replace(",", "{,}"))
put("N@mMin", int(ds.m.min())); put("N@mMax", int(ds.m.max())); put("N@nMin", f"{int(ds.n.min()):,}".replace(",", "{,}")); put("N@nMax", f"{int(ds.n.max()):,}".replace(",", "{,}"))
put("N@mOLLMin", int(oll.m.min())); put("N@mOLLMax", int(oll.m.max())); put("N@mHELMMin", int(helm.m.min())); put("N@mHELMMax", int(helm.m.max()))
put("N@dupName", int(ds.dup_name.sum())); put("N@dupRow", int(ds.dup_row.sum()))
tg = ss.assign(g=ss.split.str.split(":").str[0]).groupby("g").n_tgt.sum()
for g in ("random", "top", "family", "size"):
    put("N@tg" + g, f"{int(tg[g]):,}".replace(",", "{,}") if g != "random" else f"{int(ss[(ss.split=='random')].n_tgt.sum()):,}".replace(",", "{,}"))
put("N@nFamilySplits", int(ss.split.str.startswith("family").sum()))
# Monte-Carlo stopping rule
a, b = mc[mc.stage == "R100"], mc[mc.stage == "R2000"]
key = ["method", "bench", "split", "k"]
stay = a.merge(b[key].drop_duplicates(), on=key, how="left", indicator=True)
stay = stay[stay["_merge"] == "left_only"]
put("N@mcCells", len(a)); put("N@mcOverR100", int(a.over_threshold.sum())); put("N@mcOverRhi", int(b.over_threshold.sum()))
put("N@mcRerun", len(b)); put("N@mcStay", len(stay)); put("N@mcStayMax", f3(stay.sd.max())); put("N@mcStayOver", int(stay.over_threshold.sum()))
put("N@mcMaxR100", f3(a.sd.max())); put("N@mcMedR100", f3(a.sd.median())); put("N@mcMedRhi", f3(b.sd.median())); put("N@mcMaxRhi", f3(b.sd.max()))
# bias checks: design-based cells (plain/diff with source-only or coreset predictor; cross-fit)
sane = bs[bs.method.isin(["ney/plain", "cf5/ridge-xf", "strat/plain", "clus/plain", "pps/plain", "srs/plain"]) & bs.k.isin([50, 100])]
for g in GROUPS:
    for k in (50, 100):
        x = bs[(bs.method == "ney/ridge-diff") & (bs.group == g) & (bs.k == k)]
        if len(x):
            put(f"BiasPts@PA@{g}@{k}", sg("%.2f" % (x.iloc[0].mean_bias * 100))); put(f"Zsq@PA@{g}@{k}", f2(x.iloc[0].mean_z2))
put("N@zAbsMax", f2(sane.mean_z.abs().max())); put("N@zSqMin", f2(sane.mean_z2.min())); put("N@zSqMax", f2(sane.mean_z2.max()))
put("N@biasAbsMax", f3(sane.mean_bias.abs().max() * 100))  # accuracy points
put("N@ubR", int(unb.R.max())); put("N@ubZsqMean", f2(unb.mean_z2.mean())); put("N@ubBiasMax", f3(unb.max_abs_bias.max() * 100))
put("N@ubBenches", len(unb.bench.unique()))
put("N@nPrimaryCells", len(pc)); put("N@nPrimaryOk", int(pc.verdict_holm_ok.sum())); put("N@DkMax", f3(rc.kendall.abs().max()))
# methods that ran
pub = mr[mr.tier == "published"]
put("N@pubCells", len(pub)); put("N@pubRan", int(pub.ran.sum()))
put("N@pubMissing", int((~pub.ran).sum()))
# distance from sources by target group (analysis-only)
td = pd.read_csv(f"{RES}/target_distances.csv")
td["g"] = td.split.str.split(":").str[0]
td = td[td.bench.isin(list(oll.bench))]
for g in ("random", "top", "family", "size"):
    x = td[td.g == g]
    put("N@posDacc" + g, "%d" % round(100 * (x.D_acc > 0).mean())); put("N@Dnnmed" + g, f3(x.D_nn.median())); put("N@Daccmean" + g, f3(x.D_acc.mean()))
ta = pd.read_csv(f"{RES}/target_distances.csv"); ta["g"] = ta.split.str.split(":").str[0]
x = ta[ta.g.isin(["random", "top", "family", "size"]) & (ta.true_acc > 0) & (ta.true_acc < 1)]
ab = x[x.D_acc > 0]
put("N@aboveAll", "%d" % len(ab)); put("N@aboveTop", "%d" % (ab.g == "top").sum()); put("N@aboveNonTop", "%d" % (ab.g != "top").sum()); put("N@inRange", "%d" % (x.D_acc == 0).sum())

with open(OUT, "w") as fh:
    fh.write("% generated by gen_numbers.py from results/*.csv; do not edit\n")
    fh.write("\n".join(lines) + "\n")
    fh.write(r"""
\newcommand{\R}[3]{\csname R@#1@#2@#3\endcsname}
\newcommand{\Rlo}[3]{\csname Rlo@#1@#2@#3\endcsname}
\newcommand{\Rhi}[3]{\csname Rhi@#1@#2@#3\endcsname}
\newcommand{\Rci}[3]{\R{#1}{#2}{#3}\,[\Rlo{#1}{#2}{#3}, \Rhi{#1}{#2}{#3}]}
\newcommand{\E}[3]{\csname E@#1@#2@#3\endcsname}
\newcommand{\Bs}[3]{\csname Bs@#1@#2@#3\endcsname}
\newcommand{\Wo}[3]{\csname Wo@#1@#2@#3\endcsname}
\newcommand{\Kt}[3]{\csname Kt@#1@#2@#3\endcsname}
\newcommand{\Floor}[2]{\csname Floor@#1@#2\endcsname}
\newcommand{\Dk}[3]{\csname Dk@#1@#2@#3\endcsname}
\newcommand{\Dkse}[3]{\csname Dkse@#1@#2@#3\endcsname}
\newcommand{\VsPA}[3]{\csname VsPA@#1@#2@#3\endcsname}
\newcommand{\VsPAci}[3]{\VsPA{#1}{#2}{#3}\,[\csname VsPAlo@#1@#2@#3\endcsname, \csname VsPAhi@#1@#2@#3\endcsname]}
\newcommand{\DQ}[3]{\csname DQ@#1@#2@#3\endcsname}
\newcommand{\ND}[3]{\csname ND@#1@#2@#3\endcsname}
\newcommand{\NDn}[3]{\csname NDn@#1@#2@#3\endcsname}
\newcommand{\Gtwo}[3]{\csname G2@#1@#2@#3\endcsname}
\newcommand{\Gtwoci}[3]{\Gtwo{#1}{#2}{#3}\,[\csname G2lo@#1@#2@#3\endcsname, \csname G2hi@#1@#2@#3\endcsname]}
\newcommand{\Gthree}[3]{\csname G3@#1@#2@#3\endcsname}
\newcommand{\Gthreeci}[3]{\Gthree{#1}{#2}{#3}\,[\csname G3lo@#1@#2@#3\endcsname, \csname G3hi@#1@#2@#3\endcsname]}
\newcommand{\Reg}[3]{\csname Reg@#1@#2@#3\endcsname}
\newcommand{\Regse}[3]{\csname Regse@#1@#2@#3\endcsname}
\newcommand{\Nu}[3]{\csname Nu@#1@#2@#3\endcsname}
\newcommand{\Nt}[3]{\csname Nt@#1@#2@#3\endcsname}
\newcommand{\BiasPts}[3]{\csname BiasPts@#1@#2@#3\endcsname}
\newcommand{\Zsq}[3]{\csname Zsq@#1@#2@#3\endcsname}
\newcommand{\N}[1]{\csname N@#1\endcsname}
""")
print("wrote", OUT, len(lines), "macros")
