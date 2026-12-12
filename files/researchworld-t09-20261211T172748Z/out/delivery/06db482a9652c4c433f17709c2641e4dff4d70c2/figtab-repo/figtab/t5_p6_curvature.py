r"""Appendix Table A5 (C10, P6): the curvature estimate behind the B2 bound against the true curvature, confirmatory block.
M-hat = largest |d^2 tau/d f^2| of a global cubic polynomial in f fitted per own-treatment arm (`mhat3`, the larger arm), mean over cells at noise level 0.5;
true = sup |g''| of the treatment response over the observed exposure range, defined for the mechanisms that are a function of the exposure fraction alone ((a), (f): 0).
Source: `p6/p6_confirmatory_mhat_diagnostics.csv` (columns M_hat_at_noise, true_sup_g2); 27 cells per (mechanism, d) ((g): 33).
Usage: t5_p6_curvature.py RESULTS_DIR OUT_DIR
"""
import argparse
import pathlib

import numpy as np
import pandas as pd

import common

ap = argparse.ArgumentParser()
ap.add_argument("data"); ap.add_argument("out")
a = ap.parse_args()
P = pathlib.Path(a.data) / "p6"
_, meta = common.load(a.data, "cells")
o = common.out_dir(meta, a.out)
d = pd.read_csv(P / "p6_confirmatory_mhat_diagnostics.csv")
MN = dict(zip("abcdefgh", ["(a) linear", "(b) count", "(c) saturating", "(d) threshold", "(e) multi-hop", "(f) interaction",
                           "(g) convex$^*$", "(h) sigmoid$^*$"]))
D = [5, 20, 80]
g = lambda x: "--" if not np.isfinite(x) else (f"{x:.0f}" if x >= 10 else f"{x:.1f}")
tex = [r"{\setlength{\tabcolsep}{3.5pt}\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
       r"& \multicolumn{3}{c}{estimated $\hat M$, $d=$} & \multicolumn{3}{c}{true $\sup|g''|$, $d=$} \\", r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}",
       r"& 5 & 20 & 80 & 5 & 20 & 80 \\", r"\midrule"]
out = []
for m in "abcdefgh":
    t = d[d.mechanism == m].set_index("d_nom").loc[D]
    tex.append(f"{MN[m]} & " + " & ".join(g(x) for x in t.M_hat_at_noise) + " & " + " & ".join(g(x) for x in t.true_sup_g2) + r" \\")
    for dd, r in t.iterrows():
        out.append(dict(mechanism=m, d=dd, cells=int(r.cells), M_hat_at_noise=r.M_hat_at_noise, M_hat_noise_free=r.M_hat_sigma0, true_sup_g2=r.true_sup_g2))
tex += [r"\bottomrule", r"\end{tabular}}"]
(o / "t5_p6_curvature.tex").write_text("\n".join(tex) + "\n")
pd.DataFrame(out).to_csv(o / "t5_p6_curvature.csv", index=False)
print("rows:", len(out))
