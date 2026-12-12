"""E15 observed against the predictions in results/summary/e15_prediction.csv (written before the complete E15 output was read; see its `blind` column).
Crossing position s(d) per (graph, gamma, mechanism, estimator): the observed grid n if the richer estimator is observed below OLS_lin_f, the two-term
n* if predicted, +inf if never. Ordering claims are checked on s(5), s(10) (E9, two graph draws), s(20); 'weak' allows ties at the same grid point."""
import numpy as np, pandas as pd, os
from common import RES

e15 = pd.read_csv(os.path.join(RES, "summary", "e15_crossover.csv"))
e9 = pd.read_csv(os.path.join(RES, "summary", "e09_crossover.csv"))
e9["d"] = 10


e15["poor_fit"] = e15["poor_fit"].astype(bool)
e9["poor_fit"] = False  # E9's own fit check is reported separately (RESULTS C3, E9 fit check); not flagged here
# a position rests on the two-term fit when it is a predicted n* or a "never" (no observed crossing, floors judged by the fit); an observed crossing is data.
# `pos_from_poor_fit` = poor-fit row whose position rests on the fit (the drop rule used for the headline counts);
# `poor_fit_any` (stricter) = the row is poor-fit at any d, whatever its status.
e15["pos_from_poor_fit"] = e15.poor_fit & (e15.status.astype(str) != "observed")
e9["pos_from_poor_fit"] = False


def s(r):
    if r.status == "observed":
        return r.n_cross_observed
    if str(r.status).startswith("predicted"):
        return r.n_star_model
    if r.status == "below_at_all_n":
        return 0.0
    return np.inf


A = pd.concat([e15[["d", "graph", "mech", "gamma", "estimator", "status", "n_cross_observed", "n_star_model", "pos_from_poor_fit", "poor_fit"]],
               e9[["d", "graph", "mech", "gamma", "estimator", "status", "n_cross_observed", "n_star_model", "pos_from_poor_fit", "poor_fit"]]])
A["pos"] = A.apply(s, axis=1)
A["pf_any"] = A.poor_fit
A["mech0"] = A.mech.str.split(":").str[0]
P = A.pivot_table(index=["graph", "gamma", "mech0", "estimator"], columns="d", values="pos", aggfunc="first").reset_index()
P.columns = [str(c) for c in P.columns]
PF = A.pivot_table(index=["graph", "gamma", "mech0", "estimator"], columns="d", values="pos_from_poor_fit", aggfunc="max").reset_index()
PF.columns = [str(c) for c in PF.columns]
PF = PF.set_index(["graph", "gamma", "mech0", "estimator"]).any(axis=1)
PA = A.groupby(["graph", "gamma", "mech0", "estimator"]).poor_fit.max()
rows = []
for r in P.itertuples():
    m, est = r.mech0, r.estimator
    p5, p10, p20 = getattr(r, "_5"), getattr(r, "_6"), getattr(r, "_7")
    if m in ("sat_frac", "threshold") and est == "OLS_poly3" or m == "two_hop" and est in ("OLS_eng", "Ridge_eng", "Oracle"):
        claim = "ordered"
        strict = p5 < p10 < p20 or (np.isinf(p10) and p5 < p10 and np.isinf(p20))
        weak = p5 <= p10 <= p20
    elif m == "sat_count" and est == "OLS_poly3":
        claim = "d5_earlier_d20_same"
        weak = p5 <= p10
        strict = p5 < p10
    elif m in ("sat_frac", "threshold", "sat_count") and est in ("OLS_eng", "Ridge_eng") or m == "lin_frac" and est in ("OLS_poly3", "OLS_eng", "Ridge_eng") or m == "two_hop" and est == "OLS_poly3":
        claim = "never_or_beyond"
        strict = weak = bool(np.isinf(p5) and np.isinf(p20)) if m != "two_hop" else bool(p5 > 32000 and p20 > 32000)
    else:
        continue
    rows.append(dict(graph=r.graph, gamma=r.gamma, mech=m, estimator=est, claim=claim, pos_d5=p5, pos_d10=p10, pos_d20=p20, holds_weak=bool(weak), holds_strict=bool(strict), uses_poor_fit_nstar=bool(PF[(r.graph, r.gamma, m, est)]), poor_fit_any=bool(PA[(r.graph, r.gamma, m, est)])))
R = pd.DataFrame(rows)
R.to_csv(os.path.join(RES, "summary", "e15_vs_prediction.csv"), index=False)
pd.set_option("display.width", 250)
print(R.to_string())
print("all rows:", len(R), "weak", R.holds_weak.sum(), "strict", R.holds_strict.sum())
for col in ("uses_poor_fit_nstar", "poor_fit_any"):
    G = R[~R[col]]
    print(f"--- rows dropped by {col}:", len(R) - len(G))
    print(G.groupby("claim")[["holds_weak", "holds_strict"]].agg(["sum", "count"]).to_string())
    print(G[G.mech.isin(["sat_frac", "threshold"]) & (G.estimator == "OLS_poly3")][["holds_weak", "holds_strict"]].agg(["sum", "count"]).T.to_string())
G = R[~R.uses_poor_fit_nstar]
print(G.groupby("claim")[["holds_weak", "holds_strict"]].agg(["sum", "count"]).to_string())
print(R.groupby(["claim", "mech", "estimator"])[["holds_weak", "holds_strict"]].agg(["sum", "count"]).to_string())
