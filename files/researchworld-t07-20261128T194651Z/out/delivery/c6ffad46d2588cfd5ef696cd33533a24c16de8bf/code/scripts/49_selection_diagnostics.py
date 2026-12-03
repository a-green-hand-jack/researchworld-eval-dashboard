"""Arm S diagnostics (analysis request #6, plan rev. 9): (1) S3 and the effort-matched control, each vs the plain random mean; (2) the difficulty
distribution of the selected items (S3, effort-matched control, `anchor`, `metabench`) against the benchmark's items, and the realised size of
`metabench`; (3) the ratio to the random mean of the plug-in on the anchor and metabench coresets next to (2).
  python -I code/scripts/49_selection_diagnostics.py UNITS.parquet S3C_ROOT SEL_EXISTING_ROOT OUT_DIR
Difficulty = the item's accuracy on the source models of the cell, ranked ascending: bin 0 = hardest fifth, 4 = easiest; the population has a share of
0.2 in each.  (1) pairs the arm's squared error per test model (S3 / control: mean over the 3 cuts of the cell's full source set) with the random mean's
(variant main, 200 draws) on the same (split, model, n); pooling: mean over a suite's benchmarks and n in {50, 100} of 0.5 log(MSE_a/MSE_b), joint bootstrap
over model names, 500 replicates.
Writes OUT_DIR/{s3_ctrl_vs_random_headline,s3_ctrl_vs_random_per_benchmark,selected_items_difficulty,selected_items_difficulty_suite}.csv"""
import sys, os, glob, re, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import numpy as np, pandas as pd
from bpred import data
spec = importlib.util.spec_from_file_location("m44", os.path.join(HERE, "44_m_endpoint.py")); m44 = importlib.util.module_from_spec(spec); spec.loader.exec_module(m44)

OPENLLM = m44.OPENLLM
PROTO = {"extrap": "topk", "interp_family": "family", "interp_family2": "family2"}
B = 500


def bins_of(srcacc):
    rank = np.argsort(np.argsort(srcacc, kind="stable"), kind="stable")
    return rank * 5 // len(srcacc)


