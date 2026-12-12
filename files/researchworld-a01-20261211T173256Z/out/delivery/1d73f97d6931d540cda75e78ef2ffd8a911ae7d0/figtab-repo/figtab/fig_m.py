"""Paper slot fig_m (claims C4, C6-granularity; test R4): the effect of the number of tasks m, the paper's headline experiment.
(a) HELM, random subsets of m subjects (same 79 models; 30 draws per m): median breadth fraction k*/m per rule at B = 1 sigma.
(b) The same data as the ratio rule / mean (median over target and draw; bands: cluster-bootstrap CI of analysis/e2_helm_ratio_by_m.csv),
    and, on the two narrow panels, the Open LLM Leaderboard at m = 6 and m = 37 against the flat mean and the official hierarchical mean.
(c) Value of granularity on the Open LLM Leaderboard: points needed with boosts bundled per benchmark divided by points needed with free per-sub-task boosts.
Inputs: analysis/e2_helm_summary.csv, e2_helm_R4.csv, e2_olb_R4.csv, e2_olb_granularity.csv. Usage: fig_m.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
import style; from style import *
from data import *

out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
A = lambda f: os.path.join("analysis", f)
summ = rd(res, A("e2_helm_summary.csv")); r4 = rd(res, A("e2_helm_R4.csv")); r4 = r4[r4.x == "m"]; olb = rd(res, A("e2_olb_R4.csv")); gr = rd(res, A("e2_olb_granularity.csv"))
ci_path = os.path.join(res, A("e2_helm_ratio_by_m.csv")); ci = pd.read_csv(ci_path) if os.path.exists(ci_path) else None
BS = 1.0; SHOW = ["median", "plurality", "min", "borda"]
fig = plt.figure(figsize=(FULL, 2.4), layout="constrained")
gs = fig.add_gridspec(1, 5, width_ratios=[1, 1, 0.5, 0.5, 1.05])
a, b, c1, c2, g = [fig.add_subplot(gs[0, i]) for i in range(5)]
for r in ["mean"] + SHOW:
    s = summ[(summ.rule == r) & np.isclose(summ.Bsig, BS)].sort_values("m"); a.plot(s.m, s.kf_med, **sty(r, markersize=3.0))
a.set_xscale("log"); a.set_ylim(0, 1); a.set_ylabel(r"breadth fraction $k$*$/m$ (median)"); a.set_title(r"HELM, $B{=}1\sigma$", fontsize=FS)
b.axhline(1, color="0.4", lw=0.7)
for r in SHOW:
    row = r4[(r4.rule == r) & np.isclose(r4.Bsig, BS)]
    rb = json.loads(row.ratio_by_m.iloc[0]); m = np.array(sorted(map(int, rb))); y = np.array([rb[str(k)] for k in m]); b.plot(m, y, **sty(r, markersize=3.0))
    if ci is not None:
        cc = ci[(ci.rule == r) & np.isclose(ci.Bsig, BS)].sort_values("m"); b.fill_between(cc.m, cc.lo, cc.hi, color=RULES[r][1], alpha=0.15, lw=0)
b.set_yscale("log"); b.set_ylim(0.07, 6); b.set_yticks([0.1, 0.3, 1, 3]); b.set_yticklabels(["0.1", "0.3", "1", "3"]); b.set_ylabel("breadth, rule / mean (median)"); b.set_title(r"HELM, ratio to the mean", fontsize=FS)
for ax in (a, b): ax.set_xscale("log"); ax.minorticks_off(); ax.set_xticks([6, 10, 20, 57]); ax.set_xticklabels(["6", "10", "20", "57"]); ax.set_xlabel(r"tasks on the board, $m$")
for ax, var, ttl in [(c1, "flat", "OLLB, flat mean"), (c2, "hier", "OLLB, official")]:
    ax.axhline(1, color="0.4", lw=0.7)
    for r in SHOW:
        row = olb[(olb.rule == r) & (olb.mean_variant == var) & np.isclose(olb.Bsig, BS)]
        if row.empty: continue
        x = row.iloc[0]; ys = np.array([x.ratio_m6, x.ratio_m37]); lo = np.array([x.ratio_m6_lo, x.ratio_m37_lo]); hi = np.array([x.ratio_m6_hi, x.ratio_m37_hi])
        ax.plot([6, 37], ys, **sty(r, markersize=3.0)); ax.vlines([6, 37], lo, hi, color=RULES[r][1], lw=0.8)
    ax.set_xscale("log"); ax.minorticks_off(); ax.set_xticks([6, 37]); ax.set_xticklabels(["6", "37"]); ax.set_xlim(4.5, 50)
    ax.set_yscale("log"); ax.set_ylim(0.07, 6); ax.set_yticks([0.1, 0.3, 1, 3]); ax.set_yticklabels([]); ax.set_title(ttl, fontsize=FS); ax.set_xlabel(r"$m$")
# (c) granularity: factor by which per-benchmark (bundled) boosts cost more points than free per-sub-task boosts
g.axhline(1, color="0.4", lw=0.7)
for r in ["median", "borda", "plurality", "min"]:
    s = gr[gr.rule == r].sort_values("Bsig")
    if s.empty: continue
    f, lo, hi = np.exp(-s.mean_log_free_over_bundled), np.exp(-s.hi), np.exp(-s.lo)      # bundled / free
    if len(s) > 1: g.fill_between(s.Bsig, lo, hi, color=RULES[r][1], alpha=0.15, lw=0)
    g.errorbar(s.Bsig, f, yerr=[f - lo, hi - f], capsize=1.5, elinewidth=0.8, **sty(r, markersize=3.0))
g.set_xscale("log"); g.set_yscale("log"); g.minorticks_off(); g.set_xticks([0.25, 0.5, 1, 2]); g.set_xticklabels(["0.25", "0.5", "1", "2"]); g.set_ylim(0.8, 30)
g.set_yticks([1, 3, 10, 30]); g.set_yticklabels(["1", "3", "10", "30"]); g.set_xlabel(r"boost budget, $B$ ($\sigma$)"); g.set_ylabel("points: bundled / free"); g.set_title("OLLB, value of granularity", fontsize=FS)
for ax, s in zip([a, b, g], ["(a)", "(b)", "(c)"]): panel_label(ax, s, dx=-0.02)
h = [plt.Line2D([], [], **sty(r)) for r in ["mean"] + SHOW]
fig.legend(h, [rl(r) for r in ["mean"] + SHOW], loc="outside lower center", ncol=5, handlelength=2.2, columnspacing=1.6)
save(fig, os.path.join(out, "fig_m.pdf"))
json.dump({"B_sigma": BS, "bands_on_b": ci is not None, **provenance(res)}, open(os.path.join(out, "fig_m.json"), "w"), indent=1)
