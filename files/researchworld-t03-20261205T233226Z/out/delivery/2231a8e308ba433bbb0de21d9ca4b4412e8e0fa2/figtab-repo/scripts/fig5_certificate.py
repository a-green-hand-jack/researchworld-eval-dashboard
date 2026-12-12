"""Fig 5: does the in-run certificate tell when a single run's top-1 is wrong? (E6, H5), one estimator (--est, default ks).

Target of every scorer: this run's top-1 equals the exact top-1 (results/README.md, cert_*). Scorers are fitted on the other
datasets (scheme LODO, primary); every scorer uses in-run information only. `certificate_raw_z` is the certificate as planned,
`certificate_log1p_z` the post hoc variant (chosen after the Pima and ACS held-out results were seen: hollow symbols, dashed lines).
(a) reliability diagram on the held-out dataset `--heldout` (default german) in the range where the base rate of y lies in
[0.1, 0.9] (`range` = pooled_restricted_base_0.1_0.9 of results/cert_reliability_bins.csv; bins of predicted probability, mean predicted vs
observed, Wilson 95% interval); the budgets of that range are those of results/cert_auc_ece.csv within_budget rows whose base rate lies in that interval.
(b) escalation (results/cert_escalation.csv, mode `fresh`, rule: a run whose certificate probability is below theta is replaced by a fresh run at 4x the
budget): one dot per (budget, theta) with 0 < share escalated < 1; x = total evaluations per run in units of the budget m, y = `diff_fine` = reliability of escalating minus
reliability of uniform runs at the same total, the uniform reliability read from the fine grid (steps of 2^(1/4), experiment-repo fine_grid.py) by interpolation in log2(budget) between
the two neighbouring fine points; the bar spans the difference against the lower and against the upper neighbouring point (`diff_fine_vs_low/high`). Counts printed in (b):
wins (interval of `diff_fine` and of both neighbouring-point differences above 0) / losses (all below 0) (undetermined: point-estimate signs of the two neighbouring-point differences differ);
they are recomputed from the file and asserted equal to results/numbers.json (`cert.escalation.LODO.<est>.<scorer>.fine.n_win/n_loss/n_undetermined`).
usage: fig5_certificate.py RESULTS_DIR OUT.pdf [--est ks] [--heldout german]
"""
import argparse, json, os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest

ap = argparse.ArgumentParser()
ap.add_argument("results"); ap.add_argument("out")
ap.add_argument("--est", default="ks"); ap.add_argument("--heldout", default="german")
a = ap.parse_args()
f = lambda n: os.path.join(a.results, n)
auc = pd.read_csv(f("cert_auc_ece.csv")); bins = pd.read_csv(f("cert_reliability_bins.csv"))
esc = pd.read_csv(f("cert_escalation.csv")); nums = json.load(open(f("numbers.json")))
sl = pd.read_csv(f("setting_level.csv"))
budgets = {d: sorted(sl[(sl.dataset == d) & (sl.estimator == fs.EST_CODE[a.est])].budget.unique()) for d in fs.DATASETS}

# scorer styles: certificate as planned (blue, filled), post hoc (blue, hollow, dashed), Gaussian z (green), margin (grey)
ST = {"certificate_raw_z": dict(color="#0072B2", ls="-", marker="o", mfc="#0072B2", label="certificate, as planned (raw $z$)"),
      "certificate_log1p_z": dict(color="#0072B2", ls="--", marker="o", mfc="white", label="certificate, post hoc (log(1+$z$))"),
      "gaussian_z": dict(color="#009E73", ls="-.", marker="s", mfc="#009E73", label="Gaussian $z$ score"),
      "margin_only": dict(color="#777777", ls=":", marker="^", mfc="#777777", label="model margin only"),
      "budget_only": dict(color="#D55E00", ls=(0, (1, 1)), marker="v", mfc="#D55E00", label="budget only")}
PANEL_A = ["certificate_raw_z", "certificate_log1p_z", "gaussian_z", "margin_only", "budget_only"]
fs.apply()
W = fs.VENUE["text_width_in"]
H = 2.95
fig = plt.figure(figsize=(W, H))
# (a)
ax = fig.add_axes([0.105, 0.33, 0.35, 0.50])
RRNG = "pooled_restricted_base_0.1_0.9"
sel = (auc.estimator == a.est) & (auc.scheme == "LODO") & (auc.heldout == a.heldout)
r0 = auc[sel & (auc.range == RRNG) & (auc.scorer == "certificate_raw_z")]
if r0.empty:   # no budget of this estimator has a base rate in [0.1, 0.9] on the held-out dataset
    ax.text(0.5, 0.5, "no budget with\nbase rate in [0.1, 0.9]", ha="center", va="center", transform=ax.transAxes, fontsize=8)
    ax.set_xticks([]); ax.set_yticks([]); ax.set_title("(a) reliability diagram", fontsize=8, loc="left")
