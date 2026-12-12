"""Appendix table: pass share of the shipped Kernel SHAP default (A_K) on the non-tied, tied and all instances.

Reads tied_stratum (analysis): per cell (the eight d >= 12 cells, where the default samples), conclusion (top-1, top-3)
and stratum (non_tied@0.05, tied@0.05, all): number of instances, pass share and exact 95% Clopper-Pearson interval.
The strata are analysis's; nothing is recomputed. "--" where a stratum has no instance. Formatting only.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402

STRATA = [("non_tied@0.05", "non-tied"), ("tied@0.05", "tied"), ("all", "all")]


def main(results_dir, out):
    ts, src = io.load(results_dir, "tied_stratum")
    ts = ts[(ts.arm == "A_K") & ts.is_default_budget & ~ts.enumerates_exactly].copy()
    ts["mi"] = ts.model.map(style.MODEL_ORDER.index)
    lines = [r"{\setlength{\tabcolsep}{2.5pt}\begin{tabular}{@{}llrcrcrc@{}}", r"\toprule",
             r" & & \multicolumn{2}{c}{non-tied} & \multicolumn{2}{c}{tied} & \multicolumn{2}{c}{all instances} \\",
             r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(lr){7-8}",
             r"Dataset & Model & $n$ & pass share [95\% CI] & $n$ & pass share [95\% CI] & $n$ & pass share [95\% CI] \\"]
    rows = 0
    for conc, name in (("top1", "Top-1 equal in all run pairs"), ("top3", "Top-3 Jaccard $\\ge 0.8$ in all run pairs")):
        lines += [r"\midrule", r"\multicolumn{8}{@{}l}{\emph{" + name + r"}} \\"]
        for (d, ds, mi, m), g in ts[ts.conclusion == conc].groupby(["d", "dataset", "mi", "model"]):
            cells = []
            for key, _ in STRATA:
                r = g[g.stratum == key]
                if len(r) == 0 or int(r.n_instances.iloc[0]) == 0:
                    cells += ["0", "--"]
                else:
                    r = r.iloc[0]
                    cells += [str(int(r.n_instances)), f"{r.pass_share:.2f} [{r.ci_lo:.2f}, {r.ci_hi:.2f}]"]
            lines.append(f"{style.SHORT.get(ds, ds)} & {m} & " + " & ".join(cells) + r" \\")
            rows += 1
    lines += [r"\bottomrule", r"\end{tabular}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"TableG <- {src}; rows={rows}; A_K default, d>=12; strata at tau=0.05 as delivered")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
