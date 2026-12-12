"""Fig 1 (fig1_mean_floor): gap of PPI++ to the floor for the mean, per supplied dataset, unclipped.
Reads results/e2_floor_unclipped.csv (optional argv[1]: another path). Writes paper/figures/fig1_mean_floor.pdf.
gap = 1 - rho, rho = floor width / PPI++ width (rho_unclipped); in percent of the PPI++ width; no truncation at 0."""
import sys, pathlib
import pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import style

ROOT = pathlib.Path(__file__).resolve().parents[2]
style.apply()
matplotlib.rcParams["savefig.bbox"] = "standard"
src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results/e2_floor_unclipped.csv"
f = pd.read_csv(src)
f["setting"] = f.setting.astype(str)
SETTINGS = [("1", r"$\kappa=1$ ($N\to\infty$)", "o", "#000000"),
            ("n=200,N=2000", r"$n{=}200,\ N{=}2000$ ($\kappa=0.91$)", "s", "#0072B2")]
SHORT = {'census_healthcare': 'census health.', 'census_education': 'census educ.'}
d1 = f[f.setting == "1"].set_index("dataset")
order = d1.gap_hat.sort_values(ascending=False).index.tolist()[::-1]  # largest estimated gap at the top
fig, ax = plt.subplots(figsize=(style.COL_W, 2.9))
for k, (key, lab, mk, c) in enumerate(SETTINGS):
    d = f[f.setting == key].set_index("dataset").reindex(order)
    off = 0.17 if k == 0 else -0.17
    y = [i + off for i in range(len(order))]
    g, lo, hi = 100 * d.gap_hat, 100 * (1 - d.rho_hi), 100 * (1 - d.rho_lo)
    ax.errorbar(g, y, xerr=[(g - lo).clip(lower=0), (hi - g).clip(lower=0)], fmt=mk, color=c, ms=3.5, lw=0.8,
                capsize=1.2, ls="none", label=lab)
    ax.plot(100 * d.gap_up95_adj, y, marker=">", ls="none", mfc="white", mec=c, ms=4, mew=0.9)
ax.plot([], [], marker=">", ls="none", mfc="white", mec="0.2", ms=4, mew=0.9, label="one-sided 95% upper limit")
ax.axvline(0.0, color="0.3", lw=0.8)
ax.set_yticks(range(len(order)))
ax.set_yticklabels([f"{SHORT.get(n, n.replace('_', ' '))} ({d1.loc[n, 'r2']:.2f})" for n in order])
ax.set_ylim(-0.6, len(order) - 0.4)
ax.set_xlim(-2.1, 1.7)
fig.subplots_adjust(left=0.43, right=0.98, bottom=0.15, top=0.80)
ax.set_xlabel("gap, % of PPI++ width")
ax.grid(axis="y", alpha=0)
ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), frameon=False, handletextpad=0.2, borderaxespad=0.1)
fig.savefig(ROOT / "paper/figures/fig1_mean_floor.pdf")  # fixed canvas: final width = column width
print(f.set_index(["dataset", "setting"]).loc[[(n, k) for n in order for k, *_ in SETTINGS],
                                              ["gap_hat", "rho_lo", "rho_hi", "gap_up95_adj"]].round(4))
