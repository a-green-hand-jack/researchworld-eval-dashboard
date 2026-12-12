"""results/release/matched_rank.csv and matched_tau.csv: the matched-rank control (post hoc; run by scripts/run_matched.py, raw tag `matched`).
For each rule A the targets are the models ranked 2..100 by A's own ranking of all M models (HELM: 2..79); only A is priced on them.
Strata of the initial rank under A: 2-5, 6-20, 21-100 (HELM: 21-79), plus `all` (2..100). Cost = I*_1 (r=1) of A at gamma in {1, 2, 4} (logit: 1, 2), both cost spaces.
Conventions as rule_ranks.py: an infeasible target (no attack under ceiling (a)) counts as +inf in the median; `infeasible_frac` is given.
* `I_star_median`: median over the stratum's targets, CI = bootstrap over the targets in blocks of 10 own-rank positions (strata 2-5 and 6-20 are one or two blocks:
  those intervals resample single targets and are too narrow; `ci_label` says which).
* `gap_ratio_median`: NOT comparable across rules (each rule's own units, see below); median over the stratum's targets of I*_1 / (aggregate of the leader under A minus the target's aggregate under A), the rule's own units
  (score points for the cardinal rules; Borda/Copeland points for the ordinal rules, so only comparable across strata and gammas within one rule); targets with a zero gap (ties at the top) are dropped; score space only.
* `rivals_to_pass_median` (median of init_rank - 1 under the rule) and `I_star_per_rival_median` (median of I*_1 per rival to pass; the cost is in the common sigma-scaled unit, so this view is comparable across rules; a rule with a tied top block, e.g. `max` on OLL, has init_rank 126 for every target: all its matched targets are the tied block, no rows in strata 2-5, 6-20 and not a position under the rule).\n* rank among rules within the stratum (1 = cheapest; ties average), recomputed on resamples in which every rule resamples its own targets; rank sets as in rule_ranks.py.
* `status_quo_rank`: the rule's rank in the same set at the same gamma and space on the registered targets (top 100 by the official/status-quo ranking, main grid).
matched_tau.csv: `rank_set` `core_nomax` = core_card without `max` (the quoted value: `max` has no finite price on OLL and sits in a tied block); `n_same_position` = rules whose (tie-averaged) position in the stratum equals their status-quo position, `n_discordant_pairs`, `swapped_rules`. Kendall tau between the rule order by median price in the stratum and the status-quo order (same rule set, gamma, space), with a percentile bootstrap CI (joint over both views). `kendall_tau` is on the full data; `tau_boot_median` is the median of the bootstrap draws: rules with near-equal
medians swap order under resampling, so the point value can lie at or outside the edge of the percentile interval (it then overstates how settled the order is)."""
import os, sys
import numpy as np, pandas as pd
from scipy.stats import rankdata, kendalltau
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

B = 1000
LB = {"oll": "oll_results", "helm": "helm_mmlu"}
ORD = ["borda", "copeland"]
CORE = {"oll": ["official", "mean", "median", "q_top", "q_low", "min", "max"], "helm": ["mean", "median", "q_top", "q_low", "min", "max"]}
STRATA = [("2-5", 2, 5), ("6-20", 6, 20), ("21-100", 21, 10 ** 6), ("all", 2, 10 ** 6)]


def draw(rng, blocks):
    ub = np.unique(blocks); gr = [np.where(blocks == k)[0] for k in ub]
    return np.concatenate([gr[i] for i in rng.integers(0, len(ub), len(ub))])


def rks(m):
    return rankdata(np.round(np.asarray(m, float), 9), "average")


