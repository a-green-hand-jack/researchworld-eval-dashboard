"""Generate every table, figure and number macro used in the paper from results/summary/*.csv and results/*.json.
Usage: python -I code/make_assets.py   (writes paper/generated/)"""
import json, os, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, "/work/code")
import samplers as SS

OUT = "/work/paper/generated"
os.makedirs(OUT, exist_ok=True)
S = "/work/results/summary"
main = pd.concat([pd.read_csv(f"{S}/summary_real.csv"), pd.read_csv(f"{S}/summary_synth.csv")], ignore_index=True)
fu = pd.read_csv(f"{S}/summary_followup.csv")
prot = pd.read_csv(f"{S}/summary_protocol.csv")
pop = json.load(open("/work/results/population.json"))
hyp = json.load(open("/work/results/hypotheses.json"))
fhyp = json.load(open("/work/results/followup_hypotheses.json"))
ball = json.load(open("/work/results/ballots.json"))
N0 = 10000
RAW = ["pool-galaxies-raw", "pool-forest-raw", "pool-alphafold-raw", "pool-gene_expression-raw", "pool-census_income-raw",
       "pool-census_healthcare-raw", "pool-census_education-raw"]
LOGIT = ["pool-galaxies-logit", "pool-forest-logit", "pool-alphafold-logit", "pool-census_healthcare-logit"]
NONLIN = [f"nonlin-{g}" for g in ["0", "0.25", "0.5", "1", "2"]]
NICE = {"pool-galaxies-raw": "galaxies", "pool-forest-raw": "forest", "pool-alphafold-raw": "alphafold",
        "pool-gene_expression-raw": "gene expr.", "pool-census_income-raw": "census income",
        "pool-census_healthcare-raw": "census health", "pool-census_education-raw": "census educ.",
        "pool-galaxies-logit": "galaxies (logit)", "pool-forest-logit": "forest (logit)", "pool-alphafold-logit": "alphafold (logit)",
        "pool-census_healthcare-logit": "census health (logit)"}
MNAME = {"classical_t": "classical", "ppi_z": "PPI", "ppipp_z": "PPI++ (z)", "ppipp_t": "PPI++ ($t$)", "sp3_t": "sp3", "sp5_t": "sp5",
         "sp8_t": "sp8", "bin10_t": "bin10", "sp3_lam1": "sp3-$\\lambda{=}1$", "cfiso_t": "cf-iso", "select_t": "select",
         "wilson_ppipp": "Wilson", "linX_t": "linX", "sp3X_t": "sp3X", "cfgbm_t": "cf-gbm", "ls1_t": "LS1", "ls3_t": "LS3", "ls5_t": "LS5",
         "lsX_t": "LS-X", "ls3X_t": "LS3-X"}
nums = {}
HW = []


def get(df, setting, n, method, N=N0):
    d = df[(df.setting == setting) & (df.n == n) & (df.method == method) & (df.N == N)]
    return d.iloc[0] if len(d) else None


def fq(r):
    HW.append(max(r.q_ppipp_t - r.q_ppipp_t_lo, r.q_ppipp_t_hi - r.q_ppipp_t))
    return f"{r.q_ppipp_t:.3f}"


def tex(path, s):
    open(f"{OUT}/{path}", "w").write(s)


def macro(k, v):
    nums[k] = v


# ------------------------------------------------------------------ determinism check of the follow-up re-run
v1 = pd.read_csv(f"{S}/summary_followup_v1.csv")
m = v1.merge(fu, on=["cell", "method"], suffixes=("_1", "_2"))
macro("FUREPRODCELLS", str(v1.cell.nunique()))
macro("FUREPRODMAXDIFF", f"{(m.width_1 - m.width_2).abs().max():.1e}")

# ------------------------------------------------------------------ cell counts
macro("NCELLSMAIN", str(main[["setting", "n", "N"]].drop_duplicates().shape[0]))
macro("NCELLSFU", str(fu[["setting", "n", "N"]].drop_duplicates().shape[0]))
macro("NCELLSPROT", str(prot[["setting", "n", "N"]].drop_duplicates().shape[0]))

# ------------------------------------------------------------------ Table 1 : n = 2000, real settings
rows = []
for s in RAW + LOGIT:
    p = pop[s]
    r5, rs, rc = get(main, s, 2000, "sp5_t"), get(main, s, 2000, "select_t"), get(main, s, 2000, "cfiso_t")
    r3 = get(fu, s, 2000, "ls3_t")
    cl, pp = get(main, s, 2000, "classical_t"), get(main, s, 2000, "ppipp_t")
    rows.append(f"{NICE[s]} & {p['rho2']:.3f} & {p['sp5']:.3f} & {r5.q_pred:.3f} & {fq(r5)} & {fq(rs)} & {fq(rc)} & {fq(r3)} & {pp.width / cl.width:.2f} \\\\")
tex("tab_real2000.tex", "\\begin{tabular}{lrrrrrrrr}\\toprule\nsetting & $\\rho^2$ & $\\eta^2_5$ & $q_{\\rm pred}$ & sp5 & select & cf-iso & LS3 & PPI++/classical \\\\\\midrule\n"
    + "\n".join(rows[:7]) + "\n\\midrule\n" + "\n".join(rows[7:]) + "\n\\bottomrule\\end{tabular}\n")
