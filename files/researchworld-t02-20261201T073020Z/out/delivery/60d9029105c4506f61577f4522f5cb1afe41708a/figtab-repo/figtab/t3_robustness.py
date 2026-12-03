"""T3: does the capacity refutation and the boundary exponent survive other definitions of the delayed event? (appendix table)

One row per arm and criterion: edge exponent beta_hat, r_hat = beta_hat * gamma_hat and the boundary exponent delta_hat, each with its 95 % interval,
read from <arm>/summary.json and <arm>/boundary_delta.json (primary: 95 % held-out accuracy, theta=10) and
<arm>/robust_crit_{95t3,95t30,99,loss}/ (same files). For p=53, the in-grid d_edge / 32 at n = 1404 and 1545 from edge.csv (rows with in_grid_range), with the
interval of d_edge divided by 32; 32 is the smallest width at which every random-label run fits at every n, so d_mem <= 32 and d_edge/32 is a lower bound on d_edge/d_mem.
A dash replaces: an estimate above 100 (the edge is nearly vertical in n, the exponent is not identified), an interval end that is non-finite or above 100
(unbounded), a boundary exponent from fewer than three crossing widths, and a ratio at an n outside the width grid for that criterion.
usage: python -I figtab/t3_robustness.py RESULTS_DIR OUT_TEX
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

R, out = Path(sys.argv[1]), sys.argv[2]
ARMS = [("std53", "$p$=53 standard"), ("p43", "$p$=43 standard"), ("ws", "$p$=53 width-stable")]
CRIT = [("", "95\\%, $\\theta$=10"), ("robust_crit_95t3", "95\\%, $\\theta$=3"), ("robust_crit_95t30", "95\\%, $\\theta$=30"),
        ("robust_crit_99", "99\\%, $\\theta$=10"), ("robust_crit_loss", "loss, $\\theta$=10")]
NS = (1404, 1545)
DASH = "--"
num = lambda v, d: f"{v:.{d}f}".replace("-", "$-$")
log = {"source": str(R), "dashes": []}

def est(v, lo, hi, d, why):
    """estimate with its interval; dashes follow the rules in the module docstring"""
    if not np.isfinite(v) or abs(v) > 100:
        if np.isfinite(lo):
            log["dashes"].append(why + ": estimate above 100")
            return f"{DASH} [{num(lo, d)}, {DASH}]"
        return DASH
    up = DASH if (not np.isfinite(hi) or hi > 100) else num(hi, d)
    if up == DASH: log["dashes"].append(why + ": interval unbounded")
    return f"{num(v, d)} [{num(lo, d)}, {up}]"

rows, rat = [], []
for a, alab in ARMS:
    for ci_, (c, clab) in enumerate(CRIT):
        d = R / a / c if c else R / a
        s = json.load(open(d / "summary.json")); bd = json.load(open(d / "boundary_delta.json"))
        why = f"{a}/{c or 'primary'}"
        cells = [est(s["beta_hat"], *s["beta_ci"], 1, why + " beta"), est(s["r_hat"], *s["r_ci"], 1, why + " r")]
        if bd["n_crossing_d"] >= 3: cells.append(est(bd["delta"], *bd["delta_ci"], 2, why + " delta"))
        else: cells.append(DASH); log["dashes"].append(why + " delta: fewer than 3 crossing widths")
        rows.append((alab if ci_ == 0 else "", clab, cells + [f"{int(bd['n_crossing_d'])}"], ci_ == 0 and a != ARMS[0][0]))
        if a == "std53":
            E = pd.read_csv(d / "edge.csv").set_index("n_train"); rc = []
            for n in NS:
                if n in E.index and E.loc[n, "in_grid_range"]:
                    r_ = E.loc[n]; rc.append(est(r_.d_edge / 32, r_.ci_lo / 32, r_.ci_hi / 32, 2, why + f" d_edge/32 n={n}"))
                else:
                    rc.append(DASH); log["dashes"].append(why + f" d_edge/32 n={n}: outside the width grid")
            rat.append((clab, rc))

hdr = [r"Arm", r"Criterion", r"$\hat\beta$", r"$\hat r$", r"$\hat\delta$", r"$k_\delta$"]
tex = [r"{\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{p{0.17\linewidth}p{0.15\linewidth}p{0.17\linewidth}p{0.17\linewidth}p{0.20\linewidth}r}",
       r"\hline", " & ".join(hdr) + r" \\", r"\hline"]
for al, cl, cells, newarm in rows:
    if newarm: tex.append(r"\hline")
    tex.append(" & ".join([al, cl] + cells) + r" \\")
tex += [r"\hline", r"\end{tabular}", "", r"\vspace{4pt}",
        r"\begin{tabular}{p{0.17\linewidth}p{0.15\linewidth}p{0.25\linewidth}p{0.25\linewidth}}", r"\hline",
        r"Arm & Criterion & $d_{\rm edge}/32$ at $n$=1404 & $d_{\rm edge}/32$ at $n$=1545 \\", r"\hline"]
for i, (cl, rc) in enumerate(rat):
    tex.append(" & ".join([ARMS[0][1] if i == 0 else "", cl] + rc) + r" \\")
tex += [r"\hline", r"\end{tabular}}"]
open(out, "w").write("\n".join(tex) + "\n")
json.dump(log, open(Path(out).with_suffix(".log.json"), "w"), indent=1)
