"""Layout test on a throwaway figure with fake numbers: checks style only; output is never delivered."""
import sys, os, tempfile; sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, figstyle, check_pdf
figstyle.apply()
fig, axs = plt.subplots(1, 2, figsize=(figstyle.FULL_W, 2.6), sharey=True)
for ax in axs:
    for k, v in figstyle.style_for(figstyle.ORDER[:7]).items():
        ax.plot([50, 100, 200], [3, 2, 1], label=k, **v)
    ax.set_xlabel("Items run (n)")
axs[0].set_ylabel("MAE (score points)"); axs[1].legend()
p = os.path.join(tempfile.mkdtemp(), "t.pdf"); fig.savefig(p)
r = check_pdf.check(p); print(r); assert r["ok"]