macro("QHWMAX", f"{max(HW):.4f}")
flex = ["sp3_t", "sp5_t", "sp8_t", "bin10_t", "cfiso_t", "select_t"]
d = main[main.setting.isin(RAW) & (main.n >= 500) & main.method.isin(flex + ["linX_t", "sp3X_t", "cfgbm_t"]) & (main.N == N0)]
macro("QRAWMIN", f"{d.q_ppipp_t.min():.3f}")
macro("QRAWMINGAIN", f"{100 * (1 - d.q_ppipp_t.min()):.1f}")
d2 = fu[fu.setting.isin(RAW) & (fu.n == 2000) & fu.method.isin(["ls1_t", "ls3_t", "ls5_t"]) & (fu.N == N0)]
macro("QRAWLSMIN", f"{d2.q_ppipp_t.min():.3f}")
macro("QRAWLSGAIN", f"{100 * (1 - d2.q_ppipp_t.min()):.1f}")
d3 = fu[fu.setting.isin(RAW) & (fu.n >= 500) & fu.method.isin(["ls1_t", "ls3_t", "ls5_t", "lsX_t", "ls3X_t"]) & (fu.N == N0)]
macro("QRAWLSMINFIVEHUNDRED", f"{d3.q_ppipp_t.min():.3f}")
qany = min(d3.q_ppipp_t.min(), d.q_ppipp_t.min())
macro("QRAWANY", f"{qany:.3f}"); macro("QRAWANYGAIN", f"{100 * (1 - qany):.1f}")
dv = pd.concat([d3, d]); macro("QRAWVALIDGAIN", str(int(((dv.q_ppipp_t_hi < 0.99) & (dv.coverage >= 0.94)).sum())))
for s, k in zip(LOGIT, ["GAL", "FOR", "ALP", "HEA"]):
    macro(f"QLOGIT{k}", f"{get(main, s, 2000, 'select_t').q_ppipp_t:.3f}")
    macro(f"QLOGITLS{k}", f"{get(fu, s, 2000, 'ls3_t').q_ppipp_t:.3f}")
    macro(f"QPREDLOGIT{k}", f"{get(main, s, 2000, 'sp5_t').q_pred:.3f}")
macro("GAINLOGITMAX", f"{100 * (1 - min(get(main, s, 2000, 'select_t').q_ppipp_t for s in LOGIT)):.0f}")
macro("GAINLOGITMIN", f"{100 * (1 - max(get(main, s, 2000, 'select_t').q_ppipp_t for s in LOGIT)):.0f}")
pc = [get(main, s, 500, "ppipp_t").width / get(main, s, 500, "classical_t").width for s in RAW + LOGIT]
macro("PPCLMIN", f"{min(pc):.2f}"); macro("PPCLMAX", f"{max(pc):.2f}")

# ------------------------------------------------------------------ Table 2 : small n
sm = RAW + LOGIT
bins_ = [x for x in sm if x.split("-")[1] in ("galaxies", "forest", "alphafold", "census_healthcare")]
rows = []
for n in (30, 50):
    for src, ms in ((main, ["classical_t", "ppi_z", "ppipp_z", "ppipp_t", "sp5_t", "select_t", "cfiso_t"]), (fu, ["ppipp_t", "ls1_t", "ls3_t"])):
        for mm in ms:
            d = src[(src.setting.isin(sm)) & (src.n == n) & (src.method == mm) & (src.N == N0)]
            lab = MNAME[mm] + ("$^\\ast$" if src is fu else "")
            rows.append(f"{n} & {lab} & {len(d)} & {d.coverage.mean():.3f} & {d.coverage.min():.3f} & {int((d.coverage < 0.94).sum())} & {d.q_ppipp_t.mean():.3f} \\\\")
    rows.append("\\cmidrule{2-7}")
    for mm in ["ppipp_z", "ppipp_t", "wilson_ppipp"]:
        d = main[(main.setting.isin(bins_)) & (main.n == n) & (main.method == mm) & (main.N == N0)]
        ref = main[(main.setting.isin(bins_)) & (main.n == n) & (main.method == "ppipp_t") & (main.N == N0)].set_index("setting")
        qq = (d.set_index("setting").width / ref.width).mean()
        rows.append(f"{n} & {MNAME[mm]}, binary only & {len(d)} & {d.coverage.mean():.3f} & {d.coverage.min():.3f} & {int((d.coverage < 0.94).sum())} & {qq:.3f} \\\\")
    if n == 30:
        rows.append("\\midrule")
tex("tab_small_n.tex", "\\begin{tabular}{rlrrrrr}\\toprule\n$n$ & method & cells & mean cov. & min cov. & cells $<0.94$ & mean $q$ \\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")
b30 = main[(main.setting.isin(sm)) & (main.n.isin([30, 50])) & (main.N == N0)]
base = b30[b30.method == "ppipp_t"].set_index(["setting", "n"])
macro("SMALLNBASEVALID", str(int((base.coverage >= 0.94).sum()))); macro("SMALLNCELLS", str(len(base)))
cl = b30[b30.method == "classical_t"].set_index(["setting", "n"])
macro("SMALLNCLWINS", str(int((cl.coverage > base.coverage).sum())))
macro("SMALLNCLVALID", str(int((cl.coverage >= 0.94).sum())))
macro("COVALPHTHIRTY", f"{get(main, 'pool-alphafold-raw', 30, 'ppipp_t').coverage:.3f}")
macro("COVALPHTHIRTYCL", f"{get(main, 'pool-alphafold-raw', 30, 'classical_t').coverage:.3f}")
macro("COVINCHUNDRED", f"{get(main, 'pool-census_income-raw', 100, 'classical_t').coverage:.3f}")
macro("COVINCFIVEHUNDRED", f"{get(main, 'pool-census_income-raw', 500, 'classical_t').coverage:.3f}")
flex_small = main[(main.setting.isin(RAW + ["nonlin-0"])) & (main.n.isin([30, 50])) & main.method.isin(["sp5_t", "sp8_t", "bin10_t", "cfiso_t", "select_t"]) & (main.N == N0)]
macro("HFOURNCELLS", str(len(flex_small))); macro("HFOURNARROWER", str(int((flex_small.q_ppipp_t_hi < 0.99).sum())))
macro("HFOURNARROWERCOVLOW", str(int(((flex_small.q_ppipp_t_hi < 0.99) & (flex_small.coverage < 0.94)).sum())))
macro("QSPNONLINTHIRTY", f"{get(fu, 'nonlin-1', 30, 'sp3_t').q_ppipp_t:.2f}")
macro("QLSNONLINTHIRTY", f"{get(fu, 'nonlin-1', 30, 'ls3_t').q_ppipp_t:.2f}")

