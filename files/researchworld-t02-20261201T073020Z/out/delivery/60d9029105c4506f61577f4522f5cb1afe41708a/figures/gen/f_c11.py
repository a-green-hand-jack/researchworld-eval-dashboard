"""Does the data-side boundary move with weight decay and learning rate at one width? (prereg v2c C11a, C11b), from analysis/claims_v2c.py's claims_v2c.json.

row 1   weight decay wd (C11a), row 2 learning rate lr (C11b); one width, p=53, standard parametrization
left    n_hi (the largest train size at which D occurs, interpolated crossing of P(D)=0.5) against the knob, log-log, 95 % CI; dashed
        line = the frozen prediction through the base level (wd: slope -1/a_64, lr: slope 0)
right   mechanism slopes of ln t on ln(knob) with a fixed effect per n, for t_train99 and t_val95, with the frozen prediction as a cross
A level whose crossing is not bracketed has no n_hi (the grid censors the boundary): it is not drawn, and the log names it.
With --bounds C11_TIME_EXPONENTS_FINE_JSON (experiment-repo analysis/c11_time_exponents.py --fine), the t_train99 mark of the right panels is not the CI of the
frozen claim: the 20-step evaluation grid quantizes that time. Primary (black): the slope of the 2-step rerun of the 40 d=64 cells (seeds 3000-3005), bar = interval of
its bounds with seed resampling (2-step quantization plus seeds). Second (grey, lower): the 20-step grid reading of the stored runs: slope at the recorded steps (open
circle) and its bounds over every placement of the true crossing in the 20 steps before the recorded one. The t_val95 bar stays the 95 % CI of the frozen claim.
usage: python -I figtab/f_c11.py CLAIMS_V2C_JSON OUT_PDF [--d 64] [--bounds C11_TIME_EXPONENTS_FINE_JSON]
"""
import json, sys, textwrap
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).parent))
import style

