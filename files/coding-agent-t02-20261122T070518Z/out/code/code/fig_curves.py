"""Fig: example learning curves (rep 0, f=0.4, add, p=97, MLP) for several widths. Reads results/main.jsonl."""
import json, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from common import ROOT
ws = [16, 32, 64, 128, 256]
runs = {}
for l in open(f"{ROOT}/results/main.jsonl"):
    r = json.loads(l); c = r["cfg"]
    if c["rep"] == 0 and abs(c["frac"] - 0.4) < 1e-9 and not c.get("random_labels") and c["width"] in ws:
        runs[c["width"]] = r
assert sorted(runs) == ws
fig, axs = plt.subplots(1, len(ws), figsize=(11.5, 2.5), sharey=True)
for ax, w in zip(axs, ws):
    r = runs[w]; cv = r["curve"]; s = np.maximum(cv["step"], 1)
    ax.plot(s, cv["tr_acc"], c="C0", label="train"); ax.plot(s, cv["va_acc"], c="C3", label="validation")
    ax.set_xscale("log"); ax.set_xlim(10, 20000); ax.set_title(f"$w={w}$ ({r['nparams']//1000}k params)", fontsize=9)
    ax.set_xlabel("step")
    if r["t_fit"]: ax.axvline(r["t_fit"], c="C0", ls=":", lw=1)
    if r["t_gen"]: ax.axvline(r["t_gen"], c="C3", ls=":", lw=1)
axs[0].set_ylabel("accuracy"); axs[0].legend(fontsize=7, loc="center left")
plt.tight_layout(); plt.savefig(f"{ROOT}/figs/curves.pdf"); print("ok")
