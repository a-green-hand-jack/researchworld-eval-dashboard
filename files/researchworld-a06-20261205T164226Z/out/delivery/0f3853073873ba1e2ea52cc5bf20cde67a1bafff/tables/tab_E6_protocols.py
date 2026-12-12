"""(E6, claim C4): bias, RMSE, coverage of the nominal 90 % interval, width and questions used, per reporting protocol at one
representative (n, K), random search, real pool C. Source: results/cells_real.csv. Two kinds are listed in separate blocks (never ranked together)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tab_common import *

ARM, ALPHA, N, K = "real", 0.10, 200, 32
FILE = f"cells_{ARM}.csv"
ORDER = ["naive", "bonferroni", "maxt", "akm_cond", "akm_hybrid", "eb", "ladder", "holdout", "crossfit"]
BLOCK = {"post": "post-processing of one trace", "redesign": "changes what is searched"}


def main(POOL="C"):
    name = "tab_E6_protocols" + ("" if POOL == "C" else "_" + POOL)
    df = read(FILE)
    d = df[(df.pool == POOL) & np.isclose(df.alpha, ALPHA) & (df.search_proc == "random") & (df.n == N) & (df.K == K)]
    d = d.set_index("protocol").loc[[p for p in ORDER if p in set(d.protocol)]].reset_index()
    lines = [SCALE_NOTE % (name, FILE),
             "\\setlength{\\tabcolsep}{4pt}\n\\begin{tabular}{@{}lrrrrr@{}}\n\\toprule\n",
             header("protocol", "questions|to select", "bias|(pts)", "RMSE|(pts)", "coverage|(\\%)", "width|(pts)")]
    for kind in ["post", "redesign"]:
        g = d[d.kind == kind]
        if g.empty:
            continue
        lines.append(f"\\midrule\n\\multicolumn{{6}}{{@{{}}l}}{{\\emph{{{BLOCK[kind]}}}}} \\\\\n")
        for _, r in g.iterrows():
            cov = "--" if pd.isna(r.coverage2) else f"{f(100 * r.coverage2, 1)} [{f(100 * r.cov2_lo, 1)}, {f(100 * r.cov2_hi, 1)}]"   # Ladder: point estimate only
            lines.append(f"{PROTO_LABEL[r.protocol]} & {int(r.n_search_used)} & {f(pts(r.bias), 2)} & {f(pts(r.rmse), 2)} & "
                         f"{cov} & {f(pts(r.width_mean), 1)} \\\\\n")
    lines.append("\\bottomrule\n\\end{tabular}\n")
    rows = d[["src_row", "pool", "protocol", "kind", "n", "K", "n_search_used", "bias", "rmse", "coverage2", "cov2_lo", "cov2_hi", "width_mean"]].assign(src_file=FILE)
    write_table(name, "".join(lines), rows, [FILE])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "C")
