#!/usr/bin/env python3
"""Aggregate raw cell predictions into the tidy result files (results/tidy/*.csv).

  cells.csv        benchmark x split x S x k x method x metric (family-bootstrap CI)
  contrasts.csv    paired contrasts at benchmark and group level (family bootstrap, Holm)
  decision.csv     pre-registered decision rules at the headline cell
  by_distance.csv  error by target accuracy gap to the sources
  bias_variance.csv  SRS / SADE w=0 / tuned / w=1 and the oracle skyline
  datasummary.csv  T1
  coverage.csv     empirical coverage of the stated 95% intervals

usage: aggregate.py [--raw DIR] [--out DIR] [--B 300] [--B_head 2000] [--pilot]
"""
import argparse, os, sys, glob, json, zlib
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bpred import analysis as A, data, runner

COMPONENT = {
    "SRS": "SRS + sample mean", "STRAT": "stratified(source difficulty) + stratified mean",
    "SRS_CAL_ISO": "SRS + isotonic source calibration", "SRS_CAL_LIN": "SRS + linear source calibration",
    "SRC_MEAN": "no target data: mean of sources", "KNN_PLAIN": "kNN over sources (plain)",
    "KNN_ADJ": "kNN over sources (adjusted)", "BESTK": "best-k items from sources + ridge",
    "AP": "Anchor Points (adapted)", "TINY_PIRT": "tinyBenchmarks-style p-IRT", "TINY_GP": "tinyBenchmarks-style gp-IRT",
    "TINY_TUNED": "tinyBenchmarks-style, lambda tuned", "METABENCH": "metabench-style (adapted)",
    "ASSESSOR": "assessor (adapted)", "SRS_IRT": "SRS + IRT imputation (w=0)", "SRS_DIFF": "SRS + shrunken difference est.",
    "SADE": "SADE (primary)", "SADE_W0": "SADE w=0", "SADE_W1": "SADE w=1 (design-unbiased)",
    "SADE_SEL_MEAN": "SADE selection + sample mean", "SADE_SEL_HT": "SADE selection + HT mean",
    "ORACLE_IRT_D1": "skyline: IRT D=1 ability from all target answers",
    "ORACLE_IRT_D3": "skyline: IRT D=3 ability from all target answers",
}
SKYLINE = {"ORACLE_IRT_D1", "ORACLE_IRT_D3"}
PRIMARY = {"SADE", "SRS", "SRS_CAL_ISO", "SRC_MEAN", "TINY_GP", "AP", "SADE_SEL_MEAN", "SRS_DIFF"}
LOW = {"gpqa", "musr", "openllm_math"}
# contrast name -> (A, B, metric set); A is the primary SADE; C2's rank reference is SRS_CAL_ISO
CONTRASTS = {
    "C1_SADE_vs_SRS": ("SADE", "SRS", ("MAE", "TAU")),
    "C2_SADE_vs_SRCMEAN": ("SADE", "SRC_MEAN", ("MAE",)),
    "C2r_SADE_vs_SRSCAL": ("SADE", "SRS_CAL_ISO", ("TAU",)),
    "C3a_SADE_vs_TINYGP": ("SADE", "TINY_GP", ("MAE", "TAU")),
    "C3b_SADE_vs_AP": ("SADE", "AP", ("MAE", "TAU")),
    "C4a_SADE_vs_SELMEAN": ("SADE", "SADE_SEL_MEAN", ("MAE", "TAU")),
    "C4b_SADE_vs_SRSDIFF": ("SADE", "SRS_DIFF", ("MAE", "TAU")),
}
# exploratory contrasts (flagged exploratory=1, Holm within their own family, so the primary rows are unaffected);
# LOGESS = difference of log ESS ratio (= log of the ratio of ESS ratios; group level: log of the geometric-mean ratio)
CONTRASTS_X = {
    "X0_SADE_vs_SRS_ess": ("SADE", "SRS", ("LOGESS",)),
    "X1_SADE_vs_BESTK": ("SADE", "BESTK", ("MAE", "TAU", "LOGESS")),
    "X2_BESTK_vs_SRS": ("BESTK", "SRS", ("MAE", "TAU", "LOGESS")),
    "X3_BESTK_vs_SRSCAL": ("BESTK", "SRS_CAL_ISO", ("TAU",)),
    "X4_SRSDIFF_vs_SRS_ess": ("SRS_DIFF", "SRS", ("LOGESS",)),
    "X5_SADE_vs_TINYGP_ess": ("SADE", "TINY_GP", ("LOGESS",)),
    "X6_SADE_vs_AP_ess": ("SADE", "AP", ("LOGESS",)),
}
ALLC = {**{k: v + (0,) for k, v in CONTRASTS.items()}, **{k: v + (1,) for k, v in CONTRASTS_X.items()}}
RVB_METHODS = ("SADE", "SRS_CAL_ISO", "BESTK", "SRS_DIFF", "SRS")   # random-split vs family-blocked contrast
RVB_KS = (10, 50)
FULLRANK = PRIMARY | {"BESTK"}                                   # methods whose headline rank metrics use the full bootstrap
HEAD = ("interp", "all", 50)