# ------------------------------------------------------------------ Table 3 : LS-PPI follow-up
rows = []
for s in ["pool-gene_expression-raw", "pool-alphafold-raw", "pool-alphafold-logit", "pool-galaxies-logit", "pool-census_income-raw", "nonlin-0", "nonlin-1", "nonlin-2"]:
    for n in (30, 100, 500):
        pp, sp, l1, l3 = (get(fu, s, n, mm) for mm in ("ppipp_t", "sp3_t", "ls1_t", "ls3_t"))
        nm = NICE.get(s, s.replace("nonlin-", "nonlin $\\gamma$="))
        rows.append(f"{nm if n == 30 else ''} & {n} & {pp.coverage:.3f} & {sp.q_ppipp_t:.3f} & {l1.q_ppipp_t:.3f} & {l1.coverage:.3f} & {l3.q_ppipp_t:.3f} & {l3.coverage:.3f} \\\\")
    rows.append("\\midrule")
tex("tab_ls.tex", "\\begin{tabular}{lrrrrrrr}\\toprule\nsetting & $n$ & PPI++ cov. & sp3 $q$ & LS1 $q$ & LS1 cov. & LS3 $q$ & LS3 cov. \\\\\\midrule\n" + "\n".join(rows[:-1]) + "\n\\bottomrule\\end{tabular}\n")
g = fu[(fu.setting == "pool-gene_expression-raw") & (fu.method == "ls1_t") & (fu.N == N0)].set_index("n")
NW = {30: "THIRTY", 50: "FIFTY", 100: "HUNDRED", 200: "TWOHUNDRED", 500: "FIVEHUNDRED"}
for n in (30, 50, 100, 200, 500):
    macro(f"GENELSQ{NW[n]}", f"{g.loc[n, 'q_ppipp_t']:.3f}")
macro("GENELSCOVTHIRTY", f"{g.loc[30, 'coverage']:.3f}")
gp = fu[(fu.setting == "pool-gene_expression-raw") & (fu.method == "ppipp_t") & (fu.N == N0)].set_index("n")
macro("GENEPPCOVTHIRTY", f"{gp.loc[30, 'coverage']:.3f}")
gz = fu[(fu.setting == "pool-gene_expression-raw") & (fu.method == "ppipp_z") & (fu.N == N0)].set_index("n")
macro("GENEZCOVTHIRTY", f"{gz.loc[30, 'coverage']:.3f}"); macro("GENEZQTHIRTY", f"{gz.loc[30, 'q_ppipp_t']:.3f}")
l3 = fu[(fu.method == "ls3_t") & (fu.N == N0) & ~fu.setting.str.startswith(("covshift", "plankton-shift"))]
macro("LSTHREEMAXQ", f"{l3.q_ppipp_t.max():.3f}"); macro("LSTHREENCELLS", str(len(l3)))
macro("LSTHREENWIDER", str(int((l3.q_ppipp_t_lo > 1.0).sum())))
l1 = fu[(fu.method == "ls1_t") & (fu.N == N0) & ~fu.setting.str.startswith(("covshift", "plankton-shift"))]
macro("LSONEMAXQ", f"{l1.q_ppipp_t.max():.3f}"); macro("LSONENWIDER", str(int((l1.q_ppipp_t_lo > 1.0).sum())))
dd = l3[l3.n >= 100]
macro("LSTHREEDCOVMEAN", f"{100 * dd.dcov_vs_ppipp_t.mean():.2f}"); macro("LSTHREEDCOVMIN", f"{100 * dd.dcov_vs_ppipp_t.min():.1f}")

# kurtosis-based first-order prediction (Remark in the paper) for K = 1
kurt = {}
for s in RAW + LOGIT:
    smp = SS.make(("pool", s.split("-", 1)[1].rsplit("-", 1)[0], s.rsplit("-", 1)[1]))
    f = smp.Z[:, 0]
    kurt[s] = float(((f - f.mean()) ** 4).mean() / f.var() ** 2)
rows = []
for s in ["pool-gene_expression-raw", "pool-alphafold-raw", "pool-census_income-raw", "pool-galaxies-raw", "pool-forest-raw", "pool-census_healthcare-raw"]:
    p = pop[s]
    for n in (50, 100, 200):
        r = n / N0
        pred = np.sqrt(1 + p["rho2"] * (kurt[s] - 1) / (n * (1 + r) ** 3 * (1 - p["rho2"] / (1 + r))))
        obs = 1 / get(fu, s, n, "ls1_t").q_ppipp_t
        rows.append(f"{NICE[s] if n == 50 else ''} & {kurt[s]:.2f} & {n} & {pred:.3f} & {obs:.3f} \\\\")
kd = []
for s_ in ["pool-gene_expression-raw", "pool-alphafold-raw", "pool-census_income-raw", "pool-galaxies-raw", "pool-forest-raw", "pool-census_healthcare-raw"]:
    p_ = pop[s_]
    for n_ in (50, 100, 200):
        r_ = n_ / N0
        pred_ = np.sqrt(1 + p_["rho2"] * (kurt[s_] - 1) / (n_ * (1 + r_) ** 3 * (1 - p_["rho2"] / (1 + r_))))
        kd.append(abs(pred_ - 1 / get(fu, s_, n_, "ls1_t").q_ppipp_t))
macro("KURTMAXDIFF", f"{max(kd):.3f}"); macro("KURTMEDDIFF", f"{np.median(kd):.3f}")
tex("tab_kurt.tex", "\\begin{tabular}{lrrrr}\\toprule\nsetting & $\\kappa_f$ & $n$ & predicted ratio & observed ratio \\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")

# ------------------------------------------------------------------ Table 4 : shift
rows = []
for s in ("plankton-noshift", "plankton-shift", "covshift-0.5-0", "covshift-0.5-1", "covshift-1-1"):
    for n in (100, 500, 2000):
        cells = []
        for src, mm in ((main, "classical_t"), (main, "ppi_z"), (main, "ppipp_t"), (main, "sp3_lam1"), (fu, "ls3_t")):
            cells.append(f"{get(src, s, n, mm).coverage:.3f}")
        rows.append(f"{s if n == 100 else ''} & {n} & " + " & ".join(cells) + " \\\\")
    rows.append("\\midrule")
