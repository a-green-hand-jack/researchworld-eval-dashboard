"""T1 (E1): relative RMSE by outcome shape, median over the 5 graph families (min-max below), plus the no-interference rows."""
import numpy as np
from common import *

EST = ["dm", "ht0.75", "ht1.0", "reg_frac", "reg_cov", "reg_sel", "ridge", "refex", "oracle"]
c = load_cells = cells("E1")
c = pick(c, design="bern_0.5", o_delta=0.0, **BASE_O)
c = c[c.o_shape != "dyn"]
rows = []
short = set()   # (estimator, number of families entering the median) where fewer than 5 do
lines = [r"\begin{tabular}{l" + "r" * len(EST) + "}", r"\toprule",
         "Outcome & " + " & ".join(SHORT[e] for e in EST) + r" \\", r"\midrule"]
specs = [(s, 1.0, SHAPE_LABEL[s]) for s in SHAPE_ORDER] + [("frac", 0.0, r"fraction, $\gamma=0$"), ("sat", 0.0, r"saturating, $\gamma=0$")]
MINREP = 0.9 * 300      # a family enters a median only if >=90% of its 300 replicates have a defined estimate
for k, (sh, gm, lab) in enumerate(specs):
    if k == len(SHAPE_ORDER):
        lines.append(r"\midrule")
    s = pick(c, o_shape=sh, o_gamma=gm)
    cellv = []
    for e in EST:
        x = s[(s.est == e) & (s.n_rep >= MINREP)]
        if len(x) == 0:
            cellv.append("--"); continue
        v = x.rrmse.to_numpy()
        best = ""
        cellv.append(rf"\shortstack{{{np.median(v):.2f}\\[-1pt]{{\scriptsize {v.min():.2f}--{v.max():.2f}" + "}}")
        if len(x) < 5:
            short.add((e, len(x)))
    lines.append(lab + " & " + " & ".join(cellv) + r" \\")
# every shortfall is one estimator with the same count: flag it in the header (a dagger, not a superscript number)
assert len(short) == 1, short
(e_short, k_short), = short
lines[2] = lines[2].replace(SHORT[e_short], SHORT[e_short] + r"$^\dagger$")
print(f"T1: {SHORT[e_short]} entries are over {k_short} of 5 families")
lines += [r"\bottomrule", r"\end{tabular}"]
write_table("T1_accuracy", lines)
