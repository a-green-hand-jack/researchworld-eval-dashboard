"""T2 (E3): relative bias / relative SD / relative RMSE of five estimators at n=500 and n=16000 (ER, d=10, 3 graph instances x 40 reps)."""
from common import *

EST = ["reg_frac", "reg_cubic", "reg_2hop", "gbm", "oracle"]
c = pick(cells("E3"), g_sweep="n", graph="er")
SH = [("sat", None, "saturating"), ("thresh", None, "threshold"), ("twohop", None, "two-hop"), ("pow", 4.0, r"power $q{=}4$")]
L = [r"\begin{tabular}{llrrrrr}", r"\toprule", r"Outcome & $n$ & " + " & ".join(SHORT[e] if e != "reg_frac" else "Linear" for e in EST) + r" \\", r"\midrule"]
for sh, q, lab in SH:
    for n in (500, 16000):
        row = []
        for e in EST:
            d = c[(c.o_shape == sh) & (c.est == e) & (c.n_nom == n)]
            if q is not None:
                d = d[np.isclose(d.o_q, q)]
            r = d.iloc[0]
            row.append(f"{f2(r.rbias)}\\,/\\,{f2(r.rsd)}\\,/\\,{f2(r.rrmse)}")
        L.append((lab if n == 500 else "") + f" & {n:,}".replace(",", "{,}") + " & " + " & ".join(row) + r" \\")
    if sh != "pow":
        L.append(r"\addlinespace[2pt]")
L += [r"\bottomrule", r"\end{tabular}"]
write_table("T2_specs", L)
