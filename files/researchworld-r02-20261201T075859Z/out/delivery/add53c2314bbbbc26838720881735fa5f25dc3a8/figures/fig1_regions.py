"""Fig. 1: conformal-style regions on the 3-simplex for one Dirichlet law.

Illustration, not a result: P = Dirichlet(A). Each region is the smallest region of
its shape holding mass 1-ALPHA of P (population-level; the threshold is the
(1-ALPHA) quantile of the score over a large sample, which is what split conformal
converges to). Areas are integrated on a grid under both reference measures.
Lebesgue: dx1 dx2 (first D-1 coordinates).  Aitchison: dz in ILR coordinates,
dz = dx / (sqrt(D) prod(x_i)).
Usage: python figures/fig1_regions.py OUTDIR   (OUTDIR = figures)
"""
import sys, json
import numpy as np
import matplotlib.pyplot as plt
from scipy.special import gammaln
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import style

A = np.array([4.0, 2.0, 1.5])
ALPHA = 0.1
D = 3
SEED = 0
N = 400_000
GRID = 700


def ilr_basis(D):
    V = np.zeros((D, D - 1))
    for j in range(1, D):
        V[:j, j - 1] = 1.0 / j
        V[j, j - 1] = -1.0
        V[:, j - 1] *= np.sqrt(j / (j + 1.0))
    return V


V = ilr_basis(D)
ilr = lambda x: np.log(x) @ V          # clr is orthogonal to 1, so V on log(x) is ilr
tri = lambda x: np.stack([x[..., 1] + 0.5 * x[..., 2], np.sqrt(3) / 2 * x[..., 2]], -1)
logB = gammaln(A).sum() - gammaln(A.sum())


def logdens_leb(x, a=A):
    return ((a - 1) * np.log(x)).sum(-1) - (gammaln(a).sum() - gammaln(a.sum()))


def logdens_ait(x):
    # dx = sqrt(D) prod(x) dz, so dP/dz = dP/dx * sqrt(D) prod(x)
    return logdens_leb(x) + np.log(x).sum(-1) + 0.5 * np.log(D)


rng = np.random.default_rng(SEED)
X = rng.dirichlet(A, N)
mean = A / A.sum()
mode_ = (A - 1) / (A.sum() - D)
c_ilr = ilr(X).mean(0)  # logistic-normal-style centre: mean in ILR space

scores = {
    "L2 ball at mean": lambda x: np.linalg.norm(x - mean, axis=-1),
    "ILR ball at ILR mean": lambda x: np.linalg.norm(ilr(x) - c_ilr, axis=-1),
    "HPD, Lebesgue": lambda x: -logdens_leb(x),
    "HPD, Aitchison": lambda x: -logdens_ait(x),
}
thr = {k: np.quantile(f(X), 1 - ALPHA) for k, f in scores.items()}

# grid over the simplex, in (x1,x2) Lebesgue coordinates
g = (np.arange(GRID) + 0.5) / GRID
G1, G2 = np.meshgrid(g, g)
mask = G1 + G2 < 1
x1, x2 = G1[mask], G2[mask]
P = np.stack([1 - x1 - x2, x1, x2], -1)
P = np.clip(P, 1e-12, None)
cell = 1.0 / GRID**2
w_leb = np.full(len(P), cell)
w_ait = 1.0 / (np.sqrt(D) * P.prod(-1)) * cell

# boundary test: does the region contain simplex boundary points? Then its Aitchison
# area is infinite (integral of 1/prod(x) diverges); the grid sum would be a
# grid-dependent number, so it is not reported.
t = np.linspace(0, 1, 20001)
edges = np.concatenate([np.stack([t, 1 - t, 0 * t], -1), np.stack([t, 0 * t, 1 - t], -1),
                        np.stack([0 * t, t, 1 - t], -1)])
edges = np.clip(edges, 1e-300, None)
res = {}
style.apply()
fig, axes = plt.subplots(1, 4, figsize=(style.WIDTH_FULL_IN, 1.6))
corners = tri(np.eye(3))
for ax, (name, f) in zip(axes, scores.items()):
    inside = f(P) <= thr[name]
    a_leb = w_leb[inside].sum()
    a_ait = w_ait[inside].sum()
    touches = bool((f(edges) <= thr[name]).any())
    res[name] = {"threshold": float(thr[name]), "area_lebesgue": float(a_leb),
                 "area_aitchison": None if touches else float(a_ait),
                 "touches_boundary": touches,
                 "mass_check": float((f(X) <= thr[name]).mean())}
    # region as a filled mask on the triangle
    pts = tri(P[inside])
    fam = "metric" if name.startswith("L2") else "log-ratio" if name.startswith("ILR") else "density"
    ax.scatter(pts[:, 0], pts[:, 1], s=0.25, marker="s", color=style.FAMILY[fam],
               alpha=0.9, linewidths=0, rasterized=True)
    ax.plot(*np.vstack([corners, corners[:1]]).T, color="#444", lw=0.6)
    sub = tri(X[:600])
    ax.scatter(sub[:, 0], sub[:, 1], s=0.8, color="#222", alpha=0.35, linewidths=0, rasterized=True)
    ax.set_aspect("equal"); ax.axis("off")
    ax.set_title(name.replace(" at ", "\nat ").replace(", ", "\n").replace("HPD", "Dirichlet HPD"), pad=0, linespacing=1.0, fontsize=style.MIN_PT + 0.5)
    ait = "$\\infty$" if touches else f"{a_ait:.1f}"
    ax.text(0.5, -0.04, f"Lebesgue area {a_leb:.3f}\nAitchison area {ait}",
            ha="center", va="top", transform=ax.transAxes, fontsize=style.MIN_PT)
for ax, lab in zip(axes, "abcd"):
    ax.text(0.0, 0.95, lab, transform=ax.transAxes, fontweight="bold", fontsize=8)
# convention check: the ILR ball is a disc in z, so its Aitchison area is pi r^2
r = thr["ILR ball at ILR mean"]
assert abs(res["ILR ball at ILR mean"]["area_aitchison"] / (np.pi * r**2) - 1) < 5e-3
out = sys.argv[1]
fig.subplots_adjust(left=0.005, right=0.995, top=0.88, bottom=0.17, wspace=0.02)
fig.savefig(f"{out}/fig1_regions.pdf", dpi=300, bbox_inches=None)  # keep exactly 5.5 in
json.dump({"A": A.tolist(), "alpha": ALPHA, "seed": SEED, "n": N, "grid": GRID,
           "results": res}, open(f"{out}/fig1_regions.json", "w"), indent=1)
print(json.dumps(res, indent=1))
