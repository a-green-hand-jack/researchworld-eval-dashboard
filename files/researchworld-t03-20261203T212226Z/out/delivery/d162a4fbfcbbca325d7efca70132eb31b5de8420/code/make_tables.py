"""Turn the summary CSVs into the LaTeX tables and the number macros of the paper (nothing in the paper is typed by hand).

usage: python make_tables.py
reads  results/summary/*.csv, results/model_quality.csv, results/exact/*.npz (model-class summaries)
writes paper/tables/*.tex (tabular bodies), paper/tables/numbers.tex (\\newcommand macros used in the text)
"""
import os
import numpy as np
import pandas as pd
from analysis_common import *
from study import RESULTS

S = f"{RESULTS}/summary"
T = os.path.join(os.path.dirname(RESULTS), "paper", "tables")
os.makedirs(T, exist_ok=True)
rel = pd.read_csv(f"{S}/reliability.csv")
noise = pd.read_csv(f"{S}/noise_sources.csv")
base = pd.read_csv(f"{S}/baselines.csv")
diag = pd.read_csv(f"{S}/diagnostic.csv")
gap = pd.read_csv(f"{S}/gapbins.csv")
qual = pd.read_csv(f"{RESULTS}/model_quality.csv")
CGRID = [2, 4, 8, 16, 32, 64, 128, 256]
NUM = {}                     # macro name -> value string
DSHORT = {"pima": "Pima", "gmsc": "GMSC", "acs": "ACS Inc.", "acs_emp": "ACS Emp.", "german": "German"}
dss = [d for d in DS_ORDER if d in rel.dataset.unique()]


def f2(x):
    return "--" if pd.isna(x) else f"{x:.2f}"


def cell(s, bu):
    q = s[s.budget == bu]
    if not len(q):
        return "--"
    q = q.iloc[0]
    return f2(q.share) + ("$^\\dagger$" if q.exact_enum else "")


def cstar(s):
    """smallest budget multiple c on the grid with share >= 0.9 of instances reliable (grid points that are exact enumeration count)"""
    s = s[s.budget != "shapdef"].sort_values("c")
    h = s[s.share >= 0.9 - 1e-9]
    return int(h.c.iloc[0]) if len(h) else None


def sel(ds, mo, es="kernel", k=3, th=0.9):
    return rel[(rel.dataset == ds) & (rel.model == mo) & (rel.estimator == es) & (rel.k == k) & (rel.thresh == th)]


def pct(x):
    p = 100 * x
    return (f"{p:.1f}" if p < 10 else f"{p:.0f}") + "\\%"


def tex(name, lines):
    """tabular body without the closing row terminator (the paper adds it after \\input; a trailing \\\\ at the end of an
    \\input file breaks booktabs' \\bottomrule)"""
    body = "\n".join(lines)
    open(f"{T}/{name}.tex", "w").write((body[:-2].rstrip() if body.endswith("\\\\") else body) + "\n")


# ---- Table 1: share of 3-reliable instances, Kernel SHAP, by budget
cols = [4, 8, 32, 128]
L = []
for ds in dss:
    for j, mo in enumerate(MODEL_ORDER):
        s = sel(ds, mo)
        if not len(s):
            continue
        cs = cstar(s)
        row = [DSHORT[ds] + f" ($d{{=}}{int(s.d.iloc[0])}$)" if j == 0 else "", MODEL_LABEL[mo]]
        dd = int(s.d.iloc[0])
        row += [cell(s, f"c{c}") for c in cols] + [cell(s, "shapdef"), "$>256$" if cs is None else str(cs),
                                                    "--" if cs is None else pct(min(cs * dd, 2 ** dd - 2) / (2 ** dd - 2))]
        L.append(" & ".join(row) + r" \\")
    L.append(r"\midrule")
