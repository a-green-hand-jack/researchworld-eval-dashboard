"""Table 3 (claim C5, appendix): within-run diagnostics, one row per diagnostic.

Reads diagnostics_summary (E4; level pooled_budgets; German on its test half, other datasets held out
from the logistic fit). Each entry is the median [min, max] over the dataset x model cells present
(ACSIncome, ACSPublicCoverage, German x RF, GBDT, MLP) of analysis's per-cell value. The per-cell
intervals stay in diagnostics_summary; no pooled interval is formed here.
Columns: AUROC for top-1 and for the top-3 set; precision (top-1) of the flagged runs when the abstention cut is
the dev quantile of the score (10%, 20%, 30% of runs); the base rate is the reference.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io  # noqa: E402

ROWS = [("always_trust", "always trust"), ("budget_only", "budget only"), ("margin", "margin"),
        ("gap", "gap"), ("z_cl", "$z$ closed form"), ("z_boot", "$z$ bootstrap"), ("logistic", "logistic")]
ORACLE = [("oracle_gap", "exact gap"), ("oracle_err", "$-|$run gap $-$ exact$|$"), ("oracle_z", "exact gap / run SD")]
COLS = [("top1", "auroc", "AUROC top-1"), ("top3", "auroc", "AUROC top-3"),
        ("top1", "precision@dev_quantile_0.1", "prec., q=0.1"),
        ("top1", "precision@dev_quantile_0.2", "prec., q=0.2"),
        ("top1", "precision@dev_quantile_0.3", "prec., q=0.3")]


def main(results_dir, out):
    ds, src = io.load(results_dir, "diagnostics_summary")
    ok = ((ds.dataset == "German") & (ds.split == "test")) | ((ds.dataset != "German") & (ds.split == "held-out dataset test"))
    ds = ds[(ds.level == "pooled_budgets") & ok]
    lines = [r"{\setlength{\tabcolsep}{2.4pt}\begin{tabular}{@{}l" + "r" * len(COLS) + r"r@{}}", r"\toprule",
             "Diagnostic & " + " & ".join(c[2] for c in COLS) + r" & cells \\", r"\midrule"]
    def row(dg, lab):
        cells = []
        for conc, met, _ in COLS:
            v = ds[(ds.diagnostic == dg) & (ds.conclusion == conc) & (ds.metric == met)].value
            cells.append("--" if v.empty else f"{v.median():.2f} [{v.min():.2f}--{v.max():.2f}]")
        sub = ds[(ds.diagnostic == dg) & (ds.conclusion == "top1") & (ds.metric == "auroc")]
        return f"{lab} & " + " & ".join(cells) + f" & {sub.groupby(['dataset', 'model']).ngroups} \\\\"

    for dg, lab in ROWS:
        lines.append(row(dg, lab))
    if ds.diagnostic.isin([o[0] for o in ORACLE]).any():
        lines.append(r"\midrule")
        lines.append(r"\multicolumn{7}{@{}l}{\emph{oracles (use the exact reference; not available to a deployed run)}} \\")
        for dg, lab in ORACLE:
            lines.append(row(dg, lab))
    base = ds[(ds.conclusion == "top1") & (ds.metric == "auroc") & (ds.diagnostic == "z_cl")].base_rate
    lines += [r"\midrule", r"base rate & \multicolumn{2}{l}{top-1: "
              + f"{base.median():.2f} [{base.min():.2f}, {base.max():.2f}]" + r"} & & & & \\",
              r"\bottomrule", r"\end{tabular}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"Table3 <- {src}; medians [min, max] over {ds.groupby(['dataset', 'model']).ngroups} cells; pooled budgets")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
