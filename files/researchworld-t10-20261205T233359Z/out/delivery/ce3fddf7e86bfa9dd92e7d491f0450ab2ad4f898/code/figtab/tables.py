"""Tables (tab1_coverage, tab2_widths, tabA_cells, tabA_ablation): LaTeX/booktabs, every cell read from results/cells.csv and results/paired.csv.
Only rows with status == run are used; a cell with no result is listed as not run in the footnote and has no row.
Writes paper/tables/<id>.tex (fragments: \\begin{table*} ... \\end{table*}, no \\input of packages)."""
import sys, pathlib
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import style

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "paper/tables"; OUT.mkdir(exist_ok=True)
C = pd.read_csv(ROOT / "results/cells.csv"); P = pd.read_csv(ROOT / "results/paired.csv")
R = style.PRIMARY_RULE
C["rule"] = C.interval.fillna("")
Cm = C[(C.estimand == "mean") | (C.interval == R)]          # quantile rows: primary rule only (every arm)
Cm = Cm[Cm.status == "run"]
NAME = {"classical": "classical", "ppi": "PPI", "package_ppi": "PPI (pkg)", "ppi++": "PPI++", "package_ppi++": "PPI++ (pkg)",
        "A_star": "A$^\\ast$", "crossppi_1d": "cross-PPI", "calppi_1d_tuned": "+ cal. $h$", "calppi": "CalPPI",
        "calppi_bin": "CalPPI (bins)", "strat_ppi": "strat. PPI"}
DS = {"gene_expression": "gene expr.", "census_income": "census income", "acs_income": "ACS income", "california_housing": "Calif. housing",
      "census_healthcare": "census health", "census_education": "census educ.", "plankton_noshift": "plankton", "galaxies": "galaxies",
      "alphafold": "AlphaFold", "forest": "forest", "ballots": "ballots"}
def dsn(s): return DS.get(s, s.replace("_", " "))
def cell_label(r):
    q = f", $q{{=}}{r.q_or_t:g}$" if r.estimand == "quantile" else ""
    return f"{dsn(r.dataset)}{q}"
def cov(r, mark=True):
    s = f"{100*r.coverage:.1f}\\,$\\pm$\\,{196*r.coverage_mcse:.1f}"
    return f"\\textbf{{{s}}}" if (mark and r.cov_hi < 0.95) else s
def sig(x):
    """3 significant digits, no exponent; thousands separated by a thin space."""
    if x == 0: return "0"
    d = int(np.floor(np.log10(abs(x))))
    v = round(x, 2 - d)
    return f"{v:,.0f}".replace(",", "\\,") if d >= 2 else f"{v:.{max(0, 2 - d)}f}"
def b3(x): return f"{x:.3f}".lstrip("0")   # bracket endpoints: 0.976 -> .976 (ratios here are never negative)
def ratio(r, ref):
    q = P[(P.dataset == r.dataset) & (P.estimand == r.estimand) & (P.n == r.n) & (P.N == r.N) & (P.method == "calppi") & (P.ref_method == ref)
          & ((P.q_or_t == r.q_or_t) if r.estimand == "quantile" else True)
          & (P.interval == (R if r.estimand == "quantile" else "z")) & (P.status == "run")]
    if r.estimand == "quantile":
        q = q[q.ref_interval == R]
    if q.empty: return None
    q = q.iloc[0]
    s = f"{q.ratio_of_means:.3f} [{b3(q.ratio_lo)},{b3(q.ratio_hi)}]"
    return f"\\textbf{{{s}}}" if q.ratio_hi < 1 else s
def write(name, body):
    (OUT / f"{name}.tex").write_text(body); print("wrote", name, body.count("\\\\"), "lines")
def prim(df): return df[df.is_primary == True]
def key(d): return d.sort_values(["estimand", "dataset", "q_or_t", "n"])

# ---- Table 1: coverage summary over primary cells (main text) and the failing cells, explicitly
ARMS = ["classical", "ppi", "package_ppi++", "ppi++", "A_star", "calppi"]
pc = prim(Cm[Cm.method.isin(ARMS)])
rows = []
for m in ARMS:
    r = {"arm": NAME[m]}
    for est in ("mean", "quantile"):
        d = pc[(pc.method == m) & (pc.estimand == est)]
        if d.empty: r[est] = None; continue
        under = d[d.cov_hi < 0.95]
        r[est] = (len(d), len(under), d.coverage.min(), d.coverage.max())
    rows.append(r)
