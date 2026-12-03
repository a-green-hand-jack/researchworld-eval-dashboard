"""F1 (compact): the Nanda-style reference (C0), weight decay 1 vs 0, one panel each, from the delivered raw trajectories.

Train (solid) and held-out (dashed) accuracy against the training step, one line per seed; the step of train 99 % (t_train99) and
of held-out 95 % (t_val95) is marked per run on the curve it belongs to. Step 0 is not drawn (log axis). Runs of wd=1 stop shortly after
generalizing, so their curves end there; wd=0 runs the whole budget.
usage: python -I figtab/f1_c0.py C0_DIR OUT_PDF      (C0_DIR holds c0_runs.csv and raw/*.npz, as delivered in paper-repo results/c0)
"""
import json, sys, glob
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).parent))
import style

src, out = Path(sys.argv[1]), sys.argv[2]
runs = pd.read_csv(src / "c0_runs.csv")
w = style.apply()
fig, ax = plt.subplots(1, 2, figsize=(w, 2.1), sharey=True, gridspec_kw=dict(wspace=0.08))
cols = ["#0072B2", "#D55E00", "#009E73"]
log = {"source": str(src), "runs": []}
for a, wd in zip(ax, (1.0, 0.0)):
    sub = runs[runs.wd == wd].sort_values("seed")
    for i, (_, r) in enumerate(sub.iterrows()):
        z = np.load(src / "raw" / (r.run_id.split("/")[1] + ".npz"), allow_pickle=True)
        s = int(r.seed); st = z[f"s{s}_step"]; m = st > 0
        c = cols[i]
        a.plot(st[m], z[f"s{s}_train_acc"][m], color=c, lw=0.9)
        a.plot(st[m], z[f"s{s}_val_acc"][m], color=c, lw=0.9, ls="--")
        a.plot(r.t_train99, 0.99, "o", color=c, ms=3.5, mfc="w", mew=0.9, clip_on=False)
        if np.isfinite(r.t_val95):
            a.plot(r.t_val95, 0.95, "s", color=c, ms=3.5, mfc="w", mew=0.9)
        log["runs"].append(dict(run_id=r.run_id, seed=s, wd=wd, t_train99=float(r.t_train99), t_val95=None if not np.isfinite(r.t_val95) else float(r.t_val95), ended_step=int(r.ended_step)))
    a.set_xscale("log"); a.set_xlim(15, 25000); a.set_ylim(-0.02, 1.03)
    a.set_title(f"weight decay {wd:g}  ({len(sub)} seeds)", fontsize=7)
    a.set_xlabel("training step")
ax[0].set_ylabel("accuracy")
h = [plt.Line2D([], [], color="k", lw=0.9), plt.Line2D([], [], color="k", lw=0.9, ls="--"),
     plt.Line2D([], [], color="k", marker="o", mfc="w", ls="", ms=3.5), plt.Line2D([], [], color="k", marker="s", mfc="w", ls="", ms=3.5)]
fig.legend(h, ["train", "held-out", r"$t_{\rm train99}$", r"$t_{\rm val95}$"], loc="lower center", ncol=4, frameon=False, handlelength=1.6, columnspacing=1.5, bbox_to_anchor=(0.55, -0.03))
fig.subplots_adjust(left=0.1, right=0.99, bottom=0.34, top=0.9)
fig.savefig(out)
json.dump(log, open(Path(out).with_suffix(".log.json"), "w"), indent=1)
