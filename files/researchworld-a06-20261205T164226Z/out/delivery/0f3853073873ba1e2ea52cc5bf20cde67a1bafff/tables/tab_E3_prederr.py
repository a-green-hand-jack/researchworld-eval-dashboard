"""(E3, Table 1): error of the gap predictions from the search trace, mean absolute error over cells (points) with a bootstrap interval over cells, and
the paired difference to the K_eff law. Source: results/pred_err_<arm>.csv. One block per search procedure (the analysis role's `subset` values `proc=random`, `proc=adaptive`); successive halving is not
shown because its trace predictors equal the iid law by construction (results/MANIFEST.md). Within a block the rows are the cells where the Tibshirani-Tibshirani
prediction exists (`matched_with_tt` = True); the table checks that these are all the cells of the block, so every predictor is scored on the same cells.
usage: tab_E3_prederr.py [real|synth]."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tab_common import *

BLOCKS = [("proc=random", "random search"), ("proc=adaptive", "adaptive proposal")]
LABEL = {"iid": "iid Gaussian extreme value", "keff": "$K_{\\mathrm{eff}}$ law", "keff_lopo": "$K_{\\mathrm{eff}}$ law, one fitted multiplier",
         "kspread": "$K$ and spread", "tt": "Tibshirani--Tibshirani"}
ORDER = ["iid", "kspread", "keff", "keff_lopo", "tt"]


def main(ARM=None):
    ARM = ARM or (sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("real", "synth") else "real")
    FILE = f"pred_err_{ARM}.csv"
    df = read(FILE); df["pname"] = df.predictor.str.replace("^pred_", "", regex=True)
    lines = [SCALE_NOTE % ("tab_E3_prederr", FILE), "\\setlength{\\tabcolsep}{4pt}\n\\begin{tabular}{@{}lrrrr@{}}\n\\toprule\n",
             header("predictor", "cells", "MAE (pts)", "MAE $-$ MAE$_{K_{\\mathrm{eff}}}$|(pts)", "$K_{\\mathrm{eff}}$|closer")]
    used = []
    for sub, title in BLOCKS:
        d = df[df.subset == sub]
        g, allc = d[d.matched_with_tt], d[~d.matched_with_tt]
        if g.empty:
            continue
        assert g.cells.max() == allc.cells.max(), f"{sub}: Tibshirani-Tibshirani prediction does not exist on every cell"
        lines.append(f"\\midrule\n\\multicolumn{{5}}{{@{{}}l}}{{\\emph{{{title}}}}} \\\\\n")
        for p in ORDER:
            r = g[g.pname == p]
            if r.empty:
                continue
            r = r.iloc[0]; used.append(r)
            diff = "--" if p in ("keff",) or pd.isna(r.mae_minus_keff) else f"{f(pts(r.mae_minus_keff), 2)} [{f(pts(r.diff_lo), 2)}, {f(pts(r.diff_hi), 2)}]"
            win = "--" if pd.isna(r.keff_wins_share) else f(100 * r.keff_wins_share, 0) + "\\%"
            lines.append(f"{LABEL[p]} & {int(r.cells)} & {f(pts(r.mae), 2)} [{f(pts(r.mae_lo), 2)}, {f(pts(r.mae_hi), 2)}] & {diff} & {win} \\\\\n")
    lines.append("\\bottomrule\n\\end{tabular}\n")
    rows = pd.DataFrame(used)[["src_row", "subset", "matched_with_tt", "predictor", "cells", "mae", "mae_lo", "mae_hi", "mae_minus_keff", "diff_lo", "diff_hi", "keff_wins_share"]].assign(src_file=FILE)
    write_table("tab_E3_prederr" + ("" if ARM == "real" else "_synth"), "".join(lines), rows, [FILE])


if __name__ == "__main__":
    main()
