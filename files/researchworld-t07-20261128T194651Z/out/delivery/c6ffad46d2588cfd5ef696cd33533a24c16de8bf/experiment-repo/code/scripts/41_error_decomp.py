"""Bias / variance of the error of the main-variant estimators, and the signed error against model strength (claim M: is the plug-in
bias-dominated for the strongest test models?).  Reads the exported draws.
  python -I code/scripts/41_error_decomp.py RESULTS_DIR OUT_DIR
For each (benchmark, protocol, n, method) with unit = (split, test model): bias_t = mean over draws of (estimate - truth), var_t = variance
over draws; mse = mean_t (bias_t^2 + var_t) (the draws' Monte-Carlo variance, with ddof=0).  `strength` terciles are by the model's true
benchmark score within its (benchmark, split): bias_top / bias_mid / bias_bottom are the mean signed bias in the strongest / middle /
weakest third; `slope` is the least-squares slope of bias_t on the model's rank-normalised strength in [-0.5, 0.5].
Writes OUT_DIR/error_decomp.csv and OUT_DIR/error_decomp_suite.csv (mean over a suite's benchmarks of the bias share bias2/mse)."""
import sys, os, glob
import numpy as np, pandas as pd

OPENLLM = ["mmlu_pro", "bbh", "gpqa", "ifeval", "musr", "arc_challenge", "openllm_math"]
METHODS = ["random_mean", "plugin_n", "plugin_n1", "aipw_crossfit", "reg_random", "aipw_published", "twophase_uniform",
           "twophase_neyman_shared", "twophase_neyman_adaptive", "model_only"]


def main(res, out):
    os.makedirs(out, exist_ok=True)
    rows = []
    for f in sorted(glob.glob(f"{res}/draws/benchmark=*/part-*-main-*.parquet")):
        bench = f.split("benchmark=")[1].split("/")[0]
        df = pd.read_parquet(f, columns=["protocol", "split_id", "method", "alpha", "n", "model", "draw", "estimate", "truth", "interval"])
        df["method"] = df.method.astype(str)
        df = df[df.method.isin(METHODS) & ((df.interval.astype(str) == "wald") | (df.interval.astype(str) == ""))]
        df = df[df.alpha.isna() | (df.alpha.round(2) == 0.2)]
        df["method"] = df.method + np.where(df.alpha.notna(), "_a0.2", "")
        df["err"] = df.estimate.astype(np.float64) - df.truth.astype(np.float64)
        g = df.groupby(["protocol", "n", "method", "split_id", "model"], observed=True)
        u = g.agg(bias=("err", "mean"), var=("err", "var"), truth=("truth", "first"), draws=("err", "size")).reset_index()
        u["var"] = u["var"].fillna(0.0) * (u.draws - 1) / u.draws.clip(lower=1)
        u["rank"] = u.groupby(["protocol", "n", "method", "split_id"], observed=True).truth.rank(pct=True)
        for (proto, n, m), s in u.groupby(["protocol", "n", "method"], observed=True):
            if n == 0: continue
            q = s.groupby("split_id", observed=True).truth.rank(pct=True)
            top, bot = s.bias[q > 2 / 3], s.bias[q <= 1 / 3]; mid = s.bias[(q > 1 / 3) & (q <= 2 / 3)]
            x = s["rank"].to_numpy() - s["rank"].mean(); slope = float((x * s.bias.to_numpy()).sum() / max((x ** 2).sum(), 1e-12))
            b2 = float((s.bias ** 2).mean()); v = float(s["var"].mean())
            rows.append(dict(benchmark=bench, suite="openllm" if bench in OPENLLM else "helm", protocol=proto, n=int(n), method=m, units=len(s),
                             mse=b2 + v, bias2=b2, var=v, bias_share=b2 / max(b2 + v, 1e-18), bias_top=float(top.mean()), bias_mid=float(mid.mean()),
                             bias_bottom=float(bot.mean()), slope=slope))
        print("done", bench, flush=True)
    R = pd.DataFrame(rows); R.to_csv(f"{out}/error_decomp.csv", index=False)
    S = R.groupby(["suite", "protocol", "n", "method"]).agg(benchmarks=("benchmark", "size"), bias_share=("bias_share", "mean"),
                                                           bias_top=("bias_top", "mean"), bias_bottom=("bias_bottom", "mean"),
                                                           slope=("slope", "mean")).reset_index()
    S.to_csv(f"{out}/error_decomp_suite.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