tex("tab_shift.tex", "\\begin{tabular}{lrrrrrr}\\toprule\nsetting & $n$ & classical & PPI & PPI++ ($t$) & sp3-$\\lambda{=}1$ & LS3 \\\\\\midrule\n" + "\n".join(rows[:-1]) + "\n\\bottomrule\\end{tabular}\n")
macro("PLKSHIFTPPI", f"{get(main, 'plankton-shift', 2000, 'ppi_z').coverage:.3f}")
macro("PLKSHIFTPP", f"{get(main, 'plankton-shift', 2000, 'ppipp_t').coverage:.3f}")
macro("PLKSHIFTPPZ", f"{get(main, 'plankton-shift', 2000, 'ppipp_z').coverage:.3f}")
macro("PLKSHIFTCL", f"{get(main, 'plankton-shift', 500, 'classical_t').coverage:.3f}")
macro("COVSHIFTLAM", f"{get(main, 'covshift-0.5-1', 2000, 'sp3_lam1').coverage:.3f}")
macro("COVSHIFTLAMB", f"{get(main, 'covshift-1-1', 2000, 'sp3_lam1').coverage:.3f}")
macro("COVSHIFTLIN", f"{get(main, 'covshift-0.5-0', 2000, 'ppipp_t').coverage:.3f}")
macro("COVSHIFTLINPPI", f"{get(main, 'covshift-0.5-0', 2000, 'ppi_z').coverage:.3f}")

# ------------------------------------------------------------------ Table 5 : side features
rows = []
for s in ["extra-0.5-0", "extra-1-0", "extra-0-0.7", "extra-0.5-0.7"]:
    p = pop[s]
    cells = []
    for mm, pk in (("linX_t", "linX"), ("sp3X_t", "sp3X"), ("cfgbm_t", "gbmX_heldout")):
        r = get(main, s, 1000, mm)
        cells.append(f"{p[pk]:.2f} & {fq(r)} & {r.coverage:.3f}")
    r = get(fu, s, 100, "lsX_t"); r0 = get(fu, s, 100, "linX_t")
    rows.append(f"{s.replace('extra-', '')} & {p['rho2']:.2f} & " + " & ".join(cells) + f" & {r0.q_ppipp_t:.3f} & {r.q_ppipp_t:.3f} \\\\")
rows.append("\\midrule")
for s in ["pool-census_income-raw", "pool-census_healthcare-raw", "pool-census_education-raw"]:
    p = pop[s]
    cells = []
    for mm, pk in (("linX_t", "linX"), ("sp3X_t", "sp3X"), ("cfgbm_t", "gbmX_heldout")):
        r = get(main, s, 2000, mm)
        cells.append(f"{p[pk]:.3f} & {fq(r)} & {r.coverage:.3f}")
    r = get(fu, s, 100, "lsX_t"); r0 = get(fu, s, 100, "linX_t")
    rows.append(f"{NICE[s]} & {p['rho2']:.3f} & " + " & ".join(cells) + f" & {r0.q_ppipp_t:.3f} & {r.q_ppipp_t:.3f} \\\\")
tex("tab_sidefeat.tex", "\\begin{tabular}{lrrrrrrrrrrrr}\\toprule\n & & \\multicolumn{3}{c}{linX} & \\multicolumn{3}{c}{sp3X} & \\multicolumn{3}{c}{cf-gbm} & \\multicolumn{2}{c}{$n{=}100$, $q$} \\\\\n"
    " & $\\rho^2$ & $R^2$ & $q$ & cov. & $R^2$ & $q$ & cov. & $R^2$ & $q$ & cov. & linX & LS-X \\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")
cen = main[main.setting.isin(["pool-census_income-raw", "pool-census_healthcare-raw", "pool-census_education-raw"]) & main.method.isin(["linX_t", "sp3X_t", "cfgbm_t"]) & (main.N == N0)]
macro("CENQMIN", f"{cen.q_ppipp_t.min():.3f}"); macro("CENNCELLS", str(len(cen)))
cenls = fu[fu.setting.isin(["pool-census_income-raw", "pool-census_healthcare-raw", "pool-census_education-raw"]) & fu.method.isin(["lsX_t", "ls3X_t"]) & (fu.N == N0)]
macro("CENLSQMIN", f"{cenls.q_ppipp_t.min():.3f}")
macro("CENLSQMINFIVEHUNDRED", f"{cenls[cenls.n >= 500].q_ppipp_t.min():.3f}")

# ------------------------------------------------------------------ hypotheses
desc = {"H1": "raw benchmark predictions: no valid gain ($n{=}2000$)", "H2": "$q$ matches theory ($n\\geq1000$; $N$-sweep)",
        "H3": "logit scores / nonlinear: valid gain", "H4": "$n\\leq50$: no valid gain", "H5": "side features help iff informative",
        "H6": "binary / hard predictor: no gain", "H7": "shift: PPI valid, tuned $\\lambda$ not", "H8": "Wilson closer to nominal, $n\\leq50$"}
rows = [f"{k} & {desc[k]} & {hyp[k]['verdict']} \\\\" for k in ["H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8"]]
fdesc = {"H10": "LS1 narrower, no worse coverage (gene expr., $n\\leq200$)", "H11": "LS narrower than pooled-covariance basis ($\\geq3\\%$)",
         "H12": "LS coverage $\\geq0.94$ in $\\geq90\\%$ of cells, $n\\geq200$ (literal rule; iid cells only: met)", "H13": "LS3 at $N{=}100$ near prediction"}
