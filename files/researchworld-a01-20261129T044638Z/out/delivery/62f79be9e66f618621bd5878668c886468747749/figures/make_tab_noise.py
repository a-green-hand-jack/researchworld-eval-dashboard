"""Appendix table tab_noise (secondary claim C9): scores treated as independent draws around the observed values (binomial SE on HELM, the reported standard error on OLB-40).
(a) probability that a model is first in resampled draws: official leader, runner-up, third; (b) the depth of a confident first place under the mean: median depth over the
29 targets when first place must hold by c standard errors over every rival, as a ratio to c = 0, with 95% CI, and the relative increase per unit c.
Inputs: summary/e6_summary.csv, e6_margin_by_c.csv."""
import pandas as pd
from tabutil import *

s = pd.read_csv(f"{SUM}/e6_summary.csv").set_index("board"); m = pd.read_csv(f"{SUM}/e6_margin_by_c.csv")
HEAD = ["Board & leader first & runner-up & third & models with $P>5\\%$ \\\\"]
body = []
for b in ("helm", "olb_sub"):
    y = s.loc[b]; body.append(f"{BN[b]} & {num(y.leader_p_first)} & {num(y.runner_up_p_first)} & {num(y.third_p_first)} & {int(y.n_models_p_gt_5pct)} \\\\")
write("tab_noise_pfirst", HEAD, body, "lcccc")
cs = sorted(m.c.unique()); HEAD = [f"Board & " + " & ".join(f"$c={int(c)}$" if c == int(c) else f"$c={c}$" for c in cs) + " & per unit $c$ \\\\"]
body = []
for b in ("helm", "olb_sub"):
    x = m[m.board == b].set_index("c"); cells = []
    for c in cs:
        y = x.loc[c]
        cells.append("1" if c == 0 else ci(y.ratio_to_c0_med, y.ratio_lo, y.ratio_hi, lambda v: num(v, 2)))
    y = x.loc[cs[-1]]
    body.append(f"{BN[b]} & " + " & ".join(cells) + f" & {num(y.rel_increase_per_unit_c_med * 100, 0)}\\% \\\\")
write("tab_noise_margin", HEAD, body, "l" + "c" * (len(cs) + 1), tabcolsep=2.5)
