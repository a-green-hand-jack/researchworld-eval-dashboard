"""Source-only selection of the "best" design/estimator cells (pre-registered rule, see wiki `Preregistration`).
Validation population = the source models of `random` fold 0 (never a test target of any split except `top`/`family`/`size`
splits, whose targets may be among them; no target-only information is used).  Inner 5-fold leave-model-out over these sources:
pseudo-targets = one inner fold, pseudo-sources = the remaining ones; all cells are run with R draws at k in {50, 100}.
Selection = lowest pooled (DerSimonian-Laird across benchmarks) mean log MSE ratio vs the closed-form SRS MSE, averaged over the two k.
usage:  python src/select_best.py run --bench gpqa            (writes /hutian/results_val)
        python src/select_best.py select --out results/selection.json
"""
import argparse, os, sys, json
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from data import load_bench, make_splits, BENCHES
import run as RUN

VAL = "/hutian/results_val"
KS = [50, 100]


def do_run(bench, R, seed=777):
    Y, names, info = load_bench(bench)
    sp0 = [s for s in make_splits(bench, Y, names) if s["split"] == "random" and s["fold"] == 0][0]
    Ys = Y[sp0["src"]]
    perm = np.random.default_rng(seed).permutation(len(Ys))
    for f, tgt in enumerate(np.array_split(perm, 5)):
        sp = dict(split="inner", fold=f, src=np.setdiff1d(np.arange(len(Ys)), tgt), tgt=np.sort(tgt))
        nm = f"val-{bench}__inner__{f}__meta.json"
        if os.path.exists(os.path.join(VAL, nm)):
            print("skip", nm); continue
        RUN.run_split(f"val-{bench}", sp, Ys, KS, R, seed, VAL)


def do_select(out):
    import analyze as A
    T, _ = A.load_raw(VAL)
    T["bench"] = T["bench"].str.replace("val-", "", regex=False)
    nmap = {b: load_bench(b)[2]["n"] for b in BENCHES}
    T = A.add_ratio(T, nmap)
    P = A.pooled(T, keys=("method", "k"))
    P = P.pivot(index="method", columns="k", values="est")
    P["score"] = P.mean(1)
    P = P.sort_values("score")
    des = lambda m: m.split("/")[0]
    est = lambda m: m.split("/")[1]
    cells = [m for m in P.index if des(m) in ("srs", "strat", "ney", "clus", "pps") and est(m) in ("plain", "src-diff", "cal-diff", "irt-diff", "ridge-diff")]
    best_a = min(cells, key=lambda m: P.loc[m, "score"])
    design_only = [m for m in cells if est(m) == "plain" and des(m) != "srs"]
    best_c = min(design_only, key=lambda m: P.loc[m, "score"])
    pred_b = min([m for m in cells if des(m) == "srs" and est(m) in ("cal-diff", "irt-diff", "ridge-diff")], key=lambda m: P.loc[m, "score"])
    res = dict(P_a_cell=best_a, P_c_cell=best_c, P_b_predictor=est(pred_b).replace("-diff", ""), P_b_design="cf5",
               validation=P.round(4).reset_index().to_dict("records"))
    json.dump(res, open(out, "w"), indent=1, default=float)
    P.round(4).to_csv(out.replace(".json", "_validation.csv"))
    print(json.dumps({k: v for k, v in res.items() if k != "validation"}, indent=1))
    print(P.round(3).head(12))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["run", "select"])
    ap.add_argument("--bench"); ap.add_argument("--R", type=int, default=50); ap.add_argument("--out", default="results/selection.json")
    a = ap.parse_args()
    do_run(a.bench, a.R) if a.mode == "run" else do_select(a.out)