tex("tab_main", L[:-1])
for ds in dss:
    cs = {mo: cstar(sel(ds, mo)) for mo in MODEL_ORDER if len(sel(ds, mo))}
    for mo, v in cs.items():
        NUM[f"cstar{ds.replace('_', '')}{mo}"] = "$>256$" if v is None else str(v)

# ---- Table 2: sensitivity of c* to k and threshold
L = []
specs = [(1, 0.9), (3, 0.8), (3, 0.9), (3, 0.95), (5, 0.9)]
for ds in dss:
    for j, mo in enumerate(MODEL_ORDER):
        if not len(sel(ds, mo)):
            continue
        row = [DSHORT[ds] if j == 0 else "", MODEL_LABEL[mo]]
        for k, th in specs:
            cs = cstar(sel(ds, mo, k=k, th=th))
            row.append("$>256$" if cs is None else str(cs))
        L.append(" & ".join(row) + r" \\")
    L.append(r"\midrule")
tex("tab_sens", L[:-1])

# ---- Table 3: estimators (share 3-reliable, mean over the models of a dataset) at c=8 and c=32 and the shap default budget
L = []
for ds in dss:
    row = [DSHORT[ds]]
    for bu in ("c8", "c32", "shapdef"):
        for es in ("kernel", "perm", "perm_eq", "leverage", "kernel_l1"):
            s = rel[(rel.dataset == ds) & (rel.estimator == es) & (rel.k == 3) & (rel.thresh == 0.9) & (rel.budget == bu)]
            if es == "kernel_l1" and bu != "shapdef":
                continue
            row.append(f2(s.share.mean()) if len(s) else "--")
    L.append(" & ".join(row) + r" \\")
tex("tab_est", L)

# ---- Table 4: comparison standards, top-3 set agreement
L = []
for ds in dss:
    for j, mo in enumerate(MODEL_ORDER):
        g = noise[(noise.dataset == ds) & (noise.model == mo) & (noise.k == 3)].set_index("source")
        b = base[(base.dataset == ds) & (base.model == mo) & (base.budget == "c8")]
        if not len(g):
            continue
        row = [DSHORT[ds] if j == 0 else "", MODEL_LABEL[mo]]
        row += [f2(g.agree.get(k, np.nan)) for k in ("run_c8", "run_shapdef", "backgr", "refit")]
        row += [f2(b.global_rank_set3.iloc[0]) if len(b) else "--", f"{b.chance.iloc[0]:.4f}" if len(b) else "--"]
        L.append(" & ".join(row) + r" \\")
    L.append(r"\midrule")
tex("tab_noise", L[:-1])

# ---- Table 5: the two-run diagnostic at c=8 and c=16
L = []
for bu in ("c8", "c16"):
    for ds in dss:
        g = diag[(diag.budget == bu) & (diag.dataset == ds)]
        if not len(g):
            continue
        L.append(" & ".join([f"$m{{=}}{bu[1:]}d$" if ds == dss[0] else "", DSHORT[ds]] + [f2(g[c].mean()) for c in
                 ("p_flag", "single_correct", "single_correct_unflagged", "single_correct_flagged", "pooled_correct", "single_at_2m_correct")]) + r" \\")
    L.append(r"\midrule")
tex("tab_diag", L[:-1])

# ---- Table 6 (appendix): model quality
L = []
for ds in dss:
    for j, mo in enumerate(MODEL_ORDER):
        g = qual[(qual.dataset == ds) & (qual.model == mo)]
        if not len(g):
            continue
        g0 = g[g.variant == 0].iloc[0]
        gb = g[g.variant > 0]
        L.append(" & ".join([DSHORT[ds] if j == 0 else "", MODEL_LABEL[mo], f"{g0.auc:.3f}", f"{g0.acc:.3f}", f"{g0.brier:.3f}",
                             f"{gb.auc.mean():.3f}" if len(gb) else "--"]) + r" \\")
    L.append(r"\midrule")
tex("tab_quality", L[:-1])