args = sys.argv[1:]
d = int(args[args.index("--d") + 1]) if "--d" in args else 64
res = json.load(open(args[0])); out = args[1]
bnd = json.load(open(args[args.index("--bounds") + 1])) if "--bounds" in args else None
w = style.apply()
ROWS = [("c11_wd", "wd", "weight decay wd", {"t_train99": 0.0, "t_val95": -1.0}), ("c11_lr", "lr", "learning rate lr", {"t_train99": -1.0, "t_val95": -1.0})]
rows = [r for r in ROWS if isinstance(res.get(r[0]), dict) and "slope_n_hi" in res[r[0]]]
log = {"source": [args[0]] + ([args[args.index("--bounds") + 1]] if bnd else []), "d_model": d, "t_train99_bar": "2-step rerun: slope with the interval of its bounds incl. seeds (black); 20-step grid: bounds over placements (grey)" if bnd else "95% CI at the grid values", "not_drawn": [r[0] for r in ROWS if r not in rows], "levels_without_n_hi": {}}
if not rows: sys.exit("no C11 result in " + args[0])
fig, ax = plt.subplots(len(rows), 2, figsize=(w, 1.9 * len(rows) + 0.5 + (0.3 if bnd else 0)), squeeze=False, gridspec_kw=dict(width_ratios=[1.35, 1], wspace=0.55, hspace=0.95))
for i, (key, knob, lab, pm) in enumerate(rows):
    R = res[key]; a, b = ax[i]
    lv = sorted((float(k.split("@")[1]), k) for k in R if k.startswith("n_hi@"))
    xs, ys, lo, hi = [], [], [], []
    for x, k in lv:
        r = R[k]
        if np.isfinite(r["est"]):
            xs.append(x); ys.append(r["est"]); lo.append(r["est"] - r["ci"][0] if np.isfinite(r["ci"][0]) else 0); hi.append(r["ci"][1] - r["est"] if np.isfinite(r["ci"][1]) else 0)
        else:
            log["levels_without_n_hi"].setdefault(key, []).append(x)
    a.errorbar(xs, ys, yerr=[lo, hi], fmt="o", color="k", ms=3.5, lw=0.8, capsize=1.5)
    base = {"wd": 1.0, "lr": 3e-3}[knob]; pred = R.get("predicted_slope_n_hi")
    if pred is not None and np.isfinite(pred) and base in xs:
        y0 = ys[xs.index(base)]; xx = np.array([min(x for x, _ in lv), max(x for x, _ in lv)])
        a.plot(xx, y0 * (xx / base) ** pred, "--", color="#D55E00", lw=0.9)
    a.set_xscale("log"); a.set_yscale("log"); a.set_xticks([x for x, _ in lv]); a.set_xticklabels([f"{x:g}" for x, _ in lv])
    a.minorticks_off(); a.set_xlabel(lab); a.set_ylabel(r"$n_{\rm hi}$ at $d$=%d" % d)
    s = R["slope_n_hi"]
    fm = lambda v: f"{v:+.2f}".replace("-", "\u2212")
    verdict = R["verdict"].replace("n_hi", r"$n_{\rm hi}$")
    a.set_title(f"C11{'ab'[i]} (confirmatory): slope {fm(s['est'])} [{fm(s['ci'][0])}, {fm(s['ci'][1])}]\n" + "\n".join(textwrap.wrap(verdict, 40)), fontsize=7, loc="left")
    top = max(y + h for y, h in zip(ys, hi)); bot = min(y - l for y, l in zip(ys, lo))
    tk = [t for t in np.arange(100 * np.floor(bot / 100), top + 100, 100) if bot * 0.97 <= t <= top * 1.03]
    a.set_yticks(tk); a.set_yticklabels([f"{t:.0f}" for t in tk]); a.set_ylim(bot * 0.93, top * 1.07)
    for j, (nm, mk) in enumerate([("t_train99", "o"), ("t_val95", "s")]):
        r = R["mech_" + nm]
        if bnd and nm == "t_train99":
            B, F = bnd[knob]["m_fit"], bnd[knob]["m_fit_fine"]
            assert abs(B["est"] - r["est"]) < 1e-9, "bounds file and claims_v2c disagree on the grid-value slope"
            yf, yg = j - 0.17, j + 0.17
            b.plot(F["ci_of_bounds"], [yf, yf], color="k", lw=0.8, solid_capstyle="butt")
            for v in F["ci_of_bounds"]: b.plot([v, v], [yf - 0.09, yf + 0.09], color="k", lw=0.8)
            b.plot(F["est"], yf, "o", color="k", ms=3.5, zorder=3)
            b.plot(B["bounds"], [yg, yg], color="0.6", lw=2.6, solid_capstyle="butt"); b.plot(B["est"], yg, "o", color="w", mec="0.35", ms=3.2, mew=0.8, zorder=3)
            log.setdefault("t_train99", {})[knob] = dict(fine_point=F["est"], fine_interval_of_bounds=F["ci_of_bounds"], grid20_point=B["est"], grid20_bounds=B["bounds"])
        elif np.isfinite(r["est"]) and np.isfinite(r["ci"][0]):
            b.errorbar(r["est"], j, xerr=[[r["est"] - r["ci"][0]], [r["ci"][1] - r["est"]]], fmt=mk, color="k", ms=3.5, lw=0.8, capsize=1.5)
        b.plot(pm[nm], j, "x", color="#D55E00", ms=5, mew=1.2)
    b.axvline(0, color="0.4", lw=0.6, ls=":"); b.set_yticks([0, 1]); b.set_yticklabels([r"$t_{\rm train99}$", r"$t_{\rm val95}$"]); b.set_ylim(1.75, -0.75)
    b.set_xlabel(f"slope of $\\ln t$ on $\\ln$ {knob}")
from matplotlib.lines import Line2D
H = [Line2D([], [], marker="o", color="k", lw=0.8, ms=3.5), Line2D([], [], color="#D55E00", ls="--", lw=0.9, marker="x", ms=5, mew=1.2)]
L = ["measured, 95% CI", "frozen prediction"]
if bnd:
    H.append(Line2D([], [], marker="o", color="k", lw=0.8, ms=3.5)); L.append(r"$t_{\rm train99}$, 2-step rerun, interval incl. seeds")
    H.append(Line2D([], [], marker="o", mfc="w", mec="0.35", color="0.6", lw=2.6, ms=3.2)); L.append(r"$t_{\rm train99}$, 20-step grid, bounds")
fig.legend(H, L, loc="lower center", ncol=2, frameon=False, fontsize=7, bbox_to_anchor=(0.5, -0.01), columnspacing=1.2, handlelength=1.8)
fig.subplots_adjust(left=0.1, right=0.99, bottom=(0.2 if len(rows) == 1 else 0.14) + (0.05 if bnd else 0), top=0.8 if len(rows) == 1 else 0.9)
fig.savefig(out)
json.dump(log, open(Path(out).with_suffix(".log.json"), "w"), indent=1)
