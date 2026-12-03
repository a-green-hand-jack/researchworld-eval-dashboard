"""Independent numerical check of the Fig. 1 quantities (figtab-repo figures/fig1_regions.py): P = Dirichlet(4,2,1.5), alpha=0.1,
D=3.  Deterministic quadrature on a (x1,x2) grid (no Monte-Carlo): thresholds from the mass-weighted score quantile, areas under
Lebesgue (dx1 dx2) and Aitchison (d lambda = dy / (sqrt(D) prod y) = dz in ILR coordinates).  Closed forms used:
  E[log y_i] = psi(a_i) - psi(a_0)  (ILR centre of the Dirichlet law),   Aitchison area of an ILR ball = pi r^2.
  python code/scripts/check_fig1.py [grid] -> prints JSON; results/tidy/check_fig1.json"""
import sys, json, os
import numpy as np
from scipy.special import gammaln, digamma
A = np.array([4.0, 2.0, 1.5]); ALPHA = 0.1; D = 3
GRID = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
V = np.array([[1 / np.sqrt(2), 1 / np.sqrt(6)], [-1 / np.sqrt(2), 1 / np.sqrt(6)], [0, -2 / np.sqrt(6)]])  # orthonormal ILR basis (any choice)
g = (np.arange(GRID) + 0.5) / GRID
G1, G2 = np.meshgrid(g, g); m = G1 + G2 < 1
x1, x2 = G1[m], G2[m]
Y = np.stack([1 - x1 - x2, x1, x2], -1)
Y = np.clip(Y, 1e-15, None)
cell = 1.0 / GRID**2
logd = ((A - 1) * np.log(Y)).sum(1) - (gammaln(A).sum() - gammaln(A.sum()))
mass = np.exp(logd) * cell
print("total mass on grid", mass.sum())
mass /= mass.sum()
lw = np.log(Y).sum(1)                              # log prod y
w_leb = np.full(len(Y), cell)
w_ait = cell / (np.sqrt(D) * np.exp(lw))
c_ilr = (digamma(A) - digamma(A.sum())) @ V         # closed-form ILR centre (E log y @ V; V columns sum to 0)
mean = A / A.sum()
scores = {"L2 ball at mean": np.linalg.norm(Y - mean, axis=1),
          "ILR ball at ILR mean": np.linalg.norm(np.log(Y) @ V - c_ilr, axis=1),
          "HPD Lebesgue": -logd, "HPD Aitchison": -(logd + lw)}
out = {}
for k, s in scores.items():
    o = np.argsort(s); cm = np.cumsum(mass[o]); i = np.searchsorted(cm, 1 - ALPHA)
    thr = s[o][i]; ins = s <= thr
    r = dict(threshold=float(thr), mass=float(mass[ins].sum()), area_lebesgue=float(w_leb[ins].sum()),
             log_area_lebesgue=float(np.log(w_leb[ins].sum())),
             area_aitchison_grid=float(w_ait[ins].sum()), min_prod_y_inside=float(np.exp(lw[ins].min())))
    out[k] = r
r = out["ILR ball at ILR mean"]["threshold"]
out["ILR ball at ILR mean"]["area_aitchison_closed_form_pi_r2"] = float(np.pi * r**2)
print(json.dumps(out, indent=1))
os.makedirs("results/tidy", exist_ok=True)
json.dump(dict(A=A.tolist(), alpha=ALPHA, grid=GRID, results=out), open("results/tidy/check_fig1.json", "w"), indent=1)
