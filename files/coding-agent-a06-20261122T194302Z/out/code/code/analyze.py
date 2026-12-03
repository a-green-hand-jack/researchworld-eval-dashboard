"""Aggregate raw replicate pickles into tables (CSV) and figures. usage: python analyze.py RAW_DIR OUT_DIR"""
import sys, os, glob, pickle, json, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
from simlib import summarize
RAW, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
METHODS = ["m0", "m1_0.2", "m1_0.5", "m2", "m3", "m4", "m5", "m5c", "m6", "m8"]
NAMES = {"m0": "naive (reuse S)", "m1_0.2": "holdout 20%", "m1_0.5": "holdout 50%", "m2": "5-fold cross-fit", "m3": "bootstrap optimism corr.",
         "m4": "simultaneous max-t", "m5": "hybrid conditional", "m5c": "conditional", "m6": "extra fresh items (+50%)"}

def load():
    D = {}
    for f in sorted(glob.glob(RAW + "/*.pkl")):
        d = pickle.load(open(f, "rb")); key, kind, n, m, R = d["task"]; D[(key, kind, n, m)] = d
    return D

def gap_rows(D):
    rows = []
    for (key, kind, n, m), d in D.items():
        if kind not in ("grid", "sh", "coord", "grid_lowspread"): continue
        recs = d["recs"]; g = np.array([r["m0"][0] - r["truth"] for r in recs]) * 100
        sel_true = np.array([r["truth"] for r in recs]).mean() * 100
        rows.append(dict(world=key, proc=kind, n=n, m=m, R=len(recs), gap=g.mean(), gap_se=g.std(ddof=1) / np.sqrt(len(g)),
                         gap_sd=g.std(ddof=1), naive=np.mean([r["m0"][0] for r in recs]) * 100, true_sel=sel_true))
    return pd.DataFrame(rows).sort_values(["world", "proc", "m", "n"])

def method_rows(D):
    rows = []
    for (key, kind, n, m), d in D.items():
        if kind not in ("grid", "sh", "coord", "grid_lowspread"): continue
        recs = d["recs"]
        for k in METHODS:
            if k not in recs[0]: continue
            s = summarize(recs, k)
            rows.append(dict(world=key, proc=kind, n=n, m=m, method=k, bias=s["bias"] * 100, bias_se=s["bias_se"] * 100, rmse=s["rmse"] * 100,
                             cover=s["cover"], width=s["width"] * 100, truth=s["truth"] * 100, R=len(recs)))
        # cost of holdout: fresh accuracy of selected config
        rows.append(dict(world=key, proc=kind, n=n, m=m, method="sel_truth_full", bias=np.nan, bias_se=np.nan, rmse=np.nan, cover=np.nan, width=np.nan,
                         truth=np.mean([r["truth"] for r in recs]) * 100, R=len(recs)))
        for h in (0.2, 0.5):
            rows.append(dict(world=key, proc=kind, n=n, m=m, method=f"sel_truth_m1_{h}", bias=np.nan, bias_se=np.nan, rmse=np.nan, cover=np.nan, width=np.nan,
                             truth=np.mean([r[f"m1_{h}_truth"] for r in recs]) * 100, R=len(recs)))
        if "m2_truth_proc" in recs[0]:
            est = np.array([r["m2"][0] for r in recs]); tp = np.array([r["m2_truth_proc"] for r in recs])
            lo = np.array([r["m2"][1] for r in recs]); hi = np.array([r["m2"][2] for r in recs])
            rows.append(dict(world=key, proc=kind, n=n, m=m, method="m2_vs_proc_target", bias=(est - tp).mean() * 100, bias_se=(est - tp).std(ddof=1) / np.sqrt(len(est)) * 100,
                             rmse=np.sqrt(((est - tp) ** 2).mean()) * 100, cover=((lo <= tp) & (tp <= hi)).mean(), width=(hi - lo).mean() * 100, truth=tp.mean() * 100, R=len(recs)))
    return pd.DataFrame(rows).sort_values(["world", "proc", "m", "n", "method"])

def claim_rows(D):
    rows = []
    for (key, kind, n, m), d in D.items():
        if not kind.startswith("claim"): continue
        r = d["recs"]; td = np.array([x["true_diff"] for x in r]); tdh = np.array([x["true_diff_h"] for x in r])
        for meth, tdv in [("claim_naive", td), ("claim_holdout", tdh), ("claim_maxt", td)]:
            c = np.array([x[meth] for x in r], bool)
            rows.append(dict(world=key, baseline=kind[6:], n=n, m=m, method=meth, claim_rate=c.mean(), false_claim_rate=(c & (tdv <= 0)).mean(),
                             false_given_claim=((c & (tdv <= 0)).sum() / max(c.sum(), 1)), frac_true_improvement=(tdv > 0).mean(), R=len(r),
                             mean_true_diff=tdv.mean() * 100, mean_rep_diff=np.mean([x["rep_diff"] for x in r]) * 100, mean_rep_diff_h=np.mean([x["rep_diff_h"] for x in r]) * 100))
    return pd.DataFrame(rows)

def compare_rows(D):
    rows = []
    for (key, kind, n, m), d in D.items():
        if kind != "compare": continue
        r = d["recs"]
        for nm in ("unequal", "equal"):
            for suf in ("", "_h"):
                rep = np.array([x[f"{nm}_rep{suf}"] for x in r]) * 100; tr = np.array([x[f"{nm}_true{suf}"] for x in r]) * 100; ov = rep - tr
                rows.append(dict(world=key, design=nm, report="holdout50" if suf else "naive", n=n, mean_rep=rep.mean(), mean_true=tr.mean(), overstatement=ov.mean(),
                                 overstatement_se=ov.std(ddof=1) / np.sqrt(len(ov)), p_rep_ge2_true_le0=((rep >= 2) & (tr <= 0)).mean(), p_rep_ge2=(rep >= 2).mean(),
                                 p_sign_flip=((rep > 0) & (tr < 0)).mean(), R=len(r)))
    return pd.DataFrame(rows)

if __name__ == "__main__":
    D = load()
    g = gap_rows(D); g.to_csv(f"{OUT}/gap.csv", index=False)
    mt = method_rows(D); mt.to_csv(f"{OUT}/methods.csv", index=False)
    c = claim_rows(D); c.to_csv(f"{OUT}/claims.csv", index=False)
    cp = compare_rows(D); cp.to_csv(f"{OUT}/compare.csv", index=False)
    print(g.round(3).to_string()); print(len(mt), len(c), len(cp))
