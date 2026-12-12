"""Width dependence by arm and the width-stable comparison (prereg v2b C9, C10), from analysis/claims_v2b.py's claims_v2b.json.

left    C9: slope of ln(time) on ln d with a fixed effect per n, per arm: t_train99 (circles), t_val95 of non-delayed runs (squares),
        t_val95 cell KM medians (diamonds); 95 % CI; 0 = no dependence on width
middle  C10a: slope of t_train99 on ln d in the width-stable (ws) and the standard arm on the identical cells, and their paired
        difference, with the frozen "removed" bound |s_std|/2 as dotted lines
right   C10b: mean paired difference of P(delayed) (ws minus standard) over cells where D is not saturated, with the frozen
        "unchanged" band [-0.10, 0.10]
Arms with no data are not drawn and are listed in the log.
With a third argument, claims_v2c.json (prereg v2c), the middle and right panels read it instead: C10a with the v2c label set
(removed / persists / reversed / partly removed), and C10b on both cell sets (the v2b cells and the extended ws grid).
usage: python -I figtab/f_slopes.py CLAIMS_V2B_JSON OUT_PDF [CLAIMS_V2C_JSON]
"""
import json, sys, textwrap
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).parent))
import style

res = json.load(open(sys.argv[1])); out = sys.argv[2]
v2c = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else None
w = style.apply()
fig, ax = plt.subplots(1, 3, figsize=(w, 2.9), gridspec_kw=dict(wspace=0.75, width_ratios=[1.5, 1, 1.15]))
ARMS = [("std53", "standard $p$=53\nexploratory"), ("std_ws_cells", "standard, ws cells\nconfirmatory"), ("ws", "width-stable\nconfirmatory"), ("p43", "standard $p$=43\nconfirmatory")]
STATS = [("C9a_s_t_train99", "o", r"$t_{\rm train99}$", "#0072B2"), ("C9b_s_t_val95_nonD", "s", r"$t_{\rm val95}$, not delayed", "#D55E00"),
         ("C9b_s_t_val95_cellKM", "D", r"$t_{\rm val95}$, cell KM", "#009E73")]
log = {"source": [sys.argv[1]] + sys.argv[3:], "not_drawn": []}
a = ax[0]
arms = [(k, lab) for k, lab in ARMS if isinstance(res.get(k), dict)]
log["not_drawn"] = [k for k, _ in ARMS if not isinstance(res.get(k), dict)]
for yi, (k, lab) in enumerate(arms):
    for j, (sk, mk, sl, c) in enumerate(STATS):
        r = res[k][sk]; y = yi + (j - 1) * 0.22
        if np.isfinite(r["est"]) and np.isfinite(r["ci"][0]):
            a.errorbar(r["est"], y, xerr=[[r["est"] - r["ci"][0]], [r["ci"][1] - r["est"]]], fmt=mk, color=c, ms=3.5, lw=0.8, capsize=1.2, label=sl if yi == 0 else None)
a.axvline(0, color="0.4", lw=0.6, ls=":")
a.set_yticks(range(len(arms))); a.set_yticklabels([lab for _, lab in arms]); a.invert_yaxis()
a.set_xlabel("slope of $\\ln t$\non $\\ln d$"); LEG = dict(loc="lower left", frameon=False, ncol=2, bbox_to_anchor=(0.02, -0.02), handlelength=1.2, columnspacing=1)
if v2c is not None:
    V, X = v2c.get("ws_vs_std_v2b_cells"), v2c.get("ws_vs_std_extended_cells")
    T = V["t_train99"] if isinstance(V, dict) else None
    c10 = {"C10a": dict(s_ws=T["s_ws"], s_ws_ci=T["s_ws_ci"], s_std=T["s_std"], s_std_ci=T["s_std_ci"], diff_ci=T["diff_ci"], verdict=T["C10a_verdict"])} if T else None
    bs = [(lab, Z["C10b"]) for lab, Z in (("v2b", V), ("ext.", X)) if isinstance(Z, dict)]
else:
    c10 = res.get("C10"); bs = [("", c10["C10b"])] if c10 else []
b = ax[1]
if c10:
    A = c10["C10a"]
    for yi, (est, ci_, lab) in enumerate([(A["s_ws"], A["s_ws_ci"], "ws"), (A["s_std"], A["s_std_ci"], "standard"), (A["s_ws"] - A["s_std"], A["diff_ci"], "ws $-$ std")]):
        b.errorbar(est, yi, xerr=[[est - ci_[0]], [ci_[1] - est]], fmt="o" if yi < 2 else "s", color="k", mfc="k" if yi < 2 else "w", ms=3.5, lw=0.8, capsize=1.2)
    for s_ in (-abs(A["s_std"]) / 2, abs(A["s_std"]) / 2):
        b.axvline(s_, color="0.5", lw=0.6, ls="--")
    b.axvline(0, color="0.4", lw=0.6, ls=":")
    b.set_yticks(range(3)); b.set_yticklabels(["ws", "standard", "ws $-$ std"]); b.invert_yaxis()
    b.set_xlabel("slope of $\\ln t_{\\rm train99}$\non $\\ln d$"); b.set_title("C10a:\n" + "\n".join(textwrap.wrap(A["verdict"], 22)), fontsize=7)
    c = ax[2]
    for k, (lab, B) in enumerate(bs):
        c.errorbar(k, B["mean_dP"], yerr=[[B["mean_dP"] - B["ci"][0]], [B["ci"][1] - B["mean_dP"]]], fmt="o", color="k", ms=3.5, lw=0.8, capsize=1.5)
    c.set_xticks(range(len(bs))); c.set_xticklabels([f"{lab}\n{B['n_unsaturated_cells']}/{B['n_cells']}" for lab, B in bs], fontsize=7)
    c.axhspan(-0.10, 0.10, color="0.85", lw=0); c.axhline(0, color="0.4", lw=0.6, ls=":")
    c.set_xlim(-0.7, len(bs) - 0.3); c.set_ylabel(r"mean $P_{\rm ws}-P_{\rm std}$ (delayed)")
    c.set_title("C10b\n" + "\n".join(f"{lab}: {B['verdict']}" for lab, B in bs), fontsize=7)
else:
    log["not_drawn"] += ["C10"]
    for A_ in (b, ax[2]): A_.axis("off")
h_, l_ = a.get_legend_handles_labels()
if v2c is not None and ax[2].axison:
    from matplotlib.patches import Patch
    h_.append(Patch(color="0.85")); l_.append("frozen 'unchanged' band (C10b)")
fig.legend(h_, l_, **LEG)
fig.subplots_adjust(left=0.21, right=0.99, bottom=0.42, top=0.76)
fig.savefig(out)
json.dump(log, open(Path(out).with_suffix(".log.json"), "w"), indent=1)