def main(units_f, s3c, sel, out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(0)
    U = pd.read_parquet(units_f)
    Um = U[(U.variant == "main") & (U.method == "random_mean")].set_index(["protocol", "benchmark", "n", "split_id", "model"]).se
    tabs = {}; dif = []
    for f in sorted(glob.glob(f"{s3c}/*/s3c_*.npz")):
        bench = f.split("/")[-2]; m = re.fullmatch(r"s3c_(\w+?)_s(\d+)_n(\d+)\.npz", os.path.basename(f)); proto, sp, n = PROTO[m.group(1)], int(m.group(2)), int(m.group(3))
        z = np.load(f); th = z["theta"].astype(np.float64); X, names = data.load(bench); acc = X.mean(1); nm = np.array([names[i] if names is not None else f"m{i}" for i in z["tst"]])
        src_acc = X[z["src"]].mean(0); bn = bins_of(src_acc)
        for a in ("s3", "ctrl"):
            se = ((z["est_" + a][0].astype(np.float64) - th[None]) ** 2).mean(0)
            r = np.array([Um.get((proto, bench, n, sp, x), np.nan) for x in nm]); ok = ~np.isnan(r)
            tabs.setdefault((proto, bench, n, a), []).append((nm[ok], se[ok], r[ok]))
            sets = z["sets_" + a][0]                                    # (cuts, n) items of the full source set
            for c in range(sets.shape[0]):
                dif.append(dict(protocol=proto, benchmark=bench, n=n, split_id=sp, arm=a, rep=c, realised_n=sets.shape[1], mean_src_acc=float(src_acc[sets[c]].mean()), pop_src_acc=float(src_acc.mean()),
                                **{f"share_bin{q}": float((bn[sets[c]] == q).mean()) for q in range(5)}))
    for f in sorted(glob.glob(f"{sel}/*/se_*.npz")):
        bench = f.split("/")[-2]; m = re.fullmatch(r"se_(\w+?)_s(\d+)_n(\d+)\.npz", os.path.basename(f)); proto, sp, n = PROTO.get(m.group(1), m.group(1)), int(m.group(2)), int(m.group(3))
        z = np.load(f); X, names = data.load(bench); src_acc = X[z["src"]].mean(0); bn = bins_of(src_acc)
        for a in ("anchor", "metabench"):
            S_, sets = len(z[f"info_{a}_n"]), z[f"info_{a}_sets"]; sizes = z[f"info_{a}_n"]
            off = 0
            for s in range(S_):
                k = int(sizes[s]); it = sets[off:off + k].astype(int); off += k
                dif.append(dict(protocol=proto, benchmark=bench, n=n, split_id=sp, arm=a, rep=s, realised_n=k, mean_src_acc=float(src_acc[it].mean()), pop_src_acc=float(src_acc.mean()),
                                **{f"share_bin{q}": float((bn[it] == q).mean()) for q in range(5)}))
    D = pd.DataFrame(dif); D["suite"] = np.where(D.benchmark.isin(OPENLLM), "openllm", "helm")
    D.to_csv(f"{out}/selected_items_difficulty.csv", index=False)
    cols = [f"share_bin{q}" for q in range(5)] + ["realised_n", "mean_src_acc", "pop_src_acc"]
    # per (protocol, suite, arm, nominal n): benchmark-level means first, then the mean over the suite's benchmarks
    pb = D.groupby(["protocol", "suite", "benchmark", "arm", "n"])[cols].mean().reset_index()
    pb.groupby(["protocol", "suite", "arm", "n"])[cols].mean().reset_index().to_csv(f"{out}/selected_items_difficulty_suite.csv", index=False)
    # (1) headline
    per, head = [], []
    for proto in ("topk", "family"):
        for arm in ("s3", "ctrl"):
            tt = {k: v for k, v in tabs.items() if k[0] == proto and k[3] == arm}
            if not tt: continue
            names = sorted({x for v in tt.values() for p in v for x in p[0]}); nid = {x: i for i, x in enumerate(names)}
            cell = {}
            for (pr, b, n, a), lst in tt.items():
                nm = np.concatenate([p[0] for p in lst]); sa = np.concatenate([p[1] for p in lst]); sb = np.concatenate([p[2] for p in lst])
                ids = np.array([nid[x] for x in nm]); cell[(b, n)] = (ids, sa, sb)
                idx = rng.integers(0, len(ids), size=(B, len(ids))); rr = np.sqrt(sa[idx].mean(1) / sb[idx].mean(1))
                per.append(dict(protocol=proto, arm=arm, benchmark=b, n=n, units=len(ids), rmse_arm=float(np.sqrt(sa.mean())), rmse_random_mean=float(np.sqrt(sb.mean())),
                                ratio=float(np.sqrt(sa.mean() / sb.mean())), lo=np.percentile(rr, 2.5), hi=np.percentile(rr, 97.5)))
            for suite in ("openllm", "helm"):
                sel_ = {k: v for k, v in cell.items() if (k[0] in OPENLLM) == (suite == "openllm") and k[1] in (50, 100)}
                if not sel_: continue
                e, lo, hi, se = m44.jb(list(sel_.values()), nid, rng, m44.stat_fun)
                head.append(dict(protocol=proto, suite=suite, arm=arm, benchmarks=len({k[0] for k in sel_}), geomean_rmse_ratio_to_random_mean=e, lo=lo, hi=hi, min_detectable_ratio=float(np.exp(-2.8 * se))))
    pd.DataFrame(per).to_csv(f"{out}/s3_ctrl_vs_random_per_benchmark.csv", index=False)
    pd.DataFrame(head).to_csv(f"{out}/s3_ctrl_vs_random_headline.csv", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:5])