rows += [f"H9 & select keeps validity (descriptive; no verdict) & see text \\\\"]
rows += ["\\midrule"] + [f"{k}$^\\dagger$ & {fdesc[k]} & {fhyp[k]['verdict']} \\\\" for k in ["H10", "H11", "H12", "H13"]]
tex("tab_hyp.tex", "\\begin{tabular}{llr}\\toprule\nid & prediction & verdict \\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")
macro("HTWOGRIDMAX", f"{hyp['H2']['max_abs_diff_gamma_grid']:.3f}"); macro("HTWONSWEEP", f"{hyp['H2']['max_abs_diff_Nsweep']:.3f}")
a = pd.DataFrame(hyp["H2"]["gamma_grid"]); a2 = a[a.n == 2000]
macro("HTWOMAXTWOTHOUSAND", f"{a2['diff'].abs().max():.3f}")
macro("HEIGHTCLOSER", str(hyp["H8"]["n_closer"])); macro("HEIGHTN", str(hyp["H8"]["n_cells"]))
macro("HEIGHTWR", f"{hyp['H8']['mean_width_ratio']:.2f}")
macro("HEIGHTCOVW", f"{hyp['H8']['mean_cov_wilson']:.3f}"); macro("HEIGHTCOVZ", f"{hyp['H8']['mean_cov_z']:.3f}")
macro("HELEVENOK", str(fhyp["H11"]["n_ok"])); macro("HELEVENN", str(fhyp["H11"]["n_testable"]))
macro("HTWELVELIT", f"{100 * fhyp['H12']['share_literal_119']['ls3_t']:.0f}"); macro("HTWELVELITN", str(fhyp["H12"]["n_literal"]))
macro("HTWELVELS", f"{100 * fhyp['H12']['share_cov_ge_094']['ls3_t']:.0f}"); macro("HTWELVEPP", f"{100 * fhyp['H12']['share_cov_ge_094']['ppipp_t']:.0f}")
macro("HTWELVECL", f"{100 * fhyp['H12']['share_cov_ge_094']['classical_t']:.0f}"); macro("HTWELVEN", str(fhyp["H12"]["n_cells"]))
macro("HTWELVESP", f"{100 * fhyp['H12']['share_cov_ge_094']['sp3_t']:.0f}")

# ------------------------------------------------------------------ Figure 1: q vs n (LS3, follow-up grid) and prediction
cols = plt.cm.tab10.colors
fig, ax = plt.subplots(1, 3, figsize=(10.5, 2.6))
for a_, ss, t in zip(ax, [RAW, LOGIT, NONLIN], ["real, raw predictions", "real, logit scores", "synthetic nonlin"]):
    for i, s in enumerate(ss):
        d = fu[(fu.setting == s) & (fu.method == "ls3_t") & (fu.N == N0)].sort_values("n")
        lab = NICE.get(s, s.replace("nonlin-", "$\\gamma$="))
        a_.plot(d.n, d.q_ppipp_t, "-o", ms=3, color=cols[i], label=lab)
        d5 = main[(main.setting == s) & (main.method == "sp5_t") & (main.N == N0)].sort_values("n")
        if s not in RAW:
            a_.plot(d5.n, d5.q_pred, "--", color=cols[i], lw=1)
    a_.axhline(1, color="k", lw=.6); a_.set_xscale("log"); a_.set_xlabel("labelled $n$"); a_.set_title(t, fontsize=9); a_.legend(fontsize=6, frameon=False)
ax[0].set_ylabel("width ratio $q$ (LS3 / PPI++ $t$)")
plt.tight_layout(); plt.savefig(f"{OUT}/fig_q_vs_n.pdf"); plt.savefig("/tmp/fig_q_vs_n.png", dpi=80); plt.close()

# ------------------------------------------------------------------ Figure 2: theory check
fig, ax = plt.subplots(1, 2, figsize=(7.5, 2.8))
d = main[(main.N == N0) & main.q_pred.notna() & (main.n >= 500) & ~main.setting.isin(["plankton-shift"]) & ~main.setting.str.startswith("covshift") & (main.method != "ppipp_t")]
mk = {"sp3_t": "o", "sp5_t": "s", "sp8_t": "^", "bin10_t": "v", "cfiso_t": "D", "linX_t": "x", "sp3X_t": "+", "cfgbm_t": "*", "sp3_lam1": "P"}
for mm, marker in mk.items():
    dd = d[d.method == mm]
    ax[0].scatter(dd.q_pred, dd.q_ppipp_t, s=14, marker=marker, label=MNAME[mm], alpha=.7)
ax[0].plot([.3, 1.1], [.3, 1.1], "k-", lw=.6); ax[0].set_xlabel("predicted $q$ (population $R^2$)"); ax[0].set_ylabel("observed $q$")
ax[0].legend(fontsize=6, ncol=2, frameon=False); ax[0].set_title("main grid, all cells with $n\\geq 500$", fontsize=9)
for i, s in enumerate(["nonlin-0.5", "nonlin-1", "nonlin-2"]):
    d2 = main[(main.N == N0) & (main.method == "sp3_t") & (main.setting == s)].sort_values("n")
    d3 = fu[(fu.N == N0) & (fu.method == "ls3_t") & (fu.setting == s)].sort_values("n")
    g_ = s.replace("nonlin-", "")
    ax[1].plot(d2.n, d2.q_ppipp_t, "-o", ms=3, color=cols[i], label=f"sp3, $\\gamma$={g_}")
    ax[1].plot(d3.n, d3.q_ppipp_t, "-s", ms=3, color=cols[i], mfc="none", label=f"LS3, $\\gamma$={g_}")
    ax[1].plot(d2.n, d2.q_pred, "--", color=cols[i], lw=1)
ax[1].set_xscale("log"); ax[1].set_xlabel("labelled $n$"); ax[1].set_ylabel("width ratio $q$"); ax[1].legend(fontsize=5, frameon=False, ncol=1)
ax[1].set_title("finite-$n$ cost of the PPI++ coefficient (dashed: asymptotic)", fontsize=8)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_theory.pdf"); plt.savefig("/tmp/fig_theory.png", dpi=80); plt.close()

# ------------------------------------------------------------------ Figure 3: coverage vs n
fig, ax = plt.subplots(1, 3, figsize=(10.5, 2.5), sharey=True)
for a_, (t, ss) in zip(ax, [("real raw (7 settings)", RAW), ("real logit (4)", LOGIT), ("synthetic nonlin (5)", NONLIN)]):
    for i, (src, mm) in enumerate([(main, "classical_t"), (main, "ppipp_z"), (main, "ppipp_t"), (fu, "ls3_t"), (main, "sp5_t"), (main, "select_t")]):
        d = src[(src.setting.isin(ss)) & (src.method == mm) & (src.N == N0)].groupby("n").coverage.agg(["mean", "min"])
        a_.plot(d.index, d["mean"], "-o", ms=3, color=cols[i], label=MNAME[mm])
        a_.plot(d.index, d["min"], ":", color=cols[i], lw=1)
    a_.axhline(.95, color="k", lw=.6); a_.set_xscale("log"); a_.set_xlabel("labelled $n$"); a_.set_title(t, fontsize=9)