fail = key(pc[(pc.method == "calppi") & (pc.cov_hi < 0.95)])
lines = ["\\begin{table}[t]\n\\caption{Coverage of the 95\\% intervals over the primary cells of the experiment grid: for each arm, the number of cells (mean) or cell--level pairs (quantile) in which the arm undercovers (upper end of the 95\\% Wilson interval of the coverage below 95\\%), and the lowest and highest coverage (\\%). Quantile arms all use the primary interval rule (rearranged CDF, null-variance studentisation). The cells that fail are listed in the text and in \\Cref{tab:cells}; ``not run'' = no result for that arm.}\n\\label{tab:coverage}\n\\centering\\small\\setlength{\\tabcolsep}{3pt}\n\\begin{tabular}{lrrrrrr}\n\\toprule",
         " & \\multicolumn{3}{c}{mean (cells)} & \\multicolumn{3}{c}{quantile (cells $\\times$ levels)} \\\\",
         "\\cmidrule(lr){2-4}\\cmidrule(lr){5-7}",
         "arm & under & min & max & under & min & max \\\\\n\\midrule"]
for r in rows:
    def part(v):
        return "\\multicolumn{3}{c}{not run}" if v is None else f"{v[1]}/{v[0]} & {100*v[2]:.1f} & {100*v[3]:.1f}"
    lines.append(f"{r['arm']} & {part(r['mean'])} & {part(r['quantile'])} \\\\")
lines.append("\\bottomrule\n\\end{tabular}\n\\end{table}\n")
write("tab1_coverage", "\n".join(lines))
(OUT / "tab1_coverage_failing_cells.txt").write_text("\n".join(
    f"{cell_label(r)} n={int(r.n)} N={int(r.N)}: CalPPI {100*r.coverage:.1f} (Wilson upper {100*r.cov_hi:.1f})" for r in fail.itertuples()))

# ---- Table 2: primary cells at n=200: raw widths and paired ratios
AV = pd.read_csv(ROOT / "results/astar_valid.csv")
AV = AV[AV.variant == "jack_t"]
def jack(r):
    """A* with the delete-one-label jackknife variance and a t critical value (n-1 df), on the grid's draws:
    (CalPPI / A*-J ratio string, coverage string), or None when the cell has no row."""
    g = AV[(AV.dataset == r.dataset) & (AV.estimand == r.estimand) & (AV.n == r.n) & (AV.N == r.N)]
    if r.estimand == "quantile": g = g[np.isclose(g.q, r.q_or_t)]
    if len(g) != 1: return None
    g = g.iloc[0]
    # width_ratio_vs_calppi is A*-J / CalPPI; the table reads CalPPI / A*-J
    s = f"{1/g.width_ratio_vs_calppi:.3f} [{b3(1/g.ratio_hi)},{b3(1/g.ratio_lo)}]"
    s = f"\\textbf{{{s}}}" if 1/g.ratio_lo < 1 else s
    c = f"{100*g.coverage:.1f}\\,$\\pm$\\,{196*np.sqrt(g.coverage*(1-g.coverage)/g.reps):.1f}"
    return s, (f"\\textbf{{{c}}}" if g.cov_hi < 0.95 else c), g.coverage
