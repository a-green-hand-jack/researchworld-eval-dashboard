"""results/release/rule_ranks.csv and rule_stability.csv: rank of each aggregation rule by median I*_1, per condition and gamma
(and, for OLL, by the share of targets whose cheapest attack stays inside the 95th-percentile observed fine-tune gain), with a block-bootstrap CI.
Conventions:
* rank 1 = cheapest (median price) / largest share inside the gain. Ties get the average rank (`rank`); `rank_best`/`rank_worst` are the tie extremes.
* median price counts a target with no attack under the ceiling as +inf, so a rule with more than half of its targets infeasible is the dearest of all;
  `infeasible_frac` is given. (price.csv reports the median over the feasible targets; the two conventions differ only where infeasible_frac > 0.)
* rank sets: `core_card` = the cardinal and quantile rules present in the logit grid (OLL: official, mean, median, q_top, q_low, min, max; HELM: no `official`),
  ranked among themselves in every condition, so ranks are comparable across conditions and spaces; `full` = every rule that was run in that condition and
  space (adds geomean, pm-1, pm0.5, pm2 and, where run, Borda/Copeland). Borda/Copeland costs are verified upper bounds (MILP limit 300 s).
* CI: percentile of the rank over 1000 resamples of whole blocks of 10 status ranks (the rank is recomputed on each resample), seed 20261125.
* Condition sets (Brief rev 5): primary = headline (top-100 by status rank; also its top-40 subset, the targets of the other grids), sigma_N20/N100, sigma_iqr,
  ceiling_b, saturation_logit (gamma 1 and 2 only). Secondary: sigma_raw, ceiling_c, crowded_baseonly, crowded_notflagged, spillover (cardinal stage; only
  official, median, q_top, q_low; gamma 1, 2)."""
import os, sys, glob, itertools
import numpy as np, pandas as pd
from scipy.stats import rankdata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from release import gain_arrays, deltas

B = 1000
LB = {"oll": "oll_results", "helm": "helm_mmlu"}
CORE = {"oll": ["official", "mean", "median", "q_top", "q_low", "min", "max"], "helm": ["mean", "median", "q_top", "q_low", "min", "max"]}
ORD = ["borda", "copeland"]
PRIMARY = {"headline_top100", "headline_top40", "sigma_N20", "sigma_N100", "sigma_iqr", "ceiling_b", "saturation_logit"}
# condition -> (tags, space, ceiling label, status-rank cap or None, target_set)
CONDS = {
    "headline_top100": (["main"], "score", None), "headline_top40": (["main"], "score", 40),
    "saturation_logit": (["main"], "logit", None),
    "ceiling_b": (["sens_cb", "sensord_cb"], "score", None), "ceiling_c": (["sens_cc", "sensord_cc"], "score", None),
    "sigma_N20": (["sens_n20", "sensord_n20"], "score", None), "sigma_N100": (["sens_n100", "sensord_n100"], "score", None),
    "sigma_iqr": (["sens_iqr", "sensord_iqr"], "score", None), "sigma_raw": (["sens_raw", "sensord_raw"], "score", None),
    "crowded_baseonly": (["crowd_base_only"], "score", None), "crowded_notflagged": (["crowd_no_merge"], "score", None)}


def block_draws(blocks, rng, B):
    ub = np.unique(blocks); groups = [np.where(blocks == k)[0] for k in ub]
    return [np.concatenate([groups[i] for i in rng.integers(0, len(ub), len(ub))]) for _ in range(B)]


def rk(vals, higher_better=False):
    v = -np.asarray(vals, float) if higher_better else np.asarray(vals, float)
    v = np.round(v, 9)
    return rankdata(v, "average"), rankdata(v, "min"), rankdata(v, "max")


def rank_rows(base, X, blocks, rules, stat, higher_better, rank_set, draws):
    """X: targets x rules matrix of per-target values (cost with inf for infeasible, or 0/1 inside-gain indicator)."""
    est = stat(X); avg, best, worst = rk(est, higher_better)
    bs = np.array([rk(stat(X[idx]), higher_better)[0] for idx in draws])
    out = []
    for i, r in enumerate(rules):
        out.append(dict(base, rule=r, rank_set=rank_set, n_ranked=len(rules), value=est[i], rank=avg[i], rank_best=best[i], rank_worst=worst[i],
                        rank_ci_lo=np.percentile(bs[:, i], 2.5), rank_ci_hi=np.percentile(bs[:, i], 97.5)))
    return out


def load(tags, bn, space, cap):
    ds = []
    for t in tags:
        if glob.glob(f"{ROOT}/results/raw/{t}_{bn}_s*.parquet"):
            ds.append(results(t, bn))
    if not ds:
        return None
    d = pd.concat(ds, ignore_index=True); d = d[(d.space == space) & (d.r == 1) & (d.target_set == "top")]
    if cap:
        d = d[d.status_rank <= cap]
    d = d.copy(); d["cost"] = np.where(d.feasible.astype(bool) & np.isfinite(d.cost), d.cost, np.inf)
    return d