ax[0].set_ylabel("coverage (solid: mean, dotted: min over settings)"); ax[0].legend(fontsize=6, frameon=False, loc="lower right")
ax[0].set_ylim(0.78, 0.97)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_coverage.pdf"); plt.savefig("/tmp/fig_coverage.png", dpi=80); plt.close()

# ------------------------------------------------------------------ appendix: protocol, ballots, timing, n=500 table
rows = []
for s in sorted(prot.setting.unique()):
    for n in (100, 500, 1000):
        Nn = int(prot[(prot.setting == s) & (prot.n == n)].N.iloc[0])
        cells = []
        for mm in ("ppipp_t", "sp5_t", "select_t"):
            r = get(prot, s, n, mm, N=Nn)
            cells.append(f"{r.q_ppipp_t:.3f} & {r.coverage:.3f}")
        rows.append(f"{s.replace('poolrest-', '').replace('_', chr(92) + '_')} & {n} & " + " & ".join(cells) + " \\\\")
tex("tab_protocol.tex", "\\begin{tabular}{lrrrrrrr}\\toprule\nsetting & $n$ & PPI++ $q$ & cov. & sp5 $q$ & cov. & select $q$ & cov. \\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")
rows = []
for mm in ["classical_t", "ppi_z", "ppipp_z", "ppipp_t", "sp3_t", "wilson_ppipp"]:
    r = ball[mm]
    rows.append(f"{MNAME[mm]} & {r['theta']:.4f} & [{r['lo']:.4f}, {r['hi']:.4f}] & {r['width']:.4f} \\\\")
tex("tab_ballots.tex", "\\begin{tabular}{lrrr}\\toprule\nmethod & estimate & 95\\% interval & width \\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")
macro("BALLN", str(ball["n"])); macro("BALLNU", str(ball["N"]))
macro("BALLRATIO", f"{ball['ppipp_t']['width'] / ball['classical_t']['width']:.2f}")
tm = pd.concat([main, fu]).groupby("method").sec_per_trial.mean() * 1000
rows = [f"{MNAME[mm]} & {tm[mm]:.1f} \\\\" for mm in ["classical_t", "ppi_z", "ppipp_z", "ppipp_t", "sp3_t", "sp5_t", "sp8_t", "bin10_t", "sp3_lam1", "cfiso_t", "select_t", "wilson_ppipp", "ls1_t", "ls3_t", "ls5_t", "linX_t", "sp3X_t", "cfgbm_t", "lsX_t", "ls3X_t"] if mm in tm.index]
tex("tab_timing.tex", "\\begin{tabular}{lr}\\toprule\nmethod & ms per trial (wall clock) \\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")
rows = []
for s in RAW + LOGIT:
    r5, rs, rc = get(main, s, 500, "sp5_t"), get(main, s, 500, "select_t"), get(main, s, 500, "cfiso_t")
    r3 = get(fu, s, 500, "ls3_t")
    rows.append(f"{NICE[s]} & {r5.q_pred:.3f} & {r5.q_ppipp_t:.3f} & {rs.q_ppipp_t:.3f} & {rc.q_ppipp_t:.3f} & {r3.q_ppipp_t:.3f} & {get(main, s, 500, 'ppipp_t').coverage:.3f} & {rs.coverage:.3f} & {r3.coverage:.3f} \\\\")
tex("tab_real500.tex", "\\begin{tabular}{lrrrrrrrr}\\toprule\nsetting & $q_{\\rm pred}$ & sp5 & select & cf-iso & LS3 & cov. PPI++ & cov. select & cov. LS3 \\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")

for g_, k in (("0.5", "FIVE"), ("1", "ONE"), ("2", "TWO")):
    macro(f"QNONLIN{k}", f"{get(fu, 'nonlin-' + g_, 2000, 'ls3_t').q_ppipp_t:.2f}")
    macro(f"QNONLINPRED{k}", f"{get(main, 'nonlin-' + g_, 2000, 'sp5_t').q_pred:.2f}")
    macro(f"QNONLIN{k}THIRTY", f"{get(fu, 'nonlin-' + g_, 30, 'ls3_t').q_ppipp_t:.2f}")
macro("QNONLINTWOGAIN", f"{100 * (1 - get(fu, 'nonlin-2', 2000, 'ls3_t').q_ppipp_t):.0f}")
macro("QNONLINFIVEGAIN", f"{100 * (1 - get(fu, 'nonlin-0.5', 2000, 'ls3_t').q_ppipp_t):.0f}")

# ------------------------------------------------------------------ parameter table (assumption parameters per component)
rows = []
for s in RAW + LOGIT:
    smp = SS.make(("pool", s.split("-", 1)[1].rsplit("-", 1)[0], s.rsplit("-", 1)[1]))
    p = pop[s]
    ybar = f"{smp.Y.mean():.3f}"
    rows.append(f"{NICE[s]} & {smp.M} & {ybar} & {p['var_Y']:.3g} & {p['rho2']:.3f} & {p['sp5']:.3f} & {p['iso_heldout']:.3f} & {kurt[s]:.2f} \\\\")
tex("tab_params.tex", "\\begin{tabular}{lrrrrrrr}\\toprule\nsetting & pool size $M$ & mean $Y$ & Var $Y$ & $\\rho^2$ & $\\eta^2_5$ & $\\eta^2_{\\rm iso}$ (held out) & $\\kappa_f$ \\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")

