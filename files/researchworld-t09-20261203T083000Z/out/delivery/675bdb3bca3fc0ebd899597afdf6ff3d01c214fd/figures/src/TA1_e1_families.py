"""TA1 (E1): relative RMSE by graph family and outcome (gamma=1 unless marked; Bernoulli 0.5, n=2000, d=10; 5 graph instances x 60 replicates per cell)."""
from common import *

EST = ["dm", "ht0.75", "ht1.0", "reg_frac", "reg_cov", "reg_sel", "ridge", "refex", "oracle"]
c = pick(cells("E1"), design="bern_0.5", o_delta=0.0, **BASE_O)
c = c[c.o_shape != "dyn"]
specs = [(s, 1.0, SHAPE_LABEL[s]) for s in SHAPE_ORDER] + [("frac", 0.0, r"fraction, $\gamma{=}0$"), ("sat", 0.0, r"saturating, $\gamma{=}0$")]
L = [r"\begin{tabular}{llr" + "r" * len(EST) + "}", r"\toprule", "Family & Outcome & " + " & ".join(["reps"] + [SHORT[e] for e in EST]) + r" \\", r"\midrule"]
for gi, g in enumerate(["er", "ba", "ws", "sbm", "rgg"]):
    for k, (sh, gm, lab) in enumerate(specs):
        s = pick(c, graph=g, o_shape=sh, o_gamma=gm)
        v = []
        for e in EST:
            r = s[s.est == e]
            v.append("--" if not len(r) else f2(r.iloc[0].rrmse) + ("$^\\dagger$" if r.iloc[0].n_rep < 270 else ""))
        nrep = int(s[s.est == "dm"].iloc[0].n_rep)
        L.append((GRAPH_LABEL[g] if k == 0 else "") + f" & {lab} & {nrep} & " + " & ".join(v) + r" \\")
    if gi < 4:
        L.append(r"\midrule")
L += [r"\bottomrule", r"\end{tabular}"]
write_table("TA1_e1_families", L)
