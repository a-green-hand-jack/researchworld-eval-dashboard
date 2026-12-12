"""Release tables for the paper and the figure generators (results/release/*.csv), built from results/raw and results/tables.
price.csv, cost_to_rank.csv, conditions.csv, solver_validation.csv, provenance.csv (gain_scale.csv: gain_scale.py; flip_*.csv: h2_release.py;
scorecard.csv: scorecard.py).  Conventions:
* I_star_median: median over the *feasible* targets of the exact optimum (verified by re-ranking); infeasible_frac = share of targets with no attack under the ceiling.
* CIs: percentile bootstrap (1000 draws, seed 20261125) of the median over targets; top sets resample blocks of 10 status ranks, 'random' resamples targets.
* *_over_gain_*: max_j delta_j / (median | 95th-percentile observed fine-tune gain on task j) of the cheapest attack (OLL, score space; median over targets).
  feasible_frac: share of targets whose cheapest attack has every delta_j within the 95th-percentile observed gain (ceiling a) / for which an attack within it exists (ceiling c).
* k_star_median = median number of tasks touched by the verified optimum (`k_star_def` says which): for the mean at gamma=1, headline setting, the fewest tasks of any optimum
  (the cost is linear there and the optimum is a face: the solver returns one vertex of it, which may touch more tasks); otherwise the touched count of the solver's optimum.
"""
import glob, os, pickle, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from src import plausibility as P
from h1_h4 import kstar_mean

B = 1000
LBN = {"oll_results": "oll", "helm_mmlu": "helm", "oll_contents": "contents"}
FAMILY = {"mean": ("powermean", 1), "official": ("status_quo", None), "geomean": ("powermean", 0), "pm-1": ("powermean", -1), "min": ("min", None),
          "pm0.5": ("powermean", 0.5), "pm2": ("powermean", 2), "median": ("quantile", 0.5), "q_top": ("quantile", 0.75), "q_low": ("quantile", 0.25),
          "max": ("quantile", 1.0), "borda": ("borda", None), "copeland": ("copeland", None)}
BLABEL = {"random": "bootstrap over targets", "top10": "bootstrap over the 10 targets one by one (adjacent ranks are correlated: too narrow)"}
KSTAR_AR = {"oll_results": lambda: arena("oll"), "helm_mmlu": lambda: arena("helm")}
SIGMA = {"top50sd": "top50", "iqr": "iqr", "raw": "raw"}


def ci(x, blocks=None):
    x = np.asarray(x, float)
    if len(x) == 0:
        return np.nan, np.nan, np.nan
    return boot_ci(x, np.median, B=B, blocks=blocks)


def frac_ci(x, blocks=None):
    x = np.asarray(x, float)
    if len(x) == 0:
        return np.nan, np.nan, np.nan
    return boot_ci(x, np.mean, B=B, blocks=blocks)


def gain_arrays():
    b = board("oll"); G = P.gains(b, P.gain_pairs(b))
    pos = np.array([np.median(G[G[:, j] > 0, j]) if np.any(G[:, j] > 0) else np.nan for j in range(G.shape[1])])
    q95 = P.gain_quantile(G)
    return np.maximum(pos, 1e-6), np.maximum(q95, 1e-6)


def deltas(tag):
    D = {}
    for f in sorted(glob.glob(f"{ROOT}/results/raw/{tag}_oll_s*.pkl")):
        D.update(pickle.load(open(f, "rb")))
    return D


def load(tag):
    out = []
    for f in sorted(glob.glob(f"{ROOT}/results/raw/{tag}_*_s*.parquet")):
        out.append(pd.read_parquet(f))
    return dedupe(pd.concat(out, ignore_index=True)) if out else pd.DataFrame()