def mval(d, met):
    """metric array of a bench_stats entry; None if absent."""
    if met == "LOGESS":
        return np.log(d["ESS_RATIO"]) if "ESS_RATIO" in d else None
    return d.get(met)


def method_list(cells):
    return cells.methods() + [m for m in {k.split("__k")[0] for k in cells.parts[0]["z"] if k.startswith("ORACLE")}]


ACCM = set(COMPONENT) - {"SRC_MEAN"}   # pairwise-accuracy metrics for every method with a defined ranking


def bench_stats(cells, methods, ks, C, fam_index, rank=True, brank=200, full_rank_ks=()):
    """{(method,k): {metric: (B+1,) array, 'TIE':float, 'SPEARMAN':float}} for one benchmark."""
    W = A.weights_for(cells, fam_index, C)
    Wr = [w[:, :brank + 1] for w in W]
    out = {}
    N = cells.N
    for m in methods:
        for k in ks:
            if f"{m}__k{k}" not in cells.parts[0]["z"]:
                continue
            d = {}
            e = A.pooled_error_metrics(cells, m, k, W)
            cap = N / k
            d["MAE"], d["RMSE"], d["BIAS"] = e["MAE"], e["RMSE"], e["BIAS"]
            d["ESS_RATIO"] = np.minimum(e["ESS_RATIO"], cap)
            d["ESS_TRUNC"] = float(np.mean(e["ESS_TRUNC"][:1]))
            if rank and m not in ("SRC_MEAN",):
                r = A.rank_metrics(cells, m, k, (W if (k in full_rank_ks and m in FULLRANK) else Wr), min_T=10, acc_metrics=m in ACCM)
                if r is not None:
                    d["TAU"], d["TIE"] = r["TAU"], r["TIE_FRAC"]
                    for key in ("CLOSE_ACC", "TOP_ACC"):
                        if key in r:
                            d[key] = r[key]
                    d["SPEARMAN"] = A.spearman_point(cells, m, k)
            out[(m, k)] = d
    return out, W


def sd(*t):
    return zlib.crc32('|'.join(map(str, t)).encode()) & 0x7FFFFFFF


def ci(a):
    return float(np.nanquantile(a[1:], 0.025)), float(np.nanquantile(a[1:], 0.975))


def pval(d):
    b = d[1:]
    b = b[np.isfinite(b)]
    if len(b) == 0:
        return np.nan
    return min(1.0, 2 * (min((b <= 0).sum(), (b >= 0).sum()) + 1) / (len(b) + 1))


def holm(p):
    p = np.asarray(p, float)
    o = np.argsort(p)
    adj = np.empty_like(p)
    run = 0
    n = len(p)
    for i, j in enumerate(o):
        run = max(run, (n - i) * p[j])
        adj[j] = min(1.0, run)
    return adj


