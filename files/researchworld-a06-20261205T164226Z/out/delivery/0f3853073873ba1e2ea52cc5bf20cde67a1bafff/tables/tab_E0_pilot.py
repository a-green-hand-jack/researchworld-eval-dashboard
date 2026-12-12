"""(E0, appendix): design gate of the config pools: spread of accuracy over the configs of a pool against the noise of one config's accuracy.
Source: results/pilot_descriptives.csv (pilot, first items of the fixed permutation) or results/matrix_descriptives.csv (full response matrix; same columns).
usage: tab_E0_pilot.py [pilot|matrix] (default: the full matrix when results/matrix_descriptives.csv exists). One row per pool; `tokens_per_s` is not printed (empty in the delivered pilot file)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tab_common import *

WHICH = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("pilot", "matrix") else ("matrix" if os.path.exists(path("matrix_descriptives.csv")) else "pilot")
FILE = f"{'pilot' if WHICH == 'pilot' else 'matrix'}_descriptives.csv"
LABEL = {"A": "A (grid)", "A_demo1": "A + demo 1", "A_demo2": "A + demo 2", "B": "B (LLM)", "C": "C (all)"}


def main():
    d = read(FILE)
    lines = [SCALE_NOTE % ("tab_E0_pilot", FILE),
             "\\setlength{\\tabcolsep}{4pt}\n\\begin{tabular}{@{}lrrrrrrrr@{}}\n\\toprule\n",
             header("pool", "configs", "items", "mean acc.|(\\%)", "SD over|configs (pts)", "noise SD|(pts)", "true spread|(pts)", "split-half|$r$", "$K_{\\mathrm{eff}}$") + "\\midrule\n"]
    for _, r in d.iterrows():
        lines.append(f"{LABEL.get(r.pool, r.pool)} & {int(r.n_configs)} & {int(r.n_items)} & {f(100 * r.mean_acc, 1)} & {f(pts(r.sd_acc), 2)} & "
                     f"{f(pts(r.sd_noise), 2)} & {f(pts(r.sd_true_est), 2)} & {f(r.split_half_r, 2)} & {f(r.K_eff, 1)} \\\\\n")
    lines.append("\\bottomrule\n\\end{tabular}\n")
    rows = d[["src_row", "pool", "n_configs", "n_items", "mean_acc", "sd_acc", "sd_noise", "sd_true_est", "split_half_r", "K_eff"]].assign(src_file=FILE)
    write_table("tab_E0_pilot", "".join(lines), rows, [FILE])


if __name__ == "__main__":
    main()
