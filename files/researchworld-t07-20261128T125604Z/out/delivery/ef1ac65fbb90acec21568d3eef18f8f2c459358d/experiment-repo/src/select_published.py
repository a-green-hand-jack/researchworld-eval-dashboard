"""Source-only selection of the "best published method" (same validation population and rule as select_best.py).
Validation population = the source models of `random` fold 0, inner 5-fold leave-model-out (same permutation seed as select_best.py);
every published method is run at k in {50, 100}; selection = lowest pooled (DerSimonian-Laird across benchmarks) mean log MSE ratio vs the
closed-form SRS MSE, averaged over the two k.  The rule uses no target model of any test split other than the `top`/`family`/`size` splits' targets
that already belong to the random-fold-0 sources (as for the design selection).
usage:  python src/select_published.py run --bench gpqa        (writes /hutian/results_val_pub)
        python src/select_published.py select --out results/selection_published.json
"""
import argparse, os, sys, json
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from data import load_bench, make_splits, BENCHES
import run_published as RP

VAL = "/hutian/results_val_pub"
KS = [50, 100]


def do_run(bench, seed=777):
    os.makedirs(VAL, exist_ok=True)
    Y, names, info = load_bench(bench)
    sp0 = [s for s in make_splits(bench, Y, names) if s["split"] == "random" and s["fold"] == 0][0]
    Ys = Y[sp0["src"]]
    perm = np.random.default_rng(seed).permutation(len(Ys))
    for f, tgt in enumerate(np.array_split(perm, 5)):
        sp = dict(split="inner", fold=f, src=np.setdiff1d(np.arange(len(Ys)), tgt), tgt=np.sort(tgt))
        if os.path.exists(os.path.join(VAL, f"val-{bench}__inner__{f}__pub__meta.json")):
            print("skip", bench, f); continue
        RP.run_split(f"val-{bench}", sp, Ys, KS, list(RP.METHODS), 0, VAL)


def do_select(out):
    import analyze as A
    T, _ = A.load_raw(VAL)
    T["bench"] = T["bench"].str.replace("val-", "", regex=False)
    nmap = {b: load_bench(b)[2]["n"] for b in BENCHES}
    T = A.add_ratio(T, nmap)
    T = T[T["design"] == "pub"]
    P = A.pooled(T, keys=("method", "k")).pivot(index="method", columns="k", values="est")
    P["score"] = P[KS].mean(1)
    P = P.sort_values("score")
    best = P.index[0]
    json.dump(dict(best_published=best.split("/")[-1], rule="lowest mean over k in {50,100} of pooled log MSE ratio vs SRS, source-only inner 5-fold validation",
                   validation=P.round(4).reset_index().to_dict("records")), open(out, "w"), indent=1, default=float)
    P.round(4).to_csv(out.replace(".json", "_validation.csv"))
    print(P.round(3))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["run", "select"])
    ap.add_argument("--bench"); ap.add_argument("--out", default="results/selection_published.json")
    a = ap.parse_args()
    do_run(a.bench) if a.mode == "run" else do_select(a.out)
