"""Appendix table: which source of disagreement dominates, at 50, 100 and 200 background rows.

Reads variance_sources_bg_m (analysis): for German RF and ACSPublicCoverage GBDT, at 16d coalitions and at the library
default budget, the mean all-pairs top-1 agreement over instances of runs that differ in one source only (explainer
seed, background draw, retrained model), with analysis's 95% interval, for background_m = 50, 100, 200. The rows
"*_exact" (budget 0, exact attributions) and "retrain_total" are not shown; the budget is written as a multiple of d,
d being the 16d budget / 16 (checked to be an integer). Formatting only.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402

SOURCES = [("explainer", "explainer seed"), ("background", "background draw"), ("retrain", "retrained model")]


def main(results_dir, out):
    v, src = io.load(results_dir, "variance_sources_bg_m")
    v = v[v.source.isin([s for s, _ in SOURCES]) & (v.budget > 0)]
    ms = sorted(v.background_m.unique())
    lines = [r"{\setlength{\tabcolsep}{3pt}\begin{tabular}{@{}llccc@{}}", r"\toprule",
             r" & & \multicolumn{3}{c}{top-1 agreement [95\% interval] at $m$ background rows} \\",
             r"\cmidrule(lr){3-5}",
             r"Budget & Varied source & " + " & ".join(f"$m={m}$" for m in ms) + r" \\"]
    for (ds, model), g in v.groupby(["dataset", "model"], sort=False):
        b16 = int(g.budget.min()); bdef = int(g.budget.max())
        if b16 % 16:
            raise ValueError(f"{ds} {model}: smallest budget {b16} is not 16d")
        d = b16 // 16
        n = sorted(set(g.n_instances))
        if len(n) != 1:
            raise ValueError(f"{ds} {model}: several n_instances {n}")
        lines += [r"\midrule", r"\multicolumn{5}{@{}l}{\emph{" + f"{style.SHORT.get(ds, ds)} {model}, $d={d}$, {n[0]} instances" + r"}} \\"]
        for bud, blab in ((b16, "$16d$"), (bdef, "default")):
            for key, sname in SOURCES:
                cells = []
                for m in ms:
                    r = g[(g.budget == bud) & (g.source == key) & (g.background_m == m)]
                    if len(r) != 1:
                        raise ValueError(f"{ds} {model} {bud} {key} m={m}: {len(r)} rows")
                    r = r.iloc[0]
                    cells.append(f"{r.top1:.2f} [{r.top1_lo:.2f}, {r.top1_hi:.2f}]")
                lines.append(f"{blab if key == 'explainer' else ''} & {sname} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"TableI <- {src}; m={ms}; sources {[s for s, _ in SOURCES]}; budgets as delivered")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