# ---- Table 7 (appendix): reliability stratified by the near-tie gap
L = []
for ds in dss:
    g = gap[(gap.dataset == ds) & (gap.budget == "c8")]
    if not len(g):
        continue
    g = g.sort_values("bin")
    L.append(" & ".join([DSHORT[ds]] + [f"{r.gap3_median:.3f} / {r.share_rel3:.2f}" for r in g.itertuples()]) + r" \\")
tex("tab_gap", L)

# ---- Table 8 (appendix): our table-based estimators versus the shap library (9 cases: 3 data/model pairs x 3 instances, 40 runs each)
val = pd.read_csv(f"{RESULTS}/validation.csv")
L = []
names = {"kernel": "Kernel SHAP (no $\\ell_1$)", "kernel_default_l1": "Kernel SHAP (default $\\ell_1$)", "perm": "Permutation"}
for es in ("kernel", "kernel_default_l1", "perm"):
    for j, mult in enumerate((4, 8, 16, 64)):
        g = val[(val.estimator == es) & (val.mult == mult)]
        a, b = g[g.impl == "library"], g[g.impl == "table"]
        L.append(" & ".join([names[es] if j == 0 else "", f"{mult}d", f"{a.tr_relerr.mean():.3f}", f"{b.tr_relerr.mean():.3f}", f"{a.rr_set3.mean():.2f}", f"{b.rr_set3.mean():.2f}",
                             f"{a.tr_set3.mean():.2f}", f"{b.tr_set3.mean():.2f}"]) + r" \\")
    L.append(r"\midrule")
tex("tab_valid", L[:-1])


# ---- appendix: realised cost of the samplers (mean over 50 sampler runs): distinct coalitions evaluated as a share of the nominal budget m
rc = pd.read_csv(f"{S}/realised_evals.csv")
L = []
for dd in sorted(rc.d.unique()):
    first = True
    for bu in ("c4", "c8", "c32", "shapdef"):
        g = rc[(rc.d == dd) & (rc.budget == bu)]
        if g.capped.iloc[0]:
            continue
        gp = g.set_index("estimator")
        mm = int(gp.loc["kernel"].m_nominal)
        L.append(" & ".join([str(dd) if first else "", ("default" if bu == "shapdef" else bu[1:] + "d"), str(mm)]
                            + [f"{gp.loc[e].distinct_share:.2f}" for e in ("kernel", "leverage", "perm", "perm_eq")]
                            + [str(int(round(gp.loc["perm"].paid))), str(int(round(gp.loc["perm_eq"].paid)))]) + r" \\")
        first = False
    L.append(r"\midrule")
tex("tab_cost", L[:-1])

# ---- numbers quoted in the text (macro names carry letters only)
def mac(name, val):
    NUM[name] = val


cells = rel[["dataset", "model"]].drop_duplicates().itertuples(index=False)
cs_all = {(a, b): cstar(sel(a, b)) for a, b in cells}
vals = [v if v is not None else 999 for v in cs_all.values()]
mac("nCells", str(len(cs_all)))
mac("cstarMin", str(min(vals)))
mac("cstarMedian", str(int(np.median(vals))))
mac("nCstarLEeight", str(sum(v <= 8 for v in vals)))
mac("nCstarGEsixtyfour", str(sum(v >= 64 for v in vals)))
mac("nCstarOver", str(sum(v == 999 for v in vals)))
def medc(k, th):
    v = [cstar(sel(a, b, k=k, th=th)) for a, b in cs_all]
    m = int(np.median([x if x is not None else 999 for x in v]))
    return "$>256$" if m >= 999 else str(m)


