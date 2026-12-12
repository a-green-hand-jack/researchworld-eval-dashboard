"""T3 (E7): relative RMSE on the real graphs (one graph instance each, 100 replicates), Bernoulli(0.5) [T3_real] and cluster design [TA2_real_cluster]."""
from common import *

EST = ["dm", "ht0.75", "reg_frac", "reg_cov", "reg_sel", "ridge", "refex", "oracle"]
c = pick(cells("E7"), o_delta=0.0, **BASE_O)
OUT = [("frac", 1.0, "fraction"), ("sat", 1.0, "saturating"), ("pow3", 1.0, "cubic"), ("twohop", 1.0, "two-hop"), ("frac", 0.0, r"fraction, $\gamma{=}0$")]
def table(design, name):
    L = [r"\begin{tabular}{llr" + "r" * len(EST) + "}", r"\toprule", "Graph & Outcome & $n$ & " + " & ".join(SHORT[e] for e in EST) + r" \\", r"\midrule"]
    for gi, (gk, nm) in enumerate([("stanford3", "Stanford3"), ("egofb", "ego-Facebook")]):
        for k, (sh, gm, lab) in enumerate(OUT):
            s = pick(c, graph=gk, o_shape=sh, o_gamma=gm, o_delta=0.0, design=design)
            vals = []
            for e in EST:
                r = s[s.est == e]
                vals.append(f2(r.iloc[0].rrmse) if len(r) and r.iloc[0].n_rep >= 90 else "--")
            n = int(s.n_actual.iloc[0]); dm = s.dmean.iloc[0]
            L.append((nm if k == 0 else "") + f" & {lab} & " + (f"{n:,}".replace(",", "{,}") if k == 0 else "") + " & " + " & ".join(vals) + r" \\")
        if gi == 0:
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}"]
    write_table(name, L)
table("bern_0.5", "T3_real"); table("clus_0.5_1.0", "TA2_real_cluster")
