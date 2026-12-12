"""Fig. 1 data (illustration of ONE example, not a result): K=3 regions {p : d(p, yhat) <= R} of the raw score for
each geometry, for one prediction near the centre and one near the boundary.

R = the split-conformal radius (alpha=0.1, n_cal=2000, one calibration set, seed 1) of the raw score under the
DIR generator at target boundary mass 0.1 with the FracLogit predictor of the main grid: the same R is used for both predictions.
Output results/fig1_regions.csv, long format, one row per boundary point:
  example (centre|boundary), yhat1..3, score_family, R, piece, order, p1..p3, c1..c3, x, y, inside_simplex
piece = clipped_region_boundary : boundary of region ∩ simplex (contour of d on a 600x600 grid of the simplex)
        unclipped_ball_boundary : boundary of the ball in the score's own coordinates, mapped back where possible:
          c = closure-power coordinates c = lam*H^T z + 1/K (lam>0); the ball is a circle of radius lam*R in c;
          points with some c_i < 0 have no preimage in the simplex (= the part outside); p = c^(1/lam)/sum where c >= 0.
          lam = 0: ball maps into the interior (p = softmax(K H^T z)); hellinger_sphere: great-circle ball on sqrt(p).
x, y = planar coordinates of p (equilateral triangle, vertices (0,0), (1,0), (1/2, sqrt(3)/2)); NaN where p undefined."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from compconf.sim import dist, GEOMS
from compconf.geometry import helmert
from compconf.generators import make_generator, feature_sampler
from compconf.predictor import FracLogit
from compconf.conformal import Calib
import json

ALPHA, NCAL, SEED = 0.1, 2000, 1
YHAT = {"centre": np.array([0.40, 0.35, 0.25]), "boundary": np.array([0.85, 0.145, 0.005])}


def radii():
    tab = json.load(open("results/theta_tab.json"))
    th, b = tab["DIR|0.1|K3"]
    rng = np.random.default_rng(SEED)
    gen = make_generator("DIR", th, 3, 3, SEED)
    X = feature_sampler(3, rng, 500); pred = FracLogit().fit(X, gen.sample(X, rng))
    Xc = feature_sampler(3, rng, NCAL); Yc = gen.sample(Xc, rng); Yh = pred.predict(Xc)
    return {g: Calib(dist(Yc, Yh, g, 1e-3), rng.random(NCAL), ALPHA, False).qs for g in GEOMS}


def plane(P):
    return np.stack([P[:, 1] + 0.5 * P[:, 2], np.sqrt(3) / 2 * P[:, 2]], 1)


def main():
    R = radii()
    H = helmert(3)
    # simplex grid
    n = 600
    a, b_ = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
    m = a + b_ <= 1
    G = np.stack([1 - a - b_, a, b_], -1)
    rows = []
    for ex, yh in YHAT.items():
        for g in GEOMS:
            Rg = R[g]
            d = np.full(a.shape, np.nan)
            d[m] = dist(G[m], np.broadcast_to(yh, (m.sum(), 3)), g, 1e-3)
            cs = plt.contour(a, b_, np.ma.masked_invalid(d), levels=[Rg])
            k = 0
            for seg in cs.allsegs[0]:
                for (u1, u2) in seg:
                    p = np.array([1 - u1 - u2, u1, u2])
                    rows.append((ex, *yh, str(g), Rg, "clipped_region_boundary", k, *p, np.nan, np.nan, np.nan, True)); k += 1
            plt.close("all")
            # unclipped ball in the score's own coordinates
            th = np.linspace(0, 2 * np.pi, 721)[:-1]
            if g == "hell":
                s = np.sqrt(yh); e1 = np.array([1, -1, 0]) / np.sqrt(2)
                e1 = e1 - (e1 @ s) * s; e1 /= np.linalg.norm(e1)
                e2 = np.cross(s, e1)
                pts = np.cos(Rg) * s + np.sin(Rg) * (np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2)
                P = np.where(pts >= 0, pts, np.nan) ** 2  # sqrt(p) < 0 has no preimage
                C = np.full_like(P, np.nan)
                ok = (pts >= 0).all(1)
            elif g == 0.0:
                z0 = np.log(yh / np.exp(np.log(yh).mean()))  # clr-type centre; z = H log p / K
                zc = H @ np.log(yh) / 3
                z = zc + Rg * np.stack([np.cos(th), np.sin(th)], 1)
                lp = 3 * z @ H
                P = np.exp(lp - lp.max(1, keepdims=True)); P /= P.sum(1, keepdims=True)
                C = np.full_like(P, np.nan); ok = np.ones(len(th), bool)
            else:
                lam = float(g)
                zc = (yh ** lam / (yh ** lam).sum() / lam) @ H.T
                z = zc + Rg * np.stack([np.cos(th), np.sin(th)], 1)
                C = lam * z @ H + 1 / 3
                ok = (C >= 0).all(1)
                Cp = np.where(C >= 0, C, np.nan) ** (1 / lam)
                P = Cp / Cp.sum(1, keepdims=True)
            XY = plane(P)
            for i in range(len(th)):
                rows.append((ex, *yh, str(g), Rg, "unclipped_ball_boundary", i, *P[i], *C[i], bool(ok[i])))
    df = pd.DataFrame(rows, columns=["example", "yhat1", "yhat2", "yhat3", "score_family", "R", "piece", "order",
                                     "p1", "p2", "p3", "c1", "c2", "c3", "inside_simplex"])
    xy = plane(df[["p1", "p2", "p3"]].values)
    df["x"], df["y"] = xy[:, 0], xy[:, 1]
    df["score_family"] = df.score_family.map(lambda s: "hellinger_sphere" if s == "hell" else f"alpha_power_lam{float(s):g}")
    df["setting"] = f"raw score, alpha={ALPHA}, n_cal={NCAL}, DIR b=0.1, seed={SEED}; illustration of one example"
    os.makedirs("results", exist_ok=True)
    df.to_csv("results/fig1_regions.csv", index=False)
    print(df.groupby(["example", "score_family", "piece"]).size().unstack().head(20)); print({str(k): round(v, 4) for k, v in R.items()})


if __name__ == "__main__":
    main()