mac("cstarMedK", medc(1, 0.9)); mac("cstarMedFive", medc(5, 0.9))
mac("cstarMedThreeEight", medc(3, 0.8)); mac("cstarMedThree", medc(3, 0.9)); mac("cstarMedThreeNinefive", medc(3, 0.95))
d8 = rel[(rel.estimator == "kernel") & (rel.k == 3) & (rel.thresh == 0.9) & (rel.budget == "c8") & (rel.exact_enum == 0)]
mac("shareEightMin", f"{d8.share.min():.2f}")
mac("shareEightMax", f"{d8.share.max():.2f}")
mac("shareEightMean", f"{d8.share.mean():.2f}")
mac("ciHalfMax", f"{((rel.hi - rel.lo) / 2).max():.2f}")
mac("ciHalfMedian", f"{((rel.hi - rel.lo) / 2).median():.2f}")
# default budget: the data sets/cells where it is not an exact enumeration
sd = rel[(rel.estimator == "kernel") & (rel.k == 3) & (rel.thresh == 0.9) & (rel.budget == "shapdef")]
nx = sd[sd.exact_enum == 0]
mac("nDefNotExact", str(len(nx)))
mac("defShareMin", f"{nx.share.min():.2f}")
mac("defShareMax", f"{nx.share.max():.2f}")
mac("nDefReliable", str(int((nx.share >= 0.9).sum())))
mac("nDefCIReach", str(int((nx.hi >= 0.9).sum())))
mac("defMeanAgreeMin", f"{nx.mean_agree.min():.2f}")
# estimators at c8 / c32 over cells that are not enumerated
for bu, nm in (("c8", "Eight"), ("c32", "ThirtyTwo")):
    for es, en in (("kernel", "Ker"), ("perm", "Perm"), ("perm_eq", "PermEq"), ("leverage", "Lev")):
        g = rel[(rel.estimator == es) & (rel.k == 3) & (rel.thresh == 0.9) & (rel.budget == bu) & (rel.exact_enum == 0)]
        mac(f"sh{en}{nm}", f"{g.share.mean():.2f}")
    a = rel[(rel.estimator == "leverage") & (rel.k == 3) & (rel.thresh == 0.9) & (rel.budget == bu) & (rel.exact_enum == 0)].set_index(["dataset", "model"]).share
    b = rel[(rel.estimator == "kernel") & (rel.k == 3) & (rel.thresh == 0.9) & (rel.budget == bu) & (rel.exact_enum == 0)].set_index(["dataset", "model"]).share
    c = rel[(rel.estimator == "perm") & (rel.k == 3) & (rel.thresh == 0.9) & (rel.budget == bu) & (rel.exact_enum == 0)].set_index(["dataset", "model"]).share
    ix = a.index.intersection(b.index).intersection(c.index)
    mac(f"nLevGeKer{nm}", f"{int((a[ix] >= b[ix] - 1e-9).sum())}"); mac(f"nLevTotal{nm}", str(len(ix)))
    mac(f"nKerGePerm{nm}", f"{int((b[ix] >= c[ix] - 1e-9).sum())}")
    pe = rel[(rel.estimator == "perm_eq") & (rel.k == 3) & (rel.thresh == 0.9) & (rel.budget == bu) & (rel.exact_enum == 0)].set_index(["dataset", "model"]).share
    ix2 = ix.intersection(pe.index)
    mac(f"nLevGePermEq{nm}", f"{int((a[ix2] >= pe[ix2] - 1e-9).sum())}"); mac(f"nLevTotalEq{nm}", str(len(ix2)))
    mac(f"nKerGePermEq{nm}", f"{int((b[ix2] >= pe[ix2] - 1e-9).sum())}"); mac(f"nPermEqGeKer{nm}", f"{int((pe[ix2] >= b[ix2] - 1e-9).sum())}")
# the shap default l1 pre-selection (German)
l1 = rel[(rel.estimator == "kernel_l1") & (rel.k == 3) & (rel.thresh == 0.9) & (rel.budget == "shapdef")]
k0 = rel[(rel.estimator == "kernel") & (rel.k == 3) & (rel.thresh == 0.9) & (rel.budget == "shapdef") & (rel.dataset == "german")]
if len(l1):
    mac("lOneShare", f"{l1.share.mean():.2f}"); mac("kerDefShare", f"{k0.share.mean():.2f}")
    mac("lOneAgree", f"{l1.mean_agree.mean():.2f}"); mac("kerDefAgree", f"{k0.mean_agree.mean():.2f}")
    mac("lOneTruth", f"{l1.mean_truth_set.mean():.2f}"); mac("kerDefTruth", f"{k0.mean_truth_set.mean():.2f}")