# ------------------------------------------------------------------ details of registered checks
H = hyp
hd = []
hd.append(f"H1 & settings with a valid gain at $n=2000$: {len(H['H1']['settings_with_valid_gain_n2000'])} of 7; min $q$ = {H['H1']['min_q']:.3f} \\\\")
hd.append(f"H2 & max $|q_{{obs}}-q_{{pred}}|$: {H['H2']['max_abs_diff_gamma_grid']:.3f} ($n\\in\\{{1000,2000\\}}$), {float(hyp['H2']['max_abs_diff_Nsweep']):.3f} ($N$-sweep); at $n=2000$ only: {a2['diff'].abs().max():.3f} \\\\")
hd.append(f"H3 & valid gain in {sum(v['valid_gain_any'] for v in H['H3']['cells'].values())} of {len(H['H3']['cells'])} cells \\\\")
hd.append(f"H4 & {H['H4']['n_valid_gain']} valid gains in {H['H4']['n_cells']} cells; $q\\in[{H['H4']['q_range'][0]:.3f},{H['H4']['q_range'][1]:.3f}]$ \\\\")
hd.append(f"H5 & census valid gains {H['H5']['census_valid_gains']} of {H['H5']['census_cells']}; extra-cell rule violations {sum(x['rule_ok'] is False for x in H['H5']['extra'])} \\\\")
hd.append(f"H6 & max $|q-1|$ basis {H['H6']['max_abs_dev_basis']:.1e}; cf-iso/select {H['H6']['max_abs_dev_cfiso_select']:.3f} \\\\")
hd.append(f"H7 & plankton $n=2000$: PPI {H['H7']['plankton_shift_n2000_cov']['ppi_z']:.3f}, PPI++ ($t$) {H['H7']['plankton_shift_n2000_cov']['ppipp_t']:.3f}; covshift(.5,1): sp3-$\\lambda{{=}}1$ {H['H7']['covshift_0p5_1_n2000_cov']['sp3_lam1']:.3f} (threshold 0.94) \\\\")
hd.append(f"H8 & Wilson closer to 0.95 in {H['H8']['n_closer']} of {H['H8']['n_cells']} cells \\\\")
F = fhyp
hd.append("\\midrule")
hd.append(f"H10$^\\dagger$ & LS1 gene expr. $q$ at $n=30,50,100,200$: " + ", ".join(f"{x['q_ppipp_t']:.3f}" for x in sorted(F['H10']['gene'], key=lambda x: x['n'])) + " \\\\")
hd.append(f"H11$^\\dagger$ & {F['H11']['n_ok']} of {F['H11']['n_testable']} testable (LS3 vs sp3) cells pass; width ratios LS3/sp3 " + ", ".join(f"{x['ratio']:.3f}" for x in F['H11']['cells'] if 'ratio' in x) + f"; the registered ls5-vs-sp5 pairs and the $\\gamma=2$, $n=300$ cell were untestable ({F['H11']['n_registered_pairs']} pairs registered) \\\\")
hd.append(f"H12$^\\dagger$ & literal rule (registered {F['H12']['n_literal']} cells incl.\\ covshift, $n\\geq200$): coverage $\\geq0.94$ in LS1 {F['H12']['share_literal_119']['ls1_t']:.2f}, LS3 {F['H12']['share_literal_119']['ls3_t']:.2f}, LS5 {F['H12']['share_literal_119']['ls5_t']:.2f} (PPI++ ($t$) {F['H12']['share_literal_119']['ppipp_t']:.2f}) $\\Rightarrow$ refuted; iid cells only ({F['H12']['n_cells']} cells, extended grid; a deviation): LS3 {F['H12']['share_cov_ge_094']['ls3_t']:.2f}, PPI++ ($t$) {F['H12']['share_cov_ge_094']['ppipp_t']:.2f}, classical {F['H12']['share_cov_ge_094']['classical_t']:.2f} \\\\")
hd.append(f"H13$^\\dagger$ & $N=100$, $n=300$: LS3 $q={F['H13']['q_ls3']:.3f}$ (prediction {F['H13']['q_pred']:.3f}); sp3 {F['H13']['q_sp3']:.3f}; sp3-$\\lambda{{=}}1$ {F['H13']['q_sp3_lam1']:.3f} \\\\")
tex("tab_hypdetail.tex", "\\begin{tabular}{lp{11.2cm}}\\toprule\nid & key numbers \\\\\\midrule\n" + "\n".join(hd) + "\n\\bottomrule\\end{tabular}\n")

# ------------------------------------------------------------------ failure conditions: where LS3 is not (one of) the best
allc = fu[(fu.N == N0) & ~fu.setting.str.startswith(("covshift", "plankton-shift"))]
piv = allc.pivot_table(index=["setting", "n"], columns="method", values="width")
best = piv[["ppipp_t", "sp3_t", "ls1_t", "ls3_t", "ls5_t"]].idxmin(axis=1)
macro("LSTHREEBEST", str(int((best == "ls3_t").sum()))); macro("LSTHREEBESTN", str(len(best)))
macro("LSTHREEORFIVEBEST", str(int(best.isin(["ls3_t", "ls5_t"]).sum())))
macro("LSONEBEST", str(int((best == "ls1_t").sum())))
cl3 = l3[l3.coverage < 0.94]
macro("LSTHREELOWCOV", str(len(cl3))); macro("LSTHREELOWCOVSMALL", str(int((cl3.n <= 100).sum())))
macro("PPLOWCOV", str(int((fu[(fu.method == "ppipp_t") & (fu.N == N0) & ~fu.setting.str.startswith(("covshift", "plankton-shift"))].coverage < 0.94).sum())))

# plankton: residual stability and clipping of lambda
pk = SS.make(("plankton", "shift"))
macro("PLKRESIDA", f"{(pk.YL - pk.fL).mean():.4f}"); macro("PLKRESIDB", f"{(pk.YU - pk.fU).mean():.4f}")
for n_ in (500, 2000):
    cnt = 0
    for t_ in range(1000):
        rg = np.random.default_rng(1000 + t_)
        Y_, ZL_, ZU_ = pk(rg, n_, N0)
        fa = np.concatenate([ZL_[:, 0], ZU_[:, 0]])
        lam_ = ((ZL_[:, 0] - ZL_[:, 0].mean()) @ (Y_ - Y_.mean()) / n_) / ((1 + n_ / N0) * np.var(fa, ddof=1))
        cnt += lam_ > 1
    macro(f"PLKLAMCLIP{'FIVEHUNDRED' if n_ == 500 else 'TWOTHOUSAND'}", f"{100 * cnt / 1000:.0f}")
fg = SS.make(("pool", "gene_expression", "raw")); macro("GENESLOPE", f"{np.cov(fg.Y, fg.Z[:, 0])[0, 1] / fg.Z[:, 0].var():.2f}")

