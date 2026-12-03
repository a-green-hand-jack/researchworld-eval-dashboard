"""Application to the ppi-python `ballots` data (1027 labelled, 78150 unlabelled; unlabelled truth unknown):
all intervals on the single real data set, no coverage claims.  Usage: python -I code/ballots_application.py out.json"""
import sys, json
sys.path.insert(0, "/work/code")
import numpy as np
import ppilib as P
d = np.load("/work/data/ballots.npz")
Y, fL, fU = d["Y"].astype(float), d["Yhat"].astype(float)[:, None], d["Yhat_unlabeled"].astype(float)[:, None]
res = {}
for name, fn in [("classical_t", P.classical_t), ("ppi_z", P.ppi_z), ("ppipp_z", P.ppipp_z), ("ppipp_t", P.ppipp_t),
                 ("sp3_t", P.basis_ppi("spline", df=3)), ("wilson_ppipp", P.wilson_ppipp)]:
    th, lo, hi = fn(Y, fL, fU)
    res[name] = dict(theta=float(th), lo=float(lo), hi=float(hi), width=float(hi - lo))
res["n"], res["N"] = len(Y), len(fU)
res["agreement_Y_Yhat"] = float((Y == fL[:, 0]).mean())
json.dump(res, open(sys.argv[1], "w"), indent=1)
print(json.dumps(res, indent=1))