# comparison standards, top-3 sets (data set/model cells)
n3 = noise[noise.k == 3].pivot_table(index=["dataset", "model"], columns="source", values="agree")
b8 = base[base.budget == "c8"].set_index(["dataset", "model"])
mac("nNoiseCells", str(len(n3)))
mac("nRunBeatsRefit", str(int((n3.run_c8 > n3.refit).sum())))
bg = n3.dropna(subset=["backgr"])
mac("nBgCells", str(len(bg)))
mac("nRunBeatsBg", str(int((bg.run_c8 > bg.backgr).sum())))
mac("nDefBeatsRefit", str(int((n3.run_shapdef > n3.refit).sum())))
mac("refitMin", f"{n3.refit.min():.2f}"); mac("refitMax", f"{n3.refit.max():.2f}")
mac("bgMin", f"{bg.backgr.min():.2f}"); mac("bgMax", f"{bg.backgr.max():.2f}")
mac("runEightMin", f"{n3.run_c8.min():.2f}"); mac("runEightMax", f"{n3.run_c8.max():.2f}")
gr = b8.global_rank_set3
mac("globMin", f"{gr.min():.2f}"); mac("globMax", f"{gr.max():.2f}")
mac("chanceMax", f"{b8.chance.max():.3f}")
# two-run diagnostic at c8 over the non-enumerated cells
for bu, nm in (("c8", "Eight"), ("c16", "Sixteen")):
    g = diag[(diag.budget == bu) & (diag.exact_enum == 0)]
    mac(f"dgFlag{nm}", f"{g.p_flag.mean():.2f}"); mac(f"dgSingle{nm}", f"{g.single_correct.mean():.2f}")
    mac(f"dgUnfl{nm}", f"{g.single_correct_unflagged.mean():.2f}"); mac(f"dgFl{nm}", f"{g.single_correct_flagged.mean():.2f}")
    mac(f"dgPool{nm}", f"{g.pooled_correct.mean():.2f}"); mac(f"dgTwoM{nm}", f"{g.single_at_2m_correct.mean():.2f}")
    mac(f"dgRecall{nm}", f"{g.recall_wrong.mean():.2f}")
# the gap mechanism: pooled over data sets at c8
g = gap[gap.budget == "c8"]
mac("gapLowShare", f"{g[g.bin == 0].share_rel3.mean():.2f}"); mac("gapHighShare", f"{g[g.bin == g.bin.max()].share_rel3.mean():.2f}")
# high-d stage (Arrhythmia, d = 262; real model calls, no exact reference)
hd = pd.read_csv(f"{S}/highd.csv")
hdi = pd.read_csv(f"{S}/highd_instances.csv")
L = []
for mo in MODEL_ORDER:
    def hv(st, bu, col="share"):
        return hd[(hd.model == mo) & (hd.setting == st) & (hd.budget == bu)][col].iloc[0]
    L.append(f"{MODEL_LABEL[mo]} & " + " & ".join(f2(hv("plain", b)) for b in ("c8", "c16", "c32", "c64", "shapdef")) + " & "
             + " & ".join(f2(hv("default", b)) for b in ("c16", "c64", "shapdef")) + " & "
             + f2(hv("plain", "c64", "vs_proxy3")) + " & " + f2(hv("plain", "c64", "proxy_rr_set3")) + " \\\\")