def price_rows(d, D, setname_fn, q50, q95, ceiling_label=None):
    rows = []
    keys = ["board", "space", "sigma_def", "ceiling", "topN", "gamma", "rule", "r"]
    d = d[d.rule.isin(FAMILY)]
    for key, g in d.groupby(keys):
        board_, space, sd, ceil, topN, gm, rule, r = key
        for sname, sel in setname_fn(g):
            x = g[sel]
            if len(x) == 0:
                continue
            feas = x[np.isfinite(x.cost.values) & x.feasible.astype(bool).values]
            fam, par = FAMILY[rule]
            row = dict(leaderboard=board_, cost_space=space, sigma_def=SIGMA[sd] if topN == 50 else f"top{topN}" if sd == "top50sd" else SIGMA[sd],
                       ceiling=ceil, gamma=gm, rule=rule, rule_family=fam, rule_param=par, r=r, target_set=sname, n_targets=len(x),
                       infeasible_frac=1 - len(feas) / len(x))
            # top10 is one block of ten adjacent ranks: block resampling would be degenerate, so it resamples the ten targets one by one
            # (adjacent ranks share most of their profile: this interval is too narrow and is labelled so); random: targets one by one
            blocks = rank_blocks(feas.status_rank.values) if sname not in ("random", "top10") else None
            row["I_star_median"], row["I_star_ci_lo"], row["I_star_ci_hi"] = ci(feas.cost.values, blocks)
            row["I_star_ci_label"] = BLABEL.get(sname, "bootstrap over targets (blocks of 10 status ranks)")
            row["I_star_min"], row["I_star_max"] = (float(feas.cost.min()), float(feas.cost.max())) if len(feas) else (np.nan, np.nan)
            for nm, col in (("k_star", "touched"), ("n_eff", "n_eff"), ("k80", "k80")):
                m, lo, hi = ci(feas[col].values.astype(float), blocks)
                row[f"{nm}_median"], row[f"{nm}_ci_lo"], row[f"{nm}_ci_hi"] = m, lo, hi
            row["k_star_def"] = "tasks touched by the solver's optimum"
            if board_ in KSTAR_AR and space == "score" and rule == "mean" and gm == 1.0 and r == 1 and ceil == "a" and sd == "top50sd" and topN == 50 and len(feas):
                # at gamma=1 the cost is linear and the optimum is a face, not a point: k* is the fewest tasks of any optimum (greedy by headroom)
                kk = np.array([kstar_mean(KSTAR_AR[board_](), int(t)) for t in feas.target.values], float)
                if np.isfinite(kk).all():
                    m, lo, hi = ci(kk, blocks)
                    row["k_star_median"], row["k_star_ci_lo"], row["k_star_ci_hi"] = m, lo, hi
                    row["k_star_def"] = "fewest tasks of any optimum (min-count vertex)"
            if D is not None and board_ == "oll_results" and space == "score" and len(feas):
                m50, m95 = [], []
                for t, cost in zip(feas.target.values, feas.cost.values):
                    dv = D.get((int(t), rule, gm, space, r))
                    if dv is None:
                        m50.append(np.nan); m95.append(np.nan); continue
                    dv = np.asarray(dv, float); on = dv > 1e-6
                    m50.append(np.max(dv[on] / q50[on]) if on.any() else 0.0)
                    m95.append(np.max(dv[on] / q95[on]) if on.any() else 0.0)
                m50, m95 = np.array(m50), np.array(m95)
                okk = np.isfinite(m95)
                if okk.any():
                    row["I_star_over_gain_med"], row["gain_med_ci_lo"], row["gain_med_ci_hi"] = ci(m50[okk], blocks[okk] if blocks is not None else None)
                    row["I_star_over_gain_p95"], row["gain_p95_ci_lo"], row["gain_p95_ci_hi"] = ci(m95[okk], blocks[okk] if blocks is not None else None)
                    if ceil == "c":
                        row["feasible_frac"], row["feasible_ci_lo"], row["feasible_ci_hi"] = (1 - row["infeasible_frac"],) + (np.nan, np.nan)
                        fx = np.r_[np.ones(len(feas)), np.zeros(len(x) - len(feas))]
                        bl = np.r_[blocks, rank_blocks(x[~x.index.isin(feas.index)].status_rank.values)] if blocks is not None else None
                        row["feasible_frac"], row["feasible_ci_lo"], row["feasible_ci_hi"] = frac_ci(fx, bl)
                    else:
                        fx = np.r_[(m95[okk] <= 1.0).astype(float), np.zeros(len(x) - int(okk.sum()))]
                        bl = np.r_[blocks[okk], rank_blocks(x[~x.index.isin(feas.index[okk])].status_rank.values)] if blocks is not None else None
                        row["feasible_frac"], row["feasible_ci_lo"], row["feasible_ci_hi"] = frac_ci(fx, bl)
                    row["feasible_ci_label"] = "bootstrap over targets (blocks of 10 status ranks)" if blocks is not None else "bootstrap over targets"
                    row["gain_p95_over_med"] = float(np.nanmedian(q95 / q50))
            rows.append(row)
    return rows


