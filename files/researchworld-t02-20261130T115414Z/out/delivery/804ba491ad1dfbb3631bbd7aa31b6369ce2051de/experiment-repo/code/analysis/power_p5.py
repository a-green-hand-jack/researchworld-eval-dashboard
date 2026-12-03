"""Power of the decision rules of A5.4 / A6 as implemented in claims.py, by simulation (synthetic runs with the truth of tests/test_claims.py:
Delta_tau = 20 (x d/64)^-0.72 (the lr multiplier x acts like width, gamma = 1, b = 0.72), mu-P-like arm flat, i.e. R_hat = 1 and the P5 null 'time-scale only' true; or a mu-P-like arm that
still falls like the standard one (exponent 0.72, R_hat = 1 but observed 0.38).  Seed noise of ln Delta_tau: 0.24 at every width (Tier-0 d = 64), or 0.24 / 0.07 / 0.08 at d = 64 / 128 / 256 (P6 true).
Designs: seeds in the four contrast cells / seeds per multiplier = 10/5, 20/20, 30/30 (A6.1).  Counts how often P5 returns holds / refuted and P3 (ii) holds.
usage (repo root): python3 -I code/analysis/power_p5.py [--nsim 30] [--B 300]   ->  results/summary/power_p5_p3.csv
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests"))
from analysis import claims as K
import test_claims as T


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--nsim", type=int, default=30); ap.add_argument("--B", type=int, default=300); a = ap.parse_args(); rows = []
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    noises = {"0.24 at every width": {w: 0.24 for w in (16, 24, 32, 48, 64, 96, 128, 192, 256, 320)},
              "0.24 / 0.07 / 0.08 at d = 64 / 128 / 256 (P6 true)": {w: (0.24 if w <= 64 else 0.07 if w <= 128 else 0.08) for w in (16, 24, 32, 48, 64, 96, 128, 192, 256, 320)}}
    for nm, sd in noises.items():
        for n_main, n_lr in ((10, 5), (20, 20), (30, 30)):
            for alt, expo in (("null (R_hat = 1)", 0.0), ("mu-P-like still falls (0.72)", 0.72)):
                res = []
                for i in range(a.nsim):
                    rng = np.random.default_rng(1000 * i + n_main)
                    R = T.fake(mup_exponent=expo, seeds=n_main, noise=sd, n_lr=n_lr, rng=rng)
                    d = K.p3_p5(R, a.B)[1].iloc[-1]
                    res.append((d.P5_verdict, d.get("P3_ii_verdict", "undecided"), d.P6_holds))
                res = np.array(res, dtype=object)
                rows.append(dict(seed_noise=nm, seeds_contrast_cells=n_main, seeds_per_multiplier=n_lr, truth=alt, nsim=a.nsim, P5_holds=np.mean(res[:, 0] == "holds"), P5_refuted=np.mean(res[:, 0] == "refuted"),
                                 P5_undecided=np.mean(res[:, 0] == "undecided"), P3ii_holds=np.mean(res[:, 1] == "holds"), P3ii_refuted=np.mean(res[:, 1] == "refuted"), P6_detected=np.mean(res[:, 2].astype(bool)), ci_level=0.95))
                print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(root, "results", "summary", "power_p5_p3.csv"), index=False)


if __name__ == "__main__":
    main()