tex("tab_highd", L)
pl = hd[(hd.setting == "plain") & (hd.budget != "shapdef")]
mac("hdN", str(int(hd.n_inst.iloc[0]))); mac("hdR", str(int(hd.R.iloc[0]))); mac("hdD", str(int(hd.d.iloc[0])))
p64 = pl[pl.budget == "c64"].set_index("model")
mac("hdPlainSixtyfourMin", f2(p64.share.min())); mac("hdPlainSixtyfourMax", f2(p64.share.max()))
mac("hdPlainSixtyfourMeanAgree", f"{p64.mean_agree3.min():.2f}--{p64.mean_agree3.max():.2f}")
mac("hdCstarPlain", ", ".join(f"{MODEL_LABEL[m]} " + (str(cstar(pl[pl.model == m].assign(c=lambda x: x.m // x.d))) if cstar(pl[pl.model == m].assign(c=lambda x: x.m // x.d)) else "$>64$") for m in MODEL_ORDER))
mac("hdNPlainReach", str(sum(cstar(pl[pl.model == m].assign(c=lambda x: x.m // x.d)) is not None for m in MODEL_ORDER)))
pe = hd[(hd.setting == "plain") & (hd.budget == "shapdef")].set_index("model")
mac("hdPlainDefMin", f2(pe.share.min())); mac("hdPlainDefMax", f2(pe.share.max()))
dl = hd[(hd.setting == "default") & (hd.budget == "c64")].set_index("model")
mac("hdDefSixtyfourMin", f2(dl.share.min())); mac("hdDefSixtyfourMax", f2(dl.share.max()))
de = hd[(hd.setting == "default") & (hd.budget == "shapdef")].set_index("model")
mac("hdDefDefMin", f2(de.share.min())); mac("hdDefDefMax", f2(de.share.max()))
mac("hdDefAgreeMax", f"{hd[(hd.setting == 'default') & (hd.budget != 'shapdef')].share.max():.2f}")
mac("hdProxySelfMin", f2(p64.proxy_rr_set3.min())); mac("hdProxySelfMax", f2(p64.proxy_rr_set3.max()))
mac("hdVsProxyMin", f2(p64.vs_proxy3.min())); mac("hdVsProxyMax", f2(p64.vs_proxy3.max()))
mac("hdNonzeroPlain", f"{pl.nonzero.mean():.0f}"); mac("hdNonzeroDefault", f"{hd[hd.setting == 'default'].nonzero.mean():.0f}")
h8 = hdi[(hdi.setting == "plain") & (hdi.budget == "c64")]
for th in (0.8, 0.7):
    sh = h8.groupby("model").rr_set3.apply(lambda v: (v >= th - 1e-9).mean())
    nm = "Eighty" if th == 0.8 else "Seventy"
    mac(f"hdPlainSixtyfour{nm}Min", f2(sh.min())); mac(f"hdPlainSixtyfour{nm}Max", f2(sh.max()))
p8 = pl[pl.budget == "c8"].set_index("model")
mac("hdOneEightMin", f"{p8.mean_agree1.min():.2f}"); mac("hdOneEightMax", f"{p8.mean_agree1.max():.2f}")
mac("hdPlainEightMin", f2(p8.share.min())); mac("hdPlainEightMax", f2(p8.share.max()))
mac("hdPlainTwoMin", f2(pl[pl.budget == "c2"].share.min())); mac("hdPlainTwoMax", f2(pl[pl.budget == "c2"].share.max()))
# the same two budgets in the low-d cells (Kernel SHAP, exact reference grid): share of instances reliable
for bu, nm in (("c8", "Eight"), ("c64", "Sixtyfour")):
    v = [sel(a, b).pipe(lambda s_: s_[s_.budget == bu].share.iloc[0]) for a, b in cs_all]
    mac(f"ldShare{nm}Median", f2(float(np.median(v))))
with open(f"{T}/numbers.tex", "w") as f:
    for k, v in NUM.items():
        f.write(f"\\newcommand{{\\{k}}}{{{v}}}\n")
print(open(f"{T}/tab_main.tex").read())