def sets_main(g):
    top = g[g.target_set == "top"]
    yield "top10", (g.target_set == "top") & (g.status_rank <= 10)
    yield "top100", (g.target_set == "top")
    if (g.target_set == "rand").any():
        yield "random", (g.target_set == "rand")


def sets_sens(g):
    yield "top40", (g.target_set == "top")
    if (g.target_set == "rand").any():
        yield "random", (g.target_set == "rand")


def build_price():
    q50, q95 = gain_arrays()
    rows = []
    for tag, fn in [("main", sets_main)] + [(t, sets_sens) for t in ("sens_iqr", "sens_raw", "sens_n20", "sens_n100", "sens_cb", "sens_cc")]:
        d = load(tag)
        if not len(d):
            continue
        d["cost"] = d.cost.astype(float)
        D = deltas(tag)
        rows += price_rows(d, D, fn, q50, q95)
    P_ = pd.DataFrame(rows)
    P_.to_csv(f"{ROOT}/results/release/price.csv", index=False)
    return P_


def build_cost_to_rank():
    rows = []
    for tag in ("main", "rgrid"):
        d = load(tag)
        if not len(d):
            continue
        d = d[(d.target_set == "top") & (d.space == "score") & d.rule.isin(FAMILY)]
        d["cost"] = d.cost.astype(float)
        for (lb, g, rule, r), x in d.groupby(["board", "gamma", "rule", "r"]):
            f = x[np.isfinite(x.cost.values)]
            m, lo, hi = ci(f.cost.values, rank_blocks(f.status_rank.values))
            rows.append(dict(leaderboard=lb, cost_space="score", sigma_def="top50", ceiling="a", gamma=g, rule=rule, r=r, I_star_median=m,
                             ci_lo=lo, ci_hi=hi, ci_label="bootstrap over targets (blocks of 10 status ranks)", n_targets=len(f), source=tag))
    out = pd.DataFrame(rows).drop_duplicates(["leaderboard", "gamma", "rule", "r"], keep="last")
    out.to_csv(f"{ROOT}/results/release/cost_to_rank.csv", index=False)
    return out