if __name__ == "__main__":
    q50, q95 = gain_arrays()
    rows = []
    for bn in ("oll", "helm"):
        for cond, (tags, space, cap) in CONDS.items():
            d = load(tags, bn, space, cap)
            if d is None or (bn == "helm" and cond in ("ceiling_c", "crowded_baseonly", "crowded_notflagged")):
                continue
            D = {}
            if bn == "oll" and space == "score":
                for t in tags:
                    D.update(deltas(t) if cond not in ("headline_top100", "headline_top40") else deltas("main"))
            for g in sorted(d.gamma.unique()):
                if g not in (1.0, 2.0, 4.0):
                    continue
                x = d[d.gamma == g]
                cost = x.pivot_table(index=["target", "status_rank"], columns="rule", values="cost", aggfunc="first")
                avail = [r for r in cost.columns if cost[r].notna().all()]
                full = [r for r in ["official", "mean", "geomean", "pm-1", "pm0.5", "pm2", "min", "median", "q_top", "q_low", "max"] + ORD if r in avail]
                core = [r for r in CORE[bn] if r in avail]
                tg = cost.index.get_level_values("target").values; srk = cost.index.get_level_values("status_rank").values
                blocks = rank_blocks(srk)
                rng = np.random.default_rng(SEED)
                draws = block_draws(blocks, rng, B)
                base = dict(leaderboard=LB[bn], condition=cond, primary=cond in PRIMARY, cost_space=space, gamma=g, n_targets=len(cost))
                med = lambda X: np.median(X, axis=0)
                for rset, rl in (("core_card", core), ("full", full)):
                    if len(rl) < 3 or (rset == "full" and rl == core):
                        continue
                    X = cost[rl].values
                    inf = np.isinf(X).mean(0)
                    for rr in rank_rows(dict(base, metric="median_price"), X, blocks, rl, med, False, rset, draws):
                        rr["infeasible_frac"] = inf[rl.index(rr["rule"])]; rows.append(rr)
                # share inside the p95 gain (OLL, score space, cardinal+ordinal where a delta vector exists)
                if D:
                    ind = {}
                    for r in full:
                        v = []
                        for t, c in zip(tg, cost[r].values):
                            if not np.isfinite(c):
                                v.append(0.0); continue
                            dv = D.get((int(t), r, g, space, 1))
                            if dv is None:
                                v.append(np.nan); continue
                            dv = np.asarray(dv, float); on = dv > 1e-6
                            m95 = np.max(dv[on] / q95[on]) if on.any() else 0.0
                            v.append(float(m95 <= 1.0) if cond != "ceiling_c" else 1.0)
                        ind[r] = np.array(v)
                    ok = [r for r in full if not np.isnan(ind[r]).any()]
                    for rset, rl in (("core_card", [r for r in core if r in ok]), ("full", [r for r in full if r in ok])):
                        if len(rl) < 3 or (rset == "full" and rl == [r for r in core if r in ok]):
                            continue
                        X = np.c_[[ind[r] for r in rl]].T
                        for rr in rank_rows(dict(base, metric="share_inside_p95_gain"), X, blocks, rl, lambda M: M.mean(0), True, rset, draws):
                            rr["infeasible_frac"] = np.nan; rows.append(rr)
        print(bn, "done", len(rows), flush=True)
    # spillover (cardinal stage): coupled cost, rules official/median/q_top/q_low; no ordinal (those are upper bounds only)
    fs = glob.glob(f"{ROOT}/results/raw/spillcard_oll_s*.parquet")
    if fs:
        s = pd.concat([pd.read_parquet(f) for f in fs]); s = s[s.verified.astype(bool)]
        for (g, lam), x in s.groupby(["gamma", "lam"]):
            cost = x.pivot_table(index=["target", "status_rank"], columns="rule", values="cost_coupled", aggfunc="first").dropna()
            rl = [r for r in CORE["oll"] if r in cost.columns]
            blocks = rank_blocks(cost.index.get_level_values("status_rank").values)
            draws = block_draws(blocks, np.random.default_rng(SEED), B)
            base = dict(leaderboard="oll_results", condition=f"spillover_lam{lam:g}", primary=False, cost_space="score", gamma=g, n_targets=len(cost), metric="median_price")
            for rr in rank_rows(base, cost[rl].values, blocks, rl, lambda X: np.median(X, axis=0), False, "core_card", draws):
                rr["infeasible_frac"] = 0.0; rows.append(rr)
    out = pd.DataFrame(rows)
    out["ci_label"] = "percentile of the rank over 1000 block-bootstrap resamples (blocks of 10 status ranks)"
    out.to_csv(f"{ROOT}/results/release/rule_ranks.csv", index=False)
    print(out.groupby(["leaderboard", "condition", "metric", "rank_set"]).size().to_string())