H9 = hyp["H9"]["share_sig_undercoverage_by_method"]
macro("HNINESEL", f"{100 * H9['select_t']:.0f}"); macro("HNINEPP", f"{100 * H9['ppipp_t']:.0f}"); macro("HNINECL", f"{100 * H9['classical_t']:.0f}")
macro("HNINELS", f"{100 * H9['sp5_t']:.0f}")
# vs clipped PPI++ (z)
g_ = fu[(fu.setting == "pool-gene_expression-raw") & (fu.N == N0)]
zq = lambda n_, mm: g_[(g_.n == n_) & (g_.method == mm)].width.iloc[0] / g_[(g_.n == n_) & (g_.method == "ppipp_z")].width.iloc[0]
macro("GENELSVSZTHIRTY", f"{zq(30, 'ls1_t'):.2f}"); macro("GENELSVSZGAINTHIRTY", f"{100 * (1 - zq(30, 'ls1_t')):.0f}")
macro("GENELSFIVEVSZ", f"{zq(500, 'ls5_t'):.3f}"); macro("GENELSFIVEVSZGAIN", f"{100 * (1 - zq(500, 'ls5_t')):.1f}")
# Wilson vs PPI++ (t) on the binary settings; alphafold
wb = main[(main.setting.isin(bins_)) & (main.N == N0)]
for n_, k_ in ((30, "THIRTY"), (50, "FIFTY")):
    macro(f"WILSONCOV{k_}", f"{wb[(wb.n == n_) & (wb.method == 'wilson_ppipp')].coverage.mean():.3f}")
    macro(f"PPTCOVBIN{k_}", f"{wb[(wb.n == n_) & (wb.method == 'ppipp_t')].coverage.mean():.3f}")
macro("WILSONALPH", f"{get(main, 'pool-alphafold-raw', 30, 'wilson_ppipp').coverage:.3f}")
macro("PPZALPH", f"{get(main, 'pool-alphafold-raw', 30, 'ppipp_z').coverage:.3f}")
macro("PPTALPH", f"{get(main, 'pool-alphafold-raw', 30, 'ppipp_t').coverage:.3f}")
# clipping of binary intervals
cb = main[(main.setting.isin(bins_)) & (main.N == N0) & (main.method == "ppipp_t")]
for n_, k_ in ((30, "THIRTY"), (500, "FIVEHUNDRED")):
    c_ = cb[cb.n == n_]
    macro(f"CLIPSAVE{k_}", f"{100 * (1 - (c_.cwidth / c_.width)).mean():.1f}"); macro(f"CLIPSAVEMAX{k_}", f"{100 * (1 - (c_.cwidth / c_.width)).max():.1f}")
# figure-2a deviation
dd2 = main[(main.N == N0) & main.q_pred.notna() & (main.n >= 500) & ~main.setting.isin(["plankton-shift"]) & ~main.setting.str.startswith("covshift") & (main.method != "ppipp_t")]
macro("FIGTWOMAXDEV", f"{(dd2.q_ppipp_t - dd2.q_pred).abs().max():.3f}")
macro("FIGTWOMEDDEV", f"{(dd2.q_ppipp_t - dd2.q_pred).abs().median():.3f}")
d_5 = dd2[dd2.n >= 1000]; macro("FIGTWOMAXDEVTHOUSAND", f"{(d_5.q_ppipp_t - d_5.q_pred).abs().max():.3f}")
macro("FIGTWOMAXDEVTWOTHOUSAND", f"{(dd2[dd2.n == 2000].q_ppipp_t - dd2[dd2.n == 2000].q_pred).abs().max():.3f}")
macro("GENELSGAIN", f"{100 * (1 - g.loc[30, 'q_ppipp_t']):.0f}")
dflex = main[main.method.isin(["sp3_t", "sp5_t", "sp8_t"]) & (main.n == 30) & (main.N == N0) & ~main.setting.str.startswith(("covshift", "plankton-shift"))]
macro("QFLEXMAXTHIRTY", f"{dflex.q_ppipp_t.max():.2f}")
macro("HONEFLEXCELLS", str(len(main[main.setting.isin(RAW) & (main.n >= 500) & main.method.isin(flex + ["linX_t", "sp3X_t", "cfgbm_t"]) & (main.N == N0)])))
ds = fu[(fu.N == N0) & (fu.n <= 50) & ~fu.setting.str.startswith(("covshift", "plankton-shift"))]
for mm, nm in (("ls1_t", "LSONE"), ("ls3_t", "LSTHREE")):
    x = ds[ds.method == mm].sort_values("dcov_vs_ppipp_t").iloc[0]
    macro(f"{nm}WORSTDCOVSMALL", f"{100 * x.dcov_vs_ppipp_t:.1f}")
    macro(f"{nm}NUNDERSMALL", str(int((ds[ds.method == mm].dcov_vs_ppipp_t < -0.02).sum())))
macro("LSSMALLNCELLS", str(int((ds.method == "ls3_t").sum())))
a_ = get(fu, "pool-alphafold-raw", 30, "ls3_t"); macro("LSTHREEALPHCOV", f"{a_.coverage:.3f}")
macro("PPALPHCOV", f"{get(fu, 'pool-alphafold-raw', 30, 'ppipp_t').coverage:.3f}")
macro("LSONEALPHCOV", f"{get(fu, 'pool-alphafold-raw', 30, 'ls1_t').coverage:.3f}")
dp = prot[(prot.setting.isin(["poolrest-galaxies-raw", "poolrest-forest-raw", "poolrest-alphafold-raw", "poolrest-gene_expression-raw"])) & (prot.n == 1000) & prot.method.isin(flex)]
macro("PROTRAWMIN", f"{dp.q_ppipp_t.min():.3f}")
macro("PROTALPLOGIT", f"{prot[(prot.setting == 'poolrest-alphafold-logit') & (prot.n == 1000) & (prot.method == 'select_t')].q_ppipp_t.iloc[0]:.3f}")
macro("PROTGALLOGIT", f"{prot[(prot.setting == 'poolrest-galaxies-logit') & (prot.n == 1000) & (prot.method == 'select_t')].q_ppipp_t.iloc[0]:.3f}")
tex("numbers.tex", "".join(f"\\newcommand{{\\{k}}}{{{v}\\xspace}}\n" for k, v in nums.items()))
print(json.dumps(nums, indent=0))
