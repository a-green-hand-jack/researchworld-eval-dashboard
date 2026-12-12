"""Table 1 (main text, pooled) and Table A1 (appendix, per benchmark): primary analysis, strongest-10% hold-out.
Reads bootstrap_summary.csv and rank_metrics_summary.csv; writes LaTeX tabular fragments (booktabs)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import common

data_dir, out_dir = sys.argv[1], sys.argv[2]
b = common.read(data_dir, "bootstrap_summary.csv")
REG = "R1 top-10%"
SHORT = {  # display name in b -> short name (stratified + isotonic rows are identical to unsmoothed: omitted)
    "Difference est. (raw source accuracy)": "Difference est. (source accuracy)",
    "Regression (source solve rate)": "Regression (solve rate)",
    "Regression (solve rate + frontier solve rate)": "Regression (solve rate + frontier)",
    "Regression (5 source PCs)": "Regression (5 source PCs)",
    "Post-stratified (solve rate)": "Post-stratified (solve rate)",
    "Post-stratified + isotonic": "Post-stratified + isotonic",
    "Stratified design (solve rate)": "Stratified design (solve rate)",
    "Stratified design (frontier solve rate)": "Stratified design (frontier)",
    "Anchor points": "Anchor points",
    "IRT (random items)": "IRT (random items)",
    "IRT + residual correction": "IRT + residual correction",
    "Anchors + IRT": "Anchors + IRT",
}
VERD = {"relevant gain": "gain", "not resolved": "unres.", "no gain of 5% or more": "none"}
# families fixed in advance; the matched pair (IRT with / without residual correction) heads each family
CORRECTED = ["IRT + residual correction", "Difference est. (raw source accuracy)", "Regression (source solve rate)",
             "Regression (solve rate + frontier solve rate)", "Regression (5 source PCs)", "Post-stratified (solve rate)",
             "Post-stratified + isotonic", "Stratified design (solve rate)", "Stratified design (frontier solve rate)"]
PREDICTION_ONLY = ["IRT (random items)", "Anchor points", "Anchors + IRT"]
ORDER = CORRECTED + PREDICTION_ONLY
assert set(ORDER) == set(SHORT)
MATCHED = {"IRT + residual correction", "IRT (random items)"}
d = b[(b.regime == REG) & b.n.isin([50, 100])]


def cell_ratio(r):
    return f"{r.ratio_to_random:.2f} [{r.ratio_ci_lo:.2f}, {r.ratio_ci_hi:.2f}]"


def block(bench):
    """Rows of the table: lists of 7 cells, or ('rule', title) for a family header."""
    rows = []
    dd = d[d.benchmark == bench]
    ref = dd[dd.method == "Random sample mean"]  # the reference's own MAE and CI (released as a row since data-v0.2)
    cells = []
    for n in (50, 100):
        r = ref[ref.n == n].iloc[0]
        cells += [f"{r.mae:.2f}", r"\multicolumn{2}{c}{(MAE CI [" + f"{r.mae_ci_lo:.2f}, {r.mae_ci_hi:.2f}" + "])}"]
    rows.append(["Random sample mean"] + cells)
    for title, fam in (("Corrected", CORRECTED), ("Prediction-only", PREDICTION_ONLY)):
        rows.append(("rule", title))
        for m in fam:
            c = []
            for n in (50, 100):
                r = dd[(dd.method == m) & (dd.n == n)].iloc[0]
                c += [f"{r.mae:.2f}", cell_ratio(r), VERD[r["verdict_margin_0.95"]]]
            rows.append([SHORT[m] + (r"$^\dagger$" if m in MATCHED else "")] + c)
    return rows


def mdr_rows(bench):
    """Minimal detectable ratio (80% power) per n: range over the rows of each family (the CI width differs by row)."""
    dd = d[d.benchmark == bench]
    out = []
    for label, fam in (("corrected", CORRECTED), ("prediction-only", PREDICTION_ONLY)):
        cells = []
        for n in (50, 100):
            v = dd[dd.method.isin(fam) & (dd.n == n)]["min_detectable_r_80pct_power"]
            cells.append(r"\multicolumn{3}{c}{" + f"{v.min():.2f}--{v.max():.2f}" + "}")
        out.append([f"Min. detect. ratio$^\\ddagger$, {label}"] + cells)
    return out


HEAD = (r"{\footnotesize\setlength{\tabcolsep}{3pt}" "\n" r"\begin{tabular}{@{}l" + "rcc@{\hspace{8pt}}" + "rcc" + r"@{}}" "\n" r"\toprule" "\n"
        r" & \multicolumn{3}{c}{$n=50$} & \multicolumn{3}{c}{$n=100$} \\" "\n"
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}" "\n"
        r"Method & MAE & Ratio [95\% CI] & Verdict & MAE & Ratio [95\% CI] & Verdict \\" "\n" r"\midrule" "\n")


def render(r, top=False):
    if isinstance(r, tuple):
        return r"\multicolumn{7}{@{}l}{\textit{" + r[1] + r"}} \\" + "\n"
    return " & ".join(r) + r" \\" + "\n"


def tex(rows, footer=None):
    s = HEAD
    for i, r in enumerate(rows):
        s += render(r)
        if i == 0: s += r"\midrule" + "\n"
    if footer: s += r"\midrule" + "\n" + "".join(render(f) for f in footer)
    return s + r"\bottomrule" "\n" r"\end{tabular}}" "\n"


os.makedirs(out_dir, exist_ok=True)
# Table 1: pooled; rule lines between method families
rows = block(common.POOLED)
open(os.path.join(out_dir, "table1_primary.tex"), "w").write(tex(rows, footer=mdr_rows(common.POOLED)))
common.write_provenance(os.path.join(out_dir, "table1_primary.tex"), data_dir, ["bootstrap_summary.csv"],
    subset="Strongest-10% hold-out (R1 top-10%), 7 Open LLM matrices pooled with equal weight per benchmark, non-degenerate test models, 100 subset draws",
    script="src/tables_primary.py",
    note="Footer = range of min_detectable_r_80pct_power over the rows of each family (corrected / prediction-only), per n. Random-mean row = the released Random sample mean row (MAE and its organisation x draw bootstrap CI). Stratified+isotonic rows omitted (identical to unsmoothed, MANIFEST).")

# Table A1: one block per benchmark
benches = [x for x in d.benchmark.unique() if not x.startswith("pooled")]
s = HEAD
for i, bn in enumerate(benches):
    nm = int(d[(d.benchmark == bn) & (d.n == 50)].n_test_models.iloc[0])
    name = bn.replace("_", r"\_")
    s += r"\multicolumn{7}{@{}l}{\textit{" + name + f"}} ({nm} test models)}} \\\\\n"
    for r in block(bn):
        s += render(r)
    s += r"\midrule" "\n" if i < len(benches) - 1 else ""
s += r"\bottomrule" "\n" r"\end{tabular}}" "\n"
open(os.path.join(out_dir, "tableA1_per_benchmark.tex"), "w").write(s)
common.write_provenance(os.path.join(out_dir, "tableA1_per_benchmark.tex"), data_dir, ["bootstrap_summary.csv"],
    subset="As Table 1 but per benchmark", script="src/tables_primary.py")