def tab2(nsel, name, star=False):
    d = key(prim(Cm[(Cm.n == nsel) & (Cm.method.isin(["package_ppi++", "ppi++", "A_star", "calppi"]))]))
    keys = d[["dataset", "estimand", "q_or_t", "n", "N"]].drop_duplicates()
    jc = []
    out = ["\\begin{table*}[t]\n\\caption{Width of the CalPPI interval against the strongest PPI-type baselines at the primary cells with $n=200$. P-i = package PPI++ for the mean and our power-tuned PPI++ for quantiles; A$^\\ast$ = PPI++ with a richer linear control. Ratios of widths are paired on the same draws (ratio of mean widths, 95\\% bootstrap interval over repetitions in brackets, bold where the interval lies below 1); coverage of each arm is $\\pm$ twice the Monte-Carlo standard error, bold where the Wilson interval lies below 95\\%, so a width ratio below 1 read next to an undercovering arm is not a gain at equal coverage. A$^\\ast_J$ = A$^\\ast$ with a delete-one-label jackknife variance and a $t$ critical value on $n-1$ degrees of freedom, on the same draws (600 repetitions at the quantile cells, 600--1000 at the mean cells). @@JC@@ The widths themselves are in \\Cref{tab:cells}. A dash = paired ratio not available.}\n\\label{tab:widths}\n\\centering\\footnotesize\\setlength{\\tabcolsep}{2.4pt}\n\\begin{tabular}{lrrrrrrr}\n\\toprule",
           "cell & \\multicolumn{3}{c}{CalPPI width ratio to} & \\multicolumn{4}{c}{coverage (\\%)} \\\\\n\\cmidrule(lr){2-4}\\cmidrule(lr){5-8}\n & P-i & A$^\\ast$ & A$^\\ast_J$ & P-i & A$^\\ast$ & A$^\\ast_J$ & CalPPI \\\\\n\\midrule"]
    for k in keys.itertuples():
        g = d[(d.dataset == k.dataset) & (d.estimand == k.estimand) & (d.n == k.n) & (d.N == k.N)]
        if k.estimand == "quantile": g = g[g.q_or_t == k.q_or_t]
        pi = "package_ppi++" if k.estimand == "mean" else "ppi++"
        w = {m: g[g.method == m] for m in (pi, "A_star", "calppi")}
        if any(v.empty for v in w.values()): continue
        cr = w["calppi"].iloc[0]
        r1, r2 = ratio(cr, pi), ratio(cr, "A_star")
        j = jack(cr) or ("--", "--", None)
        if j[2] is not None: jc.append((j[2], cr.coverage))
        out.append(f"{cell_label(cr)} & "
                   f"{r1 or '--'} & {r2 or '--'} & {j[0]} & {cov(w[pi].iloc[0])} & {cov(w['A_star'].iloc[0])} & {j[1]} & {cov(cr)} \\\\")
    if jc:
        a, c = np.array(jc).T
        out[0] = out[0].replace("@@JC@@", f"Its coverage ({100*a.min():.1f}--{100*a.max():.1f}\\%) is at or above CalPPI's in {int((a >= c).sum())} of {len(jc)} rows, so the ratios to A$^\\ast_J$ are not at equal coverage either.")
    else:
        out[0] = out[0].replace(" @@JC@@", "")
    out.append("\\bottomrule\n\\end{tabular}\n\\end{table*}\n")
    write(name, "\n".join(out))
tab2(200, "tab2_widths")

# ---- Appendix: per-cell coverage, widths and interval score, all arms, primary cells
def tabA_cells():
    d = key(prim(Cm))
    out = ["\\begin{small}\n\\begin{longtable}{llrrrrr}\n\\caption{Per-cell results of every arm at the primary cells: coverage (\\%, $\\pm$ twice the Monte-Carlo standard error; bold where the Wilson interval lies below 95\\%), mean width in the units of $Y$, interval score at level 0.05 (lower is better) and the number of repetitions.}\\label{tab:cells}\\\\\n\\toprule",
           "cell & arm & $n$ & coverage (\\%) & mean width & interval score & reps \\\\\n\\midrule\\endfirsthead\n\\toprule",
           "cell & arm & $n$ & coverage (\\%) & mean width & interval score & reps \\\\\n\\midrule\\endhead\n\\bottomrule\\endlastfoot"]
    for k, g in d.groupby(["estimand", "dataset", "q_or_t", "n", "N"], dropna=False, sort=False):
        first = True
        for r in g.sort_values("ladder_rung", na_position="last").itertuples():
            out.append(f"{cell_label(r) if first else ''} & {NAME.get(r.method, r.method)} & {int(r.n) if first else ''} & {cov(r)} & "
                       f"{sig(r.mean_width)} & {sig(r.interval_score)} & {int(r.n_reps)} \\\\"); first = False
        out.append("\\midrule")
    out.append("\\end{longtable}\n\\end{small}\n")
    write("tabA_cells", "\n".join(out))
tabA_cells()