BV_VARIANTS = (('SRS', 'SRS'), ('w=0', 'SADE_W0'), ('tuned', 'SADE'), ('w=1', 'SADE_W1'),
               ('SRS_DIFF', 'SRS_DIFF'), ('skyline', 'ORACLE_IRT_D1'))
DIST_EDGES = [-1, -0.10, -0.03, 0.03, 0.10, 1]
DIST_METHODS = ("SRS", "SRS_CAL_ISO", "SADE", "SRS_DIFF", "TINY_GP", "BESTK", "KNN_PLAIN", "ORACLE_IRT_D1")


def dist_stats(cl, accs, C, fi):
    """(k, method, bin) -> (n_targets, MAE replicates, ESS-ratio replicates) for the signed gap between a target's accuracy
    and the median source accuracy, under the family counts C (replicate 0 = data)."""
    W = A.weights_for(cl, fi, C)
    gaps = [p["z"]["truth"] - np.median(accs[p["z"]["src"]]) for p in cl.parts]
    out = {}
    for k in cl.ks():
        for m in DIST_METHODS:
            if f"{m}__k{k}" not in cl.parts[0]["z"]:
                continue
            for lo_e, hi_e in zip(DIST_EDGES[:-1], DIST_EDGES[1:]):
                Wm = [w * ((g >= lo_e) & (g < hi_e))[:, None] for w, g in zip(W, gaps)]
                nt = int(sum(((g >= lo_e) & (g < hi_e)).sum() for g in gaps))
                if nt < 3:
                    continue
                e = A.pooled_error_metrics(cl, m, k, Wm)
                out[(k, m, lo_e, hi_e)] = (nt, e["MAE"], np.minimum(e["ESS_RATIO"], cl.N / k))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=A.RAW)
    ap.add_argument("--out", default="results/tidy")
    ap.add_argument("--B", type=int, default=300)
    ap.add_argument("--B_head", type=int, default=2000)
    ap.add_argument("--B_rvb", type=int, default=1000)
    ap.add_argument("--benches", nargs="*", default=data.ALL)
    ap.add_argument("--pilot", action="store_true", help="mark outputs as pilot (incomplete grid)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cell_rows, con_rows, dist_rows, bv_rows, cov_rows, sum_rows, dec_rows = [], [], [], [], [], [], []

    # inventory of (bench, split, S)
    inv = {}
    for b in a.benches:
        for f in glob.glob(os.path.join(a.raw, b, "*_p*.npz")):
            base = os.path.basename(f)
            if base.endswith(".tmp.npz"):
                continue
            sp, S = base.rsplit("_p", 1)[0].split("_S")
            inv.setdefault((b, sp, S), []).append(f)
    DATA = {b: data.load(b) for b in {k[0] for k in inv}}
    groups = {}
    for b in a.benches:
        groups.setdefault(data.GROUP[b], []).append(b)

    # --- per (split,S): benchmark-level stats with benchmark universe, group-level with group universe
    for (sp, S) in sorted({(k[1], k[2]) for k in inv}):
        stats_b, stats_g, W_b, cellsd = {}, {}, {}, {}
        for b in a.benches:
            if (b, sp, S) not in inv:
                continue
            cl = A.Cells(b, sp, S, raw=a.raw)
            cellsd[b] = cl
        if not cellsd:
            continue
        for b, cl in cellsd.items():
            meths = cl.methods() + sorted({k.split("__k")[0] for k in cl.parts[0]["z"] if k.startswith("ORACLE")})
            ks = cl.ks()
            fu = cl.fams()
            Bn = a.B_head if (sp, S) == HEAD[:2] else a.B
            C = A.fam_counts(fu, Bn, seed=sd(b, sp, S))
            st, W = bench_stats(cl, meths, ks, C, {f: i for i, f in enumerate(fu)}, full_rank_ks=(HEAD[2],) if (sp, S) == HEAD[:2] else ())
            stats_b[b] = st
            W_b[b] = W
            n_t = int(sum(cl.n_targets()))
            n_td = int(len({int(t) for p in cl.parts for t in p["z"]["tgt"]}))
            # ------------- cells
            for (m, k), d in st.items():
                for met in ("MAE", "RMSE", "BIAS", "ESS_RATIO", "TAU", "CLOSE_ACC", "TOP_ACC", "SPEARMAN", "TIE"):
                    if met not in d:
                        continue
                    v = d[met]
                    if np.ndim(v) == 0:
                        val, lo, hi = float(v), np.nan, np.nan
                    else:
                        val = float(v[0]); lo, hi = ci(v)
                    flag = "ok"
                    if met == "ESS_RATIO" and d["ESS_TRUNC"] > 0:
                        flag = "ess_truncated"
                    cell_rows.append(dict(level="benchmark", benchmark=b, group=data.GROUP[b], split=sp, S=S, k=k, method=m,
                                          component=COMPONENT.get(m, m), metric=met, value=val, ci_lo=lo, ci_hi=hi,
                                          n_targets=n_t, n_targets_distinct=n_td, n_families=len(fu), n_benchmarks=1, n_draws=cl.parts[0]["meta"]["R_final"],
                                          n_partitions=len(cl), flag=flag, n_boot=(len(v) - 1 if np.ndim(v) else 0),
                                          exploratory=int(m not in PRIMARY), skyline=int(m in SKYLINE)))
            # T1 / datasummary only for the headline split once
            if (sp, S) == HEAD[:2]:
                dd = DATA[b]
                acc = dd["X"].mean(1)
                tie = {k: st[("SRS", k)]["TIE"] for k in ks if ("SRS", k) in st and "TIE" in st[("SRS", k)]}
                sum_rows.append(dict(benchmark=b, group=data.GROUP[b], N=cl.N, S_all=int(np.mean([p["meta"]["n_src"] for p in cl.parts])),
                                     n_models_unique=dd["X"].shape[0], n_families=int(len(set(dd["fam"]))),
                                     n_targets_mean=float(np.mean(cl.n_targets())), acc_min=float(acc.min()), acc_max=float(acc.max()),
                                     acc_sd=float(acc.std()), low_signal=int(b in LOW), n_dup_rows=dd["n_dup"],
                                     n_all_zero_items=int((dd["X"].sum(0) == 0).sum()), has_model_names=int(dd["has_names"]),
                                     tie_fraction_at_k=json.dumps({str(k): round(v, 4) for k, v in tie.items()})))
        # group level, with a shared family universe over the benchmarks of the group
        for g, bl in groups.items():
            bl = [b for b in bl if b in cellsd]
            if not bl:
                continue
            fu = sorted({f for b in bl for f in cellsd[b].fams()})
            fi = {f: i for i, f in enumerate(fu)}
            Bn = a.B_head if (sp, S) == HEAD[:2] else a.B
            C = A.fam_counts(fu, Bn, seed=sd(g, sp, S))
            sg = {}
            for b in bl:
                cl = cellsd[b]
                meths = sorted({m for (m, k) in stats_b[b]})
                sg[b], _ = bench_stats(cl, meths, cl.ks(), C, fi, full_rank_ks=(HEAD[2],) if (sp, S) == HEAD[:2] else ())
            stats_g[g] = (bl, sg, Bn, len(fu))
            # group-level cells: error metrics, rank metrics = equal-weight mean over the group's benchmarks of the benchmark value
            # (per bootstrap replicate, so the CI is the paired family bootstrap); ESS ratio = geometric mean over benchmarks
            n_t_g = int(sum(sum(cellsd[b].n_targets()) for b in bl))
            n_td_g = int(sum(len({int(t) for p in cellsd[b].parts for t in p["z"]["tgt"]}) for b in bl))
            base = dict(level="group", benchmark=g, group=g, split=sp, S=S, n_targets=n_t_g, n_targets_distinct=n_td_g, n_families=len(fu), n_benchmarks=len(bl),
                        n_draws=cellsd[bl[0]].parts[0]["meta"]["R_final"], n_partitions=min(len(cellsd[b]) for b in bl), n_boot=Bn)
            for (m, k) in sorted({key for b in bl for key in sg[b]}):
                if not all((m, k) in sg[b] for b in bl):
                    continue
                for met in ("MAE", "RMSE", "BIAS", "ESS_RATIO", "TAU", "CLOSE_ACC", "TOP_ACC", "SPEARMAN"):
                    ds = [sg[b][(m, k)] for b in bl]
                    row = dict(base, k=k, method=m, component=COMPONENT.get(m, m), metric=met, exploratory=int(m not in PRIMARY),
                               skyline=int(m in SKYLINE))
                    if not all(met in d for d in ds):
                        if met not in ("MAE", "RMSE", "BIAS", "ESS_RATIO"):
                            cell_rows.append(dict(row, value=np.nan, ci_lo=np.nan, ci_hi=np.nan, flag="rank_undefined"))
                        continue
                    if met == "SPEARMAN":
                        val, lo, hi = float(np.mean([d[met] for d in ds])), np.nan, np.nan
                    else:
                        if len({len(d[met]) for d in ds}) != 1:
                            continue
                        arr = np.array([d[met] for d in ds])
                        agg = np.exp(np.mean(np.log(arr), 0)) if met == "ESS_RATIO" else np.mean(arr, 0)
                        val = float(agg[0]); lo, hi = ci(agg)
                    flag = "ess_truncated" if met == "ESS_RATIO" and any(d["ESS_TRUNC"] > 0 for d in ds) else "ok"
                    cell_rows.append(dict(row, value=val, ci_lo=lo, ci_hi=hi, flag=flag, n_boot=(len(agg) - 1 if met != "SPEARMAN" else 0)))
            # group-level bias-variance (equal-weight mean over the group's benchmarks, per replicate) and distance bins
            for k in sorted({k for b in bl for (_, k) in sg[b]}):
                for var, m in BV_VARIANTS:
                    ds = [sg[b].get((m, k)) for b in bl]
                    if any(d is None for d in ds):
                        continue
                    row = dict(level="group", benchmark=g, group=g, split=sp, S=S, k=k, variant=var, method=m, n_families=len(fu),
                               n_benchmarks=len(bl), n_boot=Bn)
                    for met in ("BIAS", "RMSE", "MAE"):
                        agg = np.mean([d[met] for d in ds], 0)
                        row[met.lower()] = float(agg[0]); row[met.lower() + "_lo"], row[met.lower() + "_hi"] = ci(agg)
                    bv_rows.append(row)
            Cd = A.fam_counts(fu, a.B, seed=sd(g, sp, S, "dist"))
            dg = {b: dist_stats(cellsd[b], DATA[b]["X"].mean(1), Cd, fi) for b in bl}
            for key in sorted({key for b in bl for key in dg[b]}):
                have = [b for b in bl if key in dg[b]]
                k, m, lo_e, hi_e = key
                mae = np.mean([dg[b][key][1] for b in have], 0)
                v = np.exp(np.mean([np.log(dg[b][key][2]) for b in have], 0))
                dist_rows.append(dict(level="group", benchmark=g, group=g, split=sp, S=S, k=k, method=m, bin_lo=lo_e, bin_hi=hi_e,
                                      n_targets=sum(dg[b][key][0] for b in have), n_benchmarks=len(have), n_boot=a.B,
                                      MAE=float(mae[0]), MAE_lo=ci(mae)[0], MAE_hi=ci(mae)[1], ESS_ratio=float(v[0]),
                                      ESS_lo=ci(v)[0], ESS_hi=ci(v)[1]))
        # ------------- contrasts
        for g, (bl, sg, Bn, nf) in stats_g.items():
            ks = sorted({k for b in bl for (_, k) in sg[b]})
            for cname, (mA, mB, mets, expl) in ALLC.items():
                for k in ks:
                    for met in mets:
                        per = {}
                        for b in bl:
                            dA, dB = sg[b].get((mA, k)), sg[b].get((mB, k))
                            if dA is None or dB is None or mval(dA, met) is None or mval(dB, met) is None:
                                continue
                            per[b] = mval(dA, met) - mval(dB, met)
                        # benchmark-level rows come from the benchmark-universe bootstrap
                        for b in bl:
                            dA, dB = stats_b[b].get((mA, k)), stats_b[b].get((mB, k))
                            if dA is None or dB is None or mval(dA, met) is None or mval(dB, met) is None:
                                continue
                            d = mval(dA, met) - mval(dB, met)
                            lo, hi = ci(d)
                            con_rows.append(dict(level="benchmark", benchmark_or_group=b, group=g, split=sp, S=S, k=k,
                                                 contrast=cname, metric=met, diff=float(d[0]), ci_lo=lo, ci_hi=hi, p_raw=pval(d),
                                                 n_families=len(cellsd[b].fams()), n_boot=len(d) - 1, exploratory=expl))
                        if len(per) == len(bl) and per:
                            d = np.mean([per[b] for b in bl], 0)
                            lo, hi = ci(d)
                            con_rows.append(dict(level="group", benchmark_or_group=g, group=g, split=sp, S=S, k=k, contrast=cname,
                                                 metric=met, diff=float(d[0]), ci_lo=lo, ci_hi=hi, p_raw=pval(d), n_families=nf,
                                                 n_boot=len(d) - 1, exploratory=expl))
            # decision rules at group level (every k; the headline is read at k=50)
            for k in ks:
                for mname in ("SADE", "SRS_CAL_ISO", "SRS_DIFF", "SADE_SEL_MEAN"):
                    vals = [sg[b].get((mname, k), {}).get("ESS_RATIO") for b in bl]
                    if any(v is None for v in vals):
                        continue
                    lg = np.mean([np.log(v) for v in vals], 0)
                    lo, hi = ci(lg)
                    dec_rows.append(dict(level="group", benchmark_or_group=g, split=sp, S=S, k=k, method=mname,
                                         ess_ratio_geomean=float(np.exp(lg[0])), ci_lo=float(np.exp(lo)), ci_hi=float(np.exp(hi)),
                                         rule_reliable_gain=int(np.exp(lo) > 1 and np.exp(lg[0]) >= 1.25), n_families=nf, n_boot=Bn))
                    if mname == "SADE":
                        tA = [sg[b].get(("SADE", k), {}).get("TAU") for b in bl]
                        tB = [sg[b].get(("SRS_CAL_ISO", k), {}).get("TAU") for b in bl]
                        if all(x is not None for x in tA + tB):
                            d = np.mean([x - y for x, y in zip(tA, tB)], 0)
                            lo, hi = ci(d)
                            dec_rows.append(dict(level="group", benchmark_or_group=g, split=sp, S=S, k=k,
                                                 method="SADE_minus_SRSCAL_tau", ess_ratio_geomean=np.nan, ci_lo=lo, ci_hi=hi,
                                                 diff=float(d[0]), rule_reliable_gain=int(lo > 0 and d[0] >= 0.05),
                                                 n_families=nf, n_boot=Bn, baseline="SRS_CAL_ISO"))
        # ------------- bias-variance / by distance / coverage per benchmark
        for b, cl in cellsd.items():
            st = stats_b[b]
            dd = DATA[b]
            accs = dd["X"].mean(1)
            for k in cl.ks():
                for var, m in BV_VARIANTS:
                    d = st.get((m, k))
                    if d is None:
                        continue
                    row = dict(level="benchmark", benchmark=b, group=data.GROUP[b], split=sp, S=S, k=k, variant=var, method=m,
                               n_families=len(cl.fams()), n_benchmarks=1, n_boot=len(d["MAE"]) - 1)
                    for met in ("BIAS", "RMSE", "MAE"):
                        row[met.lower()] = float(d[met][0]); row[met.lower() + "_lo"], row[met.lower() + "_hi"] = ci(d[met])
                    bv_rows.append(row)
            # distance bins: gap = target accuracy - median source accuracy, signed
            fu = cl.fams()
            Cd = A.fam_counts(fu, a.B, seed=sd(b, sp, S, "dist"))
            for (k, m, lo_e, hi_e), (nt, mae, v) in dist_stats(cl, accs, Cd, {f: i for i, f in enumerate(fu)}).items():
                dist_rows.append(dict(level="benchmark", benchmark=b, group=data.GROUP[b], split=sp, S=S, k=k, method=m, bin_lo=lo_e,
                                      bin_hi=hi_e, n_targets=nt, n_benchmarks=1, n_boot=a.B, MAE=float(mae[0]), MAE_lo=ci(mae)[0],
                                      MAE_hi=ci(mae)[1], ESS_ratio=float(v[0]), ESS_lo=ci(v)[0], ESS_hi=ci(v)[1]))
            # coverage of stated intervals (SRS t-interval, SADE / SADE_W1 / SRS_DIFF Wald around the estimate)
            for k in cl.ks():
                for m in ("SRS", "SRS_DIFF", "SADE", "SADE_W1"):
                    key, kv = f"{m}__k{k}", f"{m}__k{k}__var"
                    if kv not in cl.parts[0]["z"]:
                        continue
                    hit, wid, cnt = 0.0, 0.0, 0
                    for p in cl.parts:
                        z = p["z"]
                        est, var, tr = z[key].astype(float), z[kv].astype(float), z["truth"].astype(float)
                        se = np.sqrt(np.maximum(var, 0))
                        zq = 1.96
                        h = np.abs(est - tr[None]) <= zq * se
                        hit += h.mean(0).sum(); wid += (2 * zq * se).mean(0).sum(); cnt += h.shape[1]
                    cov_rows.append(dict(benchmark=b, split=sp, S=S, k=k, method=m, coverage=hit / cnt, mean_width=wid / cnt,
                                         n_targets=cnt, exploratory=1))

    # --- paired random-split vs family-blocked contrast (same family multiplicities in both splits; S = all)
    for g, bl in groups.items():
        for S in ("all",):
            bl2 = [b for b in bl if (b, "interp", S) in inv and (b, "interp_random", S) in inv]
            if not bl2:
                continue
            cl = {(b, sp): A.Cells(b, sp, S, raw=a.raw) for b in bl2 for sp in ("interp", "interp_random")}
            fu = sorted({f for c in cl.values() for f in c.fams()})
            fi = {f: i for i, f in enumerate(fu)}
            Bn = a.B_rvb
            C = A.fam_counts(fu, Bn, seed=sd(g, "rvb", S))
            st = {key: bench_stats(c, [m for m in RVB_METHODS if m in c.methods()], [k for k in RVB_KS if k in c.ks()], C, fi,
                                   full_rank_ks=(HEAD[2],))[0] for key, c in cl.items()}
            for m in RVB_METHODS:
                for k in RVB_KS:
                    for met in ("MAE", "TAU", "LOGESS"):
                        per = {}
                        for b in bl2:
                            dr, db = st[(b, "interp_random")].get((m, k)), st[(b, "interp")].get((m, k))
                            if dr is None or db is None or mval(dr, met) is None or mval(db, met) is None:
                                continue
                            per[b] = mval(dr, met) - mval(db, met)
                        if len(per) == len(bl2) and per:
                            d = np.mean([per[b] for b in bl2], 0)
                            lo, hi = ci(d)
                            con_rows.append(dict(level="group", benchmark_or_group=g, group=g, split="interp_random_minus_interp", S=S, k=k,
                                                 contrast=f"R_{m}_random_minus_blocked", metric=met, diff=float(d[0]), ci_lo=lo, ci_hi=hi,
                                                 p_raw=pval(d), n_families=len(fu), n_boot=Bn, exploratory=1))

    pd_ = pd.DataFrame
    cells = pd_(cell_rows); con = pd_(con_rows); dec = pd_(dec_rows)
    if len(con):
        # Holm: family = contrast x metric of one (level, group, split, S, k) cell; benchmarks within group per contrast
        con["p_holm"] = np.nan
        for _, idx in con[con.level == "group"].groupby(["benchmark_or_group", "split", "S", "k", "exploratory"]).groups.items():
            con.loc[idx, "p_holm"] = holm(con.loc[idx, "p_raw"].values)
        for _, idx in con[con.level == "benchmark"].groupby(["group", "split", "S", "k", "contrast", "metric"]).groups.items():
            con.loc[idx, "p_holm"] = holm(con.loc[idx, "p_raw"].values)

    # --- headline summary (group level, family-blocked, S = all): the baselines of the claims in one place
    HS_M = ("SRS", "SRS_CAL_ISO", "SRC_MEAN", "TINY_GP", "AP", "SRS_DIFF", "SADE", "BESTK")
    hs = cells[(cells.level == "group") & (cells.split == "interp") & (cells.S == "all") & cells.method.isin(HS_M)
               & cells.metric.isin(["MAE", "TAU", "ESS_RATIO"])]
    # --- cases below SRS at the benchmark level (the group geometric mean can hide them), family-blocked, S = all
    bl_rows = []
    if len(con):
        cb = con[(con.level == "benchmark") & (con.split == "interp") & (con.S == "all")]
        for meth, (cm, cl_, ct_) in {"SADE": ("C1_SADE_vs_SRS", "X0_SADE_vs_SRS_ess", "C1_SADE_vs_SRS"),
                                     "BESTK": ("X2_BESTK_vs_SRS", "X2_BESTK_vs_SRS", "X2_BESTK_vs_SRS")}.items():
            for (b, k), _ in cb[cb.contrast.isin([cm, cl_])].groupby(["benchmark_or_group", "k"]):
                def pick(cn, met):
                    r = cb[(cb.benchmark_or_group == b) & (cb.k == k) & (cb.contrast == cn) & (cb.metric == met)]
                    return r.iloc[0] if len(r) else None
                e, m_, t_ = pick(cl_, "LOGESS"), pick(cm, "MAE"), pick(ct_, "TAU")
                if e is None or m_ is None:
                    continue
                row = dict(benchmark=b, group=data.GROUP[b], k=k, method=meth, split="interp", S="all",
                           log_ess_ratio_diff_vs_SRS=e["diff"], log_ess_lo=e["ci_lo"], log_ess_hi=e["ci_hi"],
                           ess_ratio_over_SRS=float(np.exp(e["diff"])), ess_ratio_over_SRS_lo=float(np.exp(e["ci_lo"])),
                           ess_ratio_over_SRS_hi=float(np.exp(e["ci_hi"])),
                           mae_diff_vs_SRS=m_["diff"], mae_lo=m_["ci_lo"], mae_hi=m_["ci_hi"],
                           tau_diff_vs_SRS=(t_["diff"] if t_ is not None else np.nan), tau_lo=(t_["ci_lo"] if t_ is not None else np.nan),
                           tau_hi=(t_["ci_hi"] if t_ is not None else np.nan),
                           below_SRS_point=int(e["diff"] < 0), below_SRS_ci=int(e["ci_hi"] < 0), above_SRS_ci=int(e["ci_lo"] > 0),
                           n_boot=int(e["n_boot"]))
                bl_rows.append(row)
    tag = "pilot" if a.pilot else "final"
    for name, df in (("cells", cells), ("contrasts", con), ("decision", dec), ("by_distance", pd_(dist_rows)),
                     ("bias_variance", pd_(bv_rows)), ("datasummary", pd_(sum_rows)), ("coverage", pd_(cov_rows)),
                     ("headline_summary", hs), ("below_srs", pd_(bl_rows))):
        if len(df):
            df.insert(0, "status", tag)
            df.to_csv(os.path.join(a.out, name + ".csv"), index=False)
        print(name, len(df))


if __name__ == "__main__":
    main()