else:
    hb = auc[sel & (auc.range == "within_budget") & auc.base_rate.between(0.1, 0.9)].b_idx.astype(int).unique()
    assert len(hb) == r0.n_budgets.iloc[0], (hb, r0.n_budgets.iloc[0])
    br = r0.base_rate.iloc[0]
    b = bins[(bins.estimator == a.est) & (bins.scheme == "LODO") & (bins.heldout == a.heldout) & (bins.range == RRNG)]
    ax.plot([0, 1], [0, 1], color=fs.INK, lw=0.6)
    for sc in PANEL_A:
        st = ST[sc]
        x = b[b.scorer == sc].sort_values("mean_pred")
        if x.empty: continue
        ax.errorbar(x.mean_pred, x.mean_obs, yerr=[x.mean_obs - x.obs_lo, x.obs_hi - x.mean_obs], color=st["color"], ls=st["ls"], marker=st["marker"],
                    mfc=st["mfc"], ms=3.6, lw=1.0, capsize=1.2, elinewidth=0.7)
    ax.scatter([br], [br], marker="x", s=22, color="black", zorder=5, lw=1.0)
    ax.set_xlim(0.2, 1.0); ax.set_ylim(0.2, 1.0)
    ax.text(0.97, 0.05, f"base rate {br:.2f}", transform=ax.transAxes, ha="right", va="bottom", fontsize=7)
    ax.set_xlabel("predicted probability, top-1 right", labelpad=1); ax.set_ylabel("observed share right", labelpad=1)
    bl = [budgets[a.heldout][i] for i in sorted(hb)]
    dn = f"$m$ = {bl[0]}" if len(bl) == 1 else f"$m$ = {bl[0]}$-${bl[-1]} ({len(bl)})"
    ax.set_title(f"(a) {fs.DATASET_LABEL[a.heldout].split(' ')[0]} held out, {dn}", fontsize=8, loc="left", x=-0.2)
# (b) escalation
ax = fig.add_axes([0.655, 0.33, 0.335, 0.50])
e = esc[(esc.estimator == a.est) & (esc.scheme == "LODO") & (esc["mode"] == "fresh") & (esc.frac_escalated > 0) & (esc.frac_escalated < 1)]
rng = np.random.default_rng(1)
for sc, st in [("certificate_raw_z", ST["certificate_raw_z"]), ("certificate_log1p_z", ST["certificate_log1p_z"]), ("gaussian_z", ST["gaussian_z"])]:
    x = e[e.scorer == sc]
    lo = np.minimum(x.diff_fine_vs_low, x.diff_fine_vs_high); hi = np.maximum(x.diff_fine_vs_low, x.diff_fine_vs_high)
    dx = {"certificate_raw_z": -0.012, "certificate_log1p_z": 0.0, "gaussian_z": 0.012}[sc]
    xx = x.total_over_m * np.exp(dx * 10)
    ax.vlines(xx, lo, hi, color=st["color"], lw=0.6, alpha=0.6)
    ax.scatter(xx, x["diff_fine"], s=11, marker=st["marker"], facecolors=st["mfc"], edgecolors=st["color"], linewidths=0.8, zorder=3)
    k = f"cert.escalation.LODO.{a.est}.{sc}.fine"
    win = ((x.diff_fine_lo > 0) & (x.diff_fine_vs_low_lo > 0) & (x.diff_fine_vs_high_lo > 0)).sum()
    loss = ((x.diff_fine_hi < 0) & (x.diff_fine_vs_low_hi < 0) & (x.diff_fine_vs_high_hi < 0)).sum()
    und = (np.sign(x.diff_fine_vs_low) != np.sign(x.diff_fine_vs_high)).sum()
    got = tuple(int(v) for v in (win, loss, und))
    want = tuple(int(nums[f"{k}.{q}"]["value"]) for q in ("n_win", "n_loss", "n_undetermined"))
    assert got == want, (sc, got, want)
    mx, mn = (float(nums[f"{k}.{q}"]["value"]) for q in ("max_diff", "min_diff"))
    assert abs(mx - x.diff_fine.max()) < 1e-9 and abs(mn - x.diff_fine.min()) < 1e-9, (sc, mx, mn)
    st["cnt"] = f"{got[0]}/{got[1]} ({got[2]})  {mx:+.3f}/{mn:+.3f}".replace("-", "\u2212")
    s0 = x[x.b_idx == 0]
    ax.scatter(s0.total_over_m * np.exp(dx * 10), s0["diff_fine"], s=34, facecolors="none", edgecolors="black", linewidths=0.5, zorder=2)
ax.axhline(0, color=fs.INK, lw=0.7); ax.set_ylim(-0.17, 0.014)
ax.set_xscale("log"); ax.set_xticks([1, 2, 3, 4]); ax.set_xticklabels(["1", "2", "3", "4"]); ax.minorticks_off()
ax.set_xlabel("total evaluations per run ($\\times\\,m$)", labelpad=1)
ax.set_ylabel("escalate $-$ uniform\n(reliability)", labelpad=1)
ax.set_title("(b) escalate to a fresh $4m$ run vs uniform", fontsize=8, loc="left", x=-0.28)
txt = "wins/losses (undet.)  max gain/loss\n(ringed: smallest budget)\n" + "\n".join(f"{n_}: {ST[s]['cnt']}" for n_, s in
                                                    [("planned", "certificate_raw_z"), ("post hoc", "certificate_log1p_z"), ("Gauss. $z$", "gaussian_z")])
ax.text(0.98, 0.04, txt, transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color="#333333", bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
h = [Line2D([], [], color=ST[sc]["color"], ls=ST[sc]["ls"], marker=ST[sc]["marker"], mfc=ST[sc]["mfc"], ms=3.6, label=ST[sc]["label"]) for sc in PANEL_A]
h += [Line2D([], [], color="black", ls="", marker="x", ms=4, label="constant score = base rate (a)")]
fig.legend(handles=h, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.0), handlelength=2.2, columnspacing=1.0, handletextpad=0.4, fontsize=7.5)
manifest.check_min_font(fig, fs.VENUE["min_font_pt"])
fig.savefig(a.out)
manifest.record(a.out, "scripts/fig5_certificate.py", [f(n) for n in ["cert_auc_ece.csv", "cert_reliability_bins.csv", "cert_escalation.csv", "numbers.json", "setting_level.csv"]])
print("wrote", a.out)