if __name__ == "__main__":
    rows, trows = [], []
    for bn in ("oll", "helm"):
        try:
            d = results("matched", bn)
        except ValueError:
            continue
        d = d[(d.rule == d.sel_rule)]
        d = d.copy(); d["cost"] = np.where(d.feasible.astype(bool) & np.isfinite(d.cost), d.cost, np.inf)
        m = results("main", bn); m = m[(m.target_set == "top") & (m.r == 1)].copy()
        m["cost"] = np.where(m.feasible.astype(bool) & np.isfinite(m.cost), m.cost, np.inf)
        for space in ("score", "logit"):
            for g in (1.0, 2.0, 4.0):
                x = d[(d.space == space) & (d.gamma == g)]
                if not len(x):
                    continue
                xm = m[(m.space == space) & (m.gamma == g)]
                rules = [r for r in ["official", "mean", "geomean", "pm-1", "pm0.5", "pm2", "min", "median", "q_top", "q_low", "max"] + ORD if r in set(x.rule)]
                sq = xm.pivot_table(index=["target", "status_rank"], columns="rule", values="cost", aggfunc="first")
                for sname, lo, hi in STRATA:
                    hi = hi if hi < 10 ** 6 else 10 ** 6
                    per = {}
                    for r in rules:
                        y = x[(x.rule == r) & (x.init_rank >= lo) & (x.init_rank <= hi)].drop_duplicates("target")
                        if len(y) >= 1:
                            per[r] = y
                    if len(per) < 3:
                        continue
                    rl = [r for r in rules if r in per]
                    rng = np.random.default_rng(SEED)
                    def blocks_of(y):
                        return ((y.init_rank.values - 1) // 10) if sname in ("21-100", "all") else np.arange(len(y))
                    bl = {r: blocks_of(per[r]) for r in rl}
                    point = {r: float(np.median(per[r].cost.values)) for r in rl}
                    boots = {r: [] for r in rl}; sqb = []
                    sq_blocks = rank_blocks(sq.index.get_level_values("status_rank").values)
                    sqx = sq[[r for r in rl if r in sq.columns]]
                    for _ in range(B):
                        for r in rl:
                            idx = draw(rng, bl[r]); boots[r].append(np.median(per[r].cost.values[idx]))
                        sqb.append(np.median(sqx.values[draw(rng, sq_blocks)], axis=0))
                    boots = {r: np.array(v) for r, v in boots.items()}; sqb = np.array(sqb)
                    sqpt = np.median(sqx.values, axis=0)
                    core = [r for r in CORE[bn] if r in rl]
                    for rset, rr in (("core_card", core), ("core_nomax", [r for r in core if r != "max"]), ("full", rl)):
                        if len(rr) < 3 or (rset == "full" and rr == core):
                            continue
                        est = rks([point[r] for r in rr]); B_ = np.array([rks([boots[r][b] for r in rr]) for b in range(B)])
                        cols = [list(sqx.columns).index(r) for r in rr if r in sqx.columns]
                        sq_est = rks(sqpt[cols]); sq_rank = dict(zip([r for r in rr if r in sqx.columns], sq_est))
                        for i, r in enumerate(rr):
                            y = per[r]; gap = y.agg_gap.values; ok = gap > 1e-12
                            ratio = np.median(y.cost.values[ok] / gap[ok]) if ok.any() and space == "score" else np.nan
                            riv = np.maximum(y.init_rank.values - 1, 1)
                            rows.append(dict(leaderboard=LB[bn], cost_space=space, gamma=g, stratum=sname, rule=r, rank_set=rset, n_ranked=len(rr), n_targets=len(y),
                                             I_star_median=point[r], ci_lo=np.percentile(boots[r], 2.5), ci_hi=np.percentile(boots[r], 97.5),
                                             ci_label="bootstrap over targets in blocks of 10 own-rank positions" if sname in ("21-100", "all") else "bootstrap over single targets (adjacent ranks correlated: too narrow)",
                                             infeasible_frac=float(np.isinf(y.cost.values).mean()), gap_ratio_median=ratio,
                                             rivals_to_pass_median=float(np.median(y.init_rank.values - 1)), I_star_per_rival_median=float(np.median(y.cost.values / riv)),
                                             rank=est[i], rank_ci_lo=np.percentile(B_[:, i], 2.5), rank_ci_hi=np.percentile(B_[:, i], 97.5), status_quo_rank=sq_rank.get(r, np.nan)))
                        rr2 = [r for r in rr if r in sqx.columns]
                        if len(rr2) >= 4:
                            ci2 = [list(rr).index(r) for r in rr2]
                            t0 = kendalltau([point[r] for r in rr2], sqpt[[list(sqx.columns).index(r) for r in rr2]]).statistic
                            ts = []
                            for b in range(B):
                                a_ = [boots[r][b] for r in rr2]; s_ = sqb[b][[list(sqx.columns).index(r) for r in rr2]]
                                ts.append(kendalltau(a_, s_).statistic)
                            qa = rks([point[r] for r in rr2]); qb = rks(sqpt[[list(sqx.columns).index(r) for r in rr2]])
                            disc = sum(1 for i in range(len(rr2)) for j in range(i + 1, len(rr2)) if (qa[i] - qa[j]) * (qb[i] - qb[j]) < 0)
                            trows.append(dict(leaderboard=LB[bn], cost_space=space, gamma=g, stratum=sname, rank_set=rset, n_rules=len(rr2), kendall_tau=t0, tau_boot_median=np.nanmedian(ts),
                                              n_same_position=int((qa == qb).sum()), n_discordant_pairs=disc, swapped_rules=";".join(r for r, x1, x2 in zip(rr2, qa, qb) if x1 != x2),
                                              ci_lo=np.nanpercentile(ts, 2.5), ci_hi=np.nanpercentile(ts, 97.5),
                                              ci_label="bootstrap, matched side: each rule resamples its own targets; status-quo side: blocks of 10 status ranks"))
        print(bn, len(rows), flush=True)
    pd.DataFrame(rows).to_csv(f"{ROOT}/results/release/matched_rank.csv", index=False)
    pd.DataFrame(trows).to_csv(f"{ROOT}/results/release/matched_tau.csv", index=False)
    print(pd.DataFrame(trows).round(2).to_string())