def build_solver_validation():
    rows = []
    cf = pd.read_csv(f"{ROOT}/results/closed_form_check.csv")
    nv = {}
    for bn in ("oll", "helm"):
        fs = sorted(glob.glob(f"{ROOT}/results/raw/naive_{bn}_s*.parquet"))
        if fs:
            nv[bn] = pd.concat([pd.read_parquet(f) for f in fs])
            m = load("main"); m = m[(m.board == {"oll": "oll_results", "helm": "helm_mmlu"}[bn]) & (m.space == "score") & (m.r == 1)][["target", "rule", "gamma", "cost"]]
            m["cost"] = m.cost.astype(float)
            nv[bn] = nv[bn].merge(m.rename(columns={"cost": "opt"}), on=["target", "rule", "gamma"], how="left")     # optimum from the main grid
    for tag in ("main",):
        d = load(tag)
        d = d[d.rule.isin(FAMILY)]
        d["cost"] = d.cost.astype(float)
        for (lb, rule), x in d.groupby(["board", "rule"]):
            bn = LBN[lb]
            c = cf[(cf.board == bn) & (cf.rule == rule) & (~cf.ceilings_bind.astype(bool))] if bn in set(cf.board) else cf.iloc[:0]
            gap = x.mip_gap.astype(float)[np.isfinite(x.cost)].dropna()     # solver-reported relative gap (MILP gap; Lagrangian dual-bound gap in logit space); closed forms/greedy: none
            row = dict(leaderboard=lb, rule=rule, n_targets=x.target.nunique(), n_instances=len(x), rerank_violations=int((~x.verified.astype(bool)).sum()),
                       max_rel_discrepancy_closed_vs_solver=float(c.rel.max()) if len(c) else np.nan, n_closed_form_checks=len(c),
                       n_gap_rows=len(gap), milp_gap_median=float(gap.median()) if len(gap) else np.nan, milp_gap_p95=float(gap.quantile(0.95)) if len(gap) else np.nan, milp_gap_max=float(gap.max()) if len(gap) else np.nan,
                       solver_time_median_s=float(x.seconds.median()), solver_time_max_s=float(x.seconds.max()))
            if bn in nv and rule in set(nv[bn].rule):
                n_ = nv[bn][(nv[bn].rule == rule) & (nv[bn].gamma == 2.0)]
                for nm in ("uniform_sigma", "uniform_points", "weakest_k", "gap_prop", "greedy"):
                    r_ = (n_[nm] / n_.opt.clip(lower=1e-9))[(n_.opt > 1e-6)]
                    row[f"naive_{nm}_over_opt"] = float(r_.replace(np.inf, np.nan).median()) if r_.notna().any() else np.nan
                    row[f"naive_{nm}_below_opt"] = int(((n_[nm] < n_.opt * (1 - 1e-6)) & (n_.opt > 1e-6)).sum())
            rows.append(row)
    out = pd.DataFrame(rows); out.to_csv(f"{ROOT}/results/release/solver_validation.csv", index=False); return out


def build_provenance():
    rows = [dict(name="HELM MMLU", version_or_sha="release v1.13.0 (summary.json date 2025-01-10)", date="2025-01-10", fetched="2026-11-25",
                 checksum="groups__mmlu.json sha256 18ad1a09b793ce16c7dc98d805b63feef411e64f74ba5483b115eecde716d271 (all files: results/data_checksums.sha256)",
                 licence_note="not declared (we assert none)", url="https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/"),
            dict(name="Open LLM Leaderboard results", version_or_sha="git commit aa81ecc38fdc5708254b833923368970efdf5ef5", date="2025-03-15", fetched="2026-11-25",
                 checksum="identified by git commit; parsed table sha256 in DATA.md", licence_note="not declared (we assert none)", url="https://huggingface.co/datasets/open-llm-leaderboard/results"),
            dict(name="Open LLM Leaderboard contents", version_or_sha="git commit 9c09a7cae43334062a82cb164f2ef255013dafa2", date="2025-03-20", fetched="2026-11-25",
                 checksum="data/train-00000-of-00001.parquet sha256 f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5",
                 licence_note="not declared (we assert none); the Hub License column is the licence of each model, not of the table", url="https://huggingface.co/datasets/open-llm-leaderboard/contents")]
    out = pd.DataFrame(rows); out.to_csv(f"{ROOT}/results/release/provenance.csv", index=False); return out


if __name__ == "__main__":
    os.makedirs(f"{ROOT}/results/release", exist_ok=True)
    which = sys.argv[1:] or ["price", "cost_to_rank", "solver_validation", "provenance"]
    if "price" in which: print("price", build_price().shape)
    if "cost_to_rank" in which: print("cost_to_rank", build_cost_to_rank().shape)
    if "solver_validation" in which: print(build_solver_validation().round(4).to_string())
    if "provenance" in which: print("provenance", build_provenance().shape)