# ---- Appendix: ablation ladder, width relative to PPI++ (same rule, same draws read from the per-cell means) and coverage
def tabA_ablation():
    ladder = ["classical", "ppi", "ppi++", "calppi_1d_tuned", "calppi", "calppi_bin", "crossppi_1d", "strat_ppi", "A_star"]
    d = key(prim(Cm[Cm.method.isin(ladder)]))
    out = ["\\begin{table*}[t]\n\\caption{Ablation ladder at the primary cells: mean width of each arm relative to PPI++ (same draws, same interval rule). Left to right: labelled data only, PPI, PPI++, cross-fitted calibration map with tuned weight, CalPPI (map plus linear control), and the side arms (binned map, cross-PPI, post-stratified PPI, richer linear control A$^\\ast$). A dash = arm not run in that cell.}\n\\label{tab:ablation}\n\\centering\\small\\setlength{\\tabcolsep}{3pt}\n\\begin{tabular}{l" + "r" * len(ladder) + "}\n\\toprule",
           "cell & " + " & ".join(NAME[m] for m in ladder) + " \\\\\n\\midrule"]
    for k, g in d.groupby(["estimand", "dataset", "q_or_t", "n", "N"], dropna=False, sort=False):
        base = g[g.method == "ppi++"]
        if base.empty: continue
        b = base.iloc[0].mean_width
        cells = []
        for m in ladder:
            x = g[g.method == m]
            cells.append("--" if x.empty else f"{x.iloc[0].mean_width / b:.3f}")
        r0 = g.iloc[0]
        out.append(f"{cell_label(r0)}, $n{{=}}{int(r0.n)}$ & " + " & ".join(cells) + " \\\\")
    out.append("\\bottomrule\n\\end{tabular}\n\\end{table*}\n")
    write("tabA_ablation", "\n".join(out))
tabA_ablation()

# ---- Appendix: oracle-calibrated matched-coverage width (diagnostic, uses the truth; not a procedure)
def tabA_oracle(nsel=200):
    d = key(prim(Cm[(Cm.n == nsel) & (Cm.method.isin(["ppi++", "A_star", "calppi"]))]))
    keys = d[["dataset", "estimand", "q_or_t", "n", "N"]].drop_duplicates()
    out = ["\\begin{table*}[t]\n\\caption{Oracle-calibrated diagnostic at the primary cells with $n=200$. For each arm the critical value is enlarged or shrunk, using the true parameter, until its coverage over the repetitions is 95\\%, and the mean width at that critical value is reported (units of $Y$; for quantiles the critical value is searched on a grid from 1.28 to 3.0). This is not a procedure: it separates the width an arm would need for nominal coverage from the width its own critical value gives. The last two columns are ratios of these matched widths. PPI++ is our own implementation (the package version has no matched width).}",
           "\\label{tab:oracle}\n\\centering\\small\\setlength{\\tabcolsep}{3pt}\n\\begin{tabular}{lrrrrrrr}\n\\toprule",
           "cell & $N$ & \\multicolumn{3}{c}{matched width} & \\multicolumn{2}{c}{ratio of matched widths} & coverage CalPPI \\\\\n\\cmidrule(lr){3-5}\\cmidrule(lr){6-7}\n & & PPI++ & A$^\\ast$ & CalPPI & CalPPI / PPI++ & CalPPI / A$^\\ast$ & (own critical value, \\%) \\\\\n\\midrule"]
    for k in keys.itertuples():
        g = d[(d.dataset == k.dataset) & (d.estimand == k.estimand) & (d.n == k.n) & (d.N == k.N)]
        if k.estimand == "quantile": g = g[g.q_or_t == k.q_or_t]
        w = {m: g[g.method == m] for m in ("ppi++", "A_star", "calppi")}
        if any(v.empty or not np.isfinite(v.iloc[0].matched_cov_width) for v in w.values()): continue
        m = {a: w[a].iloc[0].matched_cov_width for a in w}
        out.append(f"{cell_label(w['calppi'].iloc[0])} & {int(k.N)} & {sig(m['ppi++'])} & {sig(m['A_star'])} & {sig(m['calppi'])} & "
                   f"{m['calppi']/m['ppi++']:.3f} & {m['calppi']/m['A_star']:.3f} & {cov(w['calppi'].iloc[0], mark=False)} \\\\")
    out.append("\\bottomrule\n\\end{tabular}\n\\end{table*}\n")
    write("tabA_oracle", "\n".join(out))
tabA_oracle()

