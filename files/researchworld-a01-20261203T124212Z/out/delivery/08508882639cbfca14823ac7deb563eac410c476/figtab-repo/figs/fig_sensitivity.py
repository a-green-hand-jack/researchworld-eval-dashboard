"""Figure 4 (E4/E6/E7): do the conclusions survive other ceilings and cost models, score noise, and realistic ceilings?
Usage: python3 fig_sensitivity.py EXP_DIR OUTDIR
(a,b) results/summary/paired_rules.csv: mean cost rank of each rule (1 = cheapest; common set of 30 targets, ties
      counted as in experiment-repo's file), over every (ceiling, cost model) configuration in which all 8 rules are defined.
      Dot = ceiling 100 with linear cost, bar = range over those configurations.
(c)   results/summary/noise_winner.csv: share of 100 binomial score redraws of HELM-MMLU in which the baseline winner of
      the rule stays first (Wilson 95% interval from the 100 draws).
(d)   results/summary/paired_rules.csv, OLB, linear cost: share of the 30 targets that can reach first place under each ceiling
      (100 points; best score observed on each task; `g99`/`gmax` = observed 99th-percentile / maximum fine-tune gain over base)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
exp, out = sys.argv[1:3]
style()
R8 = ["mean", "zmean", "geo", "median", "min", "borda", "wins", "condorcet"]
p = pd.read_csv(res(exp, "summary/paired_rules.csv"))
p["cap"] = p.cap.astype(str)
nw = pd.read_csv(res(exp, "summary/noise_winner.csv"))
fig, ax = plt.subplots(2, 2, figsize=(TEXTWIDTH, 4.2), gridspec_kw=dict(hspace=0.55, wspace=0.08))
meta = {"panels": {}}
HEAD = {ds: p[(p.dataset == ds) & (p.cap == "100") & (p.cost_model == "linear")].set_index("rule").mean_cost_rank.reindex(R8) for ds in ["helm", "olb"]}
order = list((HEAD["helm"] + HEAD["olb"]).sort_values().index)          # common row order: average headline rank over the two datasets
for col, ds in enumerate(["helm", "olb"]):
    a = ax[0, col]
    d = p[p.dataset == ds]
    d = d.assign(cfg=d.cap + "/" + d.cost_model)
    full = [c for c, g in d.groupby("cfg") if set(g.rule) >= set(R8)]
    W = d[d.cfg.isin(full)].pivot(index="rule", columns="cfg", values="mean_cost_rank").loc[R8]
    head = W["100/linear"]
    meta["panels"][ds] = {"configs": full, "headline_config": "100/linear", "n_targets": int(d.n_targets.iloc[0]),
                          "mean_cost_rank": W.loc[order].to_dict()}
    for i, r in enumerate(order):
        lo, hi = W.loc[r].min(), W.loc[r].max()
        a.plot([lo, hi], [i, i], color=COLOR[r], lw=5, alpha=0.45, solid_capstyle="butt")
        a.plot([head[r]], [i], marker=MARK[r], color=COLOR[r], mec=INK, mew=0.5, ms=5, ls="none", zorder=3)
    a.set_yticks(range(len(order))); a.set_yticklabels([NAME[r] for r in order]); a.set_ylim(len(order) - 0.5, -0.5)
    a.grid(axis="y", visible=False); a.set_xlim(0.5, 8.5); a.set_xticks(range(1, 9))
    a.set_xlabel("mean cost rank among 8 rules (1 = cheapest)")
    a.set_title(f"({'ab'[col]}) {DSNAME[ds]}: {len(full)} configurations", loc="left", x=0 if col else -0.5)
    if col: a.tick_params(labelleft=False)
# (c) noise
a = ax[1, 0]
nw = nw[nw.rule.isin(R8)].copy()
z = 1.96; n = nw.n_draws.values; ph = nw.p_same_winner.values
cen = (ph + z * z / (2 * n)) / (1 + z * z / n); hw = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / (1 + z * z / n)
nw["lo"], nw["hi"] = cen - hw, cen + hw
nw = nw.sort_values("p_same_winner", ascending=False).reset_index(drop=True)
for i, row in nw.iterrows():
    r = row.rule
    a.plot([row.lo, row.hi], [i, i], color=COLOR[r], lw=5, alpha=0.45, solid_capstyle="butt")
    a.plot([row.p_same_winner], [i], marker=MARK[r], color=COLOR[r], mec=INK, mew=0.5, ms=5, ls="none", zorder=3)
a.set_yticks(range(len(nw))); a.set_yticklabels([NAME[r] for r in nw.rule]); a.set_ylim(len(nw) - 0.5, -0.5)
a.grid(axis="y", visible=False); a.set_xlim(0, 1); a.set_xlabel("share of 100 noisy HELM-MMLU redraws\nin which the baseline winner stays first")
a.set_title("(c) noise (HELM-MMLU)", loc="left", x=-0.5)
meta["panels"]["noise"] = nw[["rule", "p_same_winner", "lo", "hi", "n_draws", "n_distinct_winners"]].to_dict("list")
# (d) realistic ceilings on OLB
a = ax[1, 1]
d = p[(p.dataset == "olb") & (p.cost_model == "linear")]
capstyle = {"100": ("o", "ceiling 100", 5.0), "best": ("s", "best observed", 4.2), "gmax": ("^", "max fine-tune gain", 4.2), "g99": ("D", "99th-pct fine-tune gain", 4.0)}
ordr = list(d[d.cap == "g99"].set_index("rule").feasible_frac.reindex(R8).sort_values().index)
meta["panels"]["feasible_olb"] = {}
for i, r in enumerate(ordr):
    for cp, (mk, lab, ms) in capstyle.items():
        v = d[(d.cap == cp) & (d.rule == r)].feasible_frac.iloc[0]
        a.plot([v], [i], marker=mk, ms=ms, color="white" if cp == "100" else INK2, mec=INK, mew=0.7, ls="none", label=lab if i == 0 else None, zorder=3 if cp != "100" else 4)
        meta["panels"]["feasible_olb"].setdefault(r, {})[cp] = v
a.set_yticks(range(len(ordr))); a.set_yticklabels([NAME[r] for r in ordr]); a.set_ylim(len(ordr) - 0.5, -0.5)
a.set_xlim(0.55, 1.03); a.grid(axis="y", visible=True); a.yaxis.set_label_position("right")
a.set_xlabel("share of 30 targets that can reach first place"); a.set_title("(d) realistic ceilings (Open LLM Leaderboard)", loc="left", x=-0.5)
a.legend(loc="lower left", frameon=False, fontsize=MIN_PT, handletextpad=0.2, borderaxespad=0.1, labelspacing=0.3)
save(fig, out, "fig_sensitivity", {**meta, **provenance(exp, ["summary/paired_rules.csv", "summary/noise_winner.csv"])})
