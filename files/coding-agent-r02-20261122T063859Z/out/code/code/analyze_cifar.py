"""Analysis of the CIFAR-10(H) experiments (DESIGN.md H10-H12).  python -I analyze_cifar.py results/cifar
Randomness described by the intervals: random aux/cal/test splits of the fixed 10k-image pool (100 splits);
the CNN (one training seed) and the pool are NOT resampled."""
import sys, os, json
import numpy as np, pandas as pd
from scipy import stats

out = sys.argv[1]
H = pd.read_csv(os.path.join(out, "cifarH_results.csv")); L = pd.read_csv(os.path.join(out, "cifar_labels_results.csv"))
ALPHA = 0.1; bc = [f"bin{b}" for b in range(5)]
H["D"] = (H[bc] - 0.9).abs().max(1); L["D"] = (L[bc] - 0.9).abs().max(1)
NS = H.split.nunique(); tq = stats.t.ppf(0.975, NS - 1)
res = {}

def ci(x):
    x = np.asarray(x, float); m = x.mean(); s = x.std(ddof=1) / np.sqrt(len(x)); return float(m), float(m - tq * s), float(m + tq * s)

# ---- validity (H10 part 1)
rows = []
for (pred, ncal, m), s in H[H.method != "NominalDir"].groupby(["pred", "ncal", "method"]):
    mean, lo, hi = ci(s["cov"]); up = 0.9 + 1 / (ncal + 1)
    rows.append(dict(pred=pred, ncal=ncal, method=m, cov=mean, lo=lo, hi=hi, upper=up, sd_split=float(s["cov"].std(ddof=1)),
                     passed=bool(hi >= 0.9 and lo <= up) if m != "BoxBonf" else bool(hi >= 0.9)))
V = pd.DataFrame(rows); V.to_csv(os.path.join(out, "H10_validity.csv"), index=False)
res["H10_validity"] = dict(n=int(len(V)), pass_rate=float(V.passed.mean()), failures=V[~V.passed][["pred", "ncal", "method", "cov", "lo", "hi"]].to_dict("records"))

# ---- per-method summary table (all methods)
S = H.groupby(["pred", "ncal", "method"]).agg(cov=("cov", "mean"), mms=("mms", "mean"), D=("D", "mean"), **{b: (b, "mean") for b in bc}).reset_index()
S.to_csv(os.path.join(out, "H10_summary.csv"), index=False)

# ---- H10 part 2: paired differences of the worst-slice gap
P = []
for (pred, ncal), s in H.groupby(["pred", "ncal"]):
    w = s.pivot(index="split", columns="method", values="D")
    assert w.notna().all().all()
    for a, b in (("Ait", "L2"), ("Ait", "Hell"), ("L2", "Hell"), ("Ait", "KL"), ("L2norm", "L2")):
        m, lo, hi = ci((w[a] - w[b]).values); P.append(dict(pred=pred, ncal=ncal, a=a, b=b, diff=m, lo=lo, hi=hi, D_a=float(w[a].mean()), D_b=float(w[b].mean())))
P = pd.DataFrame(P); P.to_csv(os.path.join(out, "H10_paired.csv"), index=False)
prim = P[(P.pred == "temp") & P.a.eq("Ait") & P.b.isin(["L2", "Hell"])]
res["H10_gap"] = dict(primary_rows=prim.to_dict("records"),
                      verdict=("supported" if (prim.lo > 0).all() else "not supported (see rows)"))

# ---- Exp D
Dg = L.groupby(["pred", "method"]).agg(cov=("cov", "mean"), cov_sd=("cov", "std"), size=("size", "mean"), size_sd=("size", "std"), empty=("empty", "mean"),
                                       min_class_cov=("min_class_cov", "mean"), D=("D", "mean"), same_as_LAC=("same_as_LAC", "mean"),
                                       same_as_LAC_min=("same_as_LAC", "min"), **{b: (b, "mean") for b in bc}).reset_index()
Dg.to_csv(os.path.join(out, "H12_labels_summary.csv"), index=False)
res["H11"] = {m: dict(mean_same=float(Dg[(Dg.pred == "temp") & (Dg.method == m)].same_as_LAC.iloc[0]),
                      min_same=float(Dg[(Dg.pred == "temp") & (Dg.method == m)].same_as_LAC_min.iloc[0])) for m in ("L1", "Hell", "KL", "Linf", "L2", "Ait", "APS", "RAPS")}
res["H11"]["L2_set_rule"] = json.load(open(os.path.join(out, "cifar_identities.json")))
res["info"] = json.load(open(os.path.join(out, "cifar_info.json")))
json.dump(res, open(os.path.join(out, "analysis_cifar.json"), "w"), indent=1, default=float)
print(json.dumps(res, indent=1, default=float)[:6000])
print(Dg[Dg.pred == "temp"].round(3).to_string())
print(S[(S.pred == "temp") & (S.ncal == 2000)].round(3).to_string())
