"""F2 (dataset anatomy; E0, conditions of C4): standardised spectra of the three matrices and the observation
pattern of the sparse matrix. Reads anatomy.csv, anatomy_singular_values.csv, anatomy_mteb_B_model_counts.csv."""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
import style, common

W, H = style.apply("full", aspect=0.4)
an = common.read("anatomy.csv").set_index("matrix")
sv = common.read("anatomy_singular_values.csv")
cnt = common.read("anatomy_mteb_B_model_counts.csv")
COL = {"mteb_A": "#0072B2", "mteb_B": "#E69F00", "oll_v1": "#009E73"}
NM = {"mteb_A": "MTEB A (dense)", "mteb_B": "MTEB B (sparse)", "oll_v1": "Open LLM Lb. v1"}
fig, (a, b) = plt.subplots(1, 2, figsize=(W, H), gridspec_kw=dict(wspace=0.32))
for m in ["mteb_A", "mteb_B", "oll_v1"]:
    d = sv[(sv.matrix == m) & (sv["index"] <= 30)]
    r = an.loc[m]
    a.plot(d["index"], d.variance_share, "o-", ms=2.5, color=COL[m],
           label=f"{NM[m]}\n{int(r.M)}$\\times${int(r.N)}, PR {r.participation_ratio:.1f}")
a.set_yscale("log"); a.set_xlabel("component"); a.set_ylabel("share of variance")
a.set_ylim(top=4); a.legend(loc="upper right", fontsize=7, handlelength=1.2, labelspacing=0.3)
a.set_title("(a) standardised spectrum", loc="left", fontsize=8)
b.hist(cnt.n_tasks_observed, bins=30, color=COL["mteb_B"], alpha=0.85)
r = an.loc["mteb_B"]
b.set_xlabel("benchmarks observed per model"); b.set_ylabel("models")
b.set_title(f"(b) MTEB B, density {r.density:.2f}", loc="left", fontsize=8)
style.save(fig, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_anatomy.pdf"))
