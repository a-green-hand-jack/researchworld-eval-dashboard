"""F5 (appendix, optional): the delay ratio t_val95/t_train99 against n at several widths, with the delay thresholds theta = 3, 10, 30 drawn, so that the criterion table (T3) reads as one curve cut at three heights.

Per (d, n) cell the Kaplan-Meier median of the delay ratio among runs with a ratio (`delay_ratio95_km_median`, `n_ratio_runs` runs); cells without a finite median are not drawn.
usage: python -I figtab/f5_delay_theta.py DELAY_CSV OUT_PDF [--d 16,32,64,128]
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).parent))
import style

args = sys.argv[1:]
widths = [int(x) for x in args[args.index("--d") + 1].split(",")] if "--d" in args else [16, 32, 64, 128]
D = pd.read_csv(args[0]); out = args[1]
w = style.apply()
fig, ax = plt.subplots(figsize=(w, 2.5))
cols = plt.cm.viridis(np.linspace(0.05, 0.85, len(widths))); mks = "osD^v"
log = {"source": args[0], "widths": widths, "not_drawn": {}}
for c, mk, d in zip(cols, mks, widths):
    g = D[(D.d_model == d)].sort_values("n_train")
    ok = np.isfinite(g.delay_ratio95_km_median) & (g.delay_ratio95_km_median > 0)
    log["not_drawn"][d] = g.n_train[~ok].tolist()
    ax.plot(g.n_train[ok], g.delay_ratio95_km_median[ok], marker=mk, ms=3, lw=0.8, color=c, label=f"$d$={d}")
for th in (3, 10, 30):
    ax.axhline(th, color="k", lw=0.6, ls=(0, (3, 2)))
    ax.text(1.005, th, rf"$\theta={th}$", transform=ax.get_yaxis_transform(), fontsize=7, va="center", ha="left")
ax.set_yscale("log"); ax.set_xscale("log"); ax.minorticks_off()
ax.set_xticks([850, 1000, 1250, 1500, 2000]); ax.set_xticklabels(["850", "1000", "1250", "1500", "2000"])
ax.set_yticks([1, 3, 10, 30, 100]); ax.set_yticklabels(["1", "3", "10", "30", "100"])
ax.set_xlabel("training pairs $n$"); ax.set_ylabel(r"$t_{\rm val95}/t_{\rm train99}$ (median)")
ax.legend(frameon=False, fontsize=7, handlelength=1.5, labelspacing=0.2, loc="upper right", bbox_to_anchor=(1.0, 1.0))
fig.subplots_adjust(left=0.1, right=0.9, bottom=0.2, top=0.97)
fig.savefig(out)
json.dump(log, open(Path(out).with_suffix(".log.json"), "w"), indent=1)