def tabA_e12():
    """E12 (exploratory, semi-synthetic): mean estimand, the score replaced by a fixed monotone transform T(f). Reads results/e12_sim.csv and e12_scale.csv."""
    S = pd.read_csv(ROOT / "results/e12_sim.csv"); Sc = pd.read_csv(ROOT / "results/e12_scale.csv")
    S = S[S.estimand == "mean"]
    n, N = int(S.n.iloc[0]), int(S.N.iloc[0]); reps = sorted(S.reps.unique())
    TN = {"cube": "$f^3$", "logistic": "logistic", "logit": "logit"}
    def c(r, a):
        v, hi = r[f"{a}_coverage"], r[f"{a}_cov_hi"]
        s = f"{100*v:.1f}"
        return f"\\textbf{{{s}}}" if hi < 0.95 else s
    out = ["\\begin{table*}[t]\n\\caption{Semi-synthetic stress test of the mean and of quantiles (exploratory). The score $f$ of a supplied data set is replaced by a fixed monotone transform $T(f)$ chosen without looking at $Y$, so $E[Y\\mid f]$ is no longer near-affine; this handicaps PPI++, whose control is linear in the score, and says nothing about the supplied scores themselves. "
           f"$n={n}$, $N={N}$ ($\\kappa={N/(n+N):.2f}$), {', '.join(str(int(r)) for r in reps)} repetitions per row. \\emph{{Floor}}: floor / PPI++ width from the pool functionals (asymptotic). \\emph{{SD ratio}}: standard deviation of the CalPPI estimate over that of PPI++. \\emph{{Reported}}: ratio of mean reported widths. For quantiles the transform is rescaled to the mean and SD of $f$, the floor is the quantile floor of the transformed score at that level (the indicator control of PPI++ is a threshold on $T(f)$, so floor and PPI++ width both depend on $T$). Coverage in \\%, bold if the Wilson upper bound is below 95.}}",
           "\\label{tab:e12}\n\\centering\\small\\setlength{\\tabcolsep}{2.5pt}\n\\begin{tabular}{llrrrrrrr}\n\\toprule",
           "data set & $T$ & floor & SD ratio & \\multicolumn{2}{c}{reported width ratio} & \\multicolumn{3}{c}{coverage} \\\\\n\\cmidrule(lr){5-6}\\cmidrule(lr){7-9}\n & & & CalPPI/PPI++ & /PPI++ & /A$^\\ast$ & CalPPI & PPI++ & A$^\\ast$ \\\\\n\\midrule"]
    S = S.assign(o=S["transform"].map({"cube": 0, "logistic": 1, "logit": 2})).sort_values(["o", "dataset"])
    for r in S.itertuples(index=False):
        r = pd.Series(r._asdict())
        f = Sc[(Sc.dataset == r.dataset) & (Sc.estimand == "mean") & (Sc["transform"] == r["transform"]) & (abs(Sc.kappa - N / (n + N)) < 1e-6)]
        fl = f"{f.iloc[0].floor_over_ppipp:.3f}" if len(f) else "--"
        out.append(f"{dsn(r.dataset)} & {TN[r['transform']]} & {fl} & {r.realised_sd_ratio_calppi_over_ppipp:.3f} & {r.width_ratio_calppi_over_ppipp:.3f} & {r.width_ratio_calppi_over_astar:.3f} & {c(r,'calppi')} & {c(r,'ppipp')} & {c(r,'astar')} \\\\")
    Q = pd.read_csv(ROOT / "results/e12_sim.csv"); Q = Q[Q.estimand == "quantile"]
    if len(Q):
        nq, Nq = int(Q.n.iloc[0]), int(Q.N.iloc[0]); rq = sorted(Q.reps.unique())
        assert (nq, Nq) == (n, N), (nq, Nq)
        TQ = {"cube_s": "$f^3$, rescaled", "logistic_s": "logistic, rescaled"}
        out.append("\\midrule\n\\multicolumn{9}{l}{\\emph{Quantile level $q$} (%s repetitions per row; primary interval rule; SD ratio not computed)} \\\\" % ", ".join(str(int(r)) for r in rq))
        Q = Q.assign(o=Q["transform"].map({"cube_s": 0, "logistic_s": 1})).sort_values(["o", "dataset", "q"])
        for r in Q.itertuples(index=False):
            r = pd.Series(r._asdict())
            f = Sc[(Sc.dataset == r.dataset) & (Sc.estimand == "quantile") & (Sc["transform"] == r["transform"]) & np.isclose(Sc.q, r.q) & (abs(Sc.kappa - N / (n + N)) < 1e-6)]
            fl = f"{f.iloc[0].floor_over_ppipp:.3f}" if len(f) else "--"
            out.append(f"{dsn(r.dataset)}, $q{{=}}{r.q:g}$ & {TQ[r['transform']]} & {fl} & -- & {r.width_ratio_calppi_over_ppipp:.3f} & {r.width_ratio_calppi_over_astar:.3f} & {c(r,'calppi')} & {c(r,'ppipp')} & {c(r,'astar')} \\\\")
    out.append("\\bottomrule\n\\end{tabular}\n\\end{table*}\n")
    write("tabA_e12", "\n".join(out))
tabA_e12()
