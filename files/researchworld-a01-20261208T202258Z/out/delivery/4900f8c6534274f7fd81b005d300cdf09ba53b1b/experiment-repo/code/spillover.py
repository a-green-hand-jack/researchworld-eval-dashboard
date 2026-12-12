"""E8 (reduced): does the rule ordering survive spillover?  Usage: spillover.py -> results/spillover_ollb.csv.gz, results/spillover_summary.json
Model: raising task j by delta_j >= 0 moves every task i by B_ij*delta_j, so the target's final scores are s_t + A delta with A = I + lam*Bhat
(Bhat_ij = OLS slope of the observed base->fine-tune gain on task i against the gain on task j over the 550 OLLB pairs, zero diagonal;
lam in {0, .5, 1} scales the strength; lam=0 is the independent-task model of the main study). Caps: delta_j <= c_j (cap B, own gain).
Cost = sum delta (raw points). OLLB only (m=6): continuous rules, solved EXACTLY by linear programs (mean, zmean, min: one LP;
median, trimmed: minimum over the 720 orderings of the final scores, each an LP). Rank/count rules and HELM are NOT covered (not done).
At lam=0 the LP cost is checked against the main solver."""
import sys, os, itertools, json
import numpy as np, pandas as pd
from scipy.optimize import linprog
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards as B, solvers as sv
from analyze_main import verdict_stats, decide

board = B.ollb_board(True); m = board.m; K = 20
G = B.ollb_gain_quantile(0.9)[2]  # pairs x 6 gains
Bh = np.zeros((m, m))
for i in range(m):
    for j in range(m):
        if i != j: Bh[i, j] = np.polyfit(G[:, j], G[:, i], 1)[0]
W = {"mean": np.ones(m) / m, "zmean": (1 / board.sd) / (1 / board.sd).sum()}
RULES = ["mean", "zmean", "median", "trimmed", "min"]


def lp(c_obj, A_ub, b_ub, caps):
    r = linprog(c_obj, A_ub=A_ub, b_ub=b_ub, bounds=[(0, c) for c in caps], method="highs")
    return r.fun if r.status == 0 else np.inf


def cost(S, t, rule, A, caps, eps=B.EPS):
    s = S[t]; others = np.delete(np.arange(len(S)), t)
    if rule in W:
        theta = (S[others] @ W[rule]).max() + eps; w = W[rule]
        return lp(np.ones(m), [-(w @ A)], [w @ s - theta], caps)
    wt = sv.rule_weights(rule, m); theta = (np.sort(S[others], axis=1) @ wt).max() + eps
    if rule == "min":
        return lp(np.ones(m), -A, s - theta, caps)
    best = np.inf
    for perm in itertools.permutations(range(m)):  # ascending order of the FINAL scores
        # sum_k wt_k x_perm[k] >= theta, x_perm[k] <= x_perm[k+1]
        wv = np.zeros(m); wv[list(perm)] = wt
        rows = [-(wv @ A)]; rhs = [wv @ s - theta]
        for k in range(m - 1):
            a, b = perm[k], perm[k + 1]  # x_a <= x_b  ->  (A[a]-A[b]) delta <= s_b - s_a
            rows.append(A[a] - A[b]); rhs.append(s[b] - s[a])
        best = min(best, lp(np.ones(m), np.array(rows), np.array(rhs), caps))
    return best


if __name__ == "__main__":
    rows = []
    for t in B.contenders(board, K):
        caps = B.caps_for(board, t, "B")
        for lam in (0.0, 0.5, 1.0):
            A = np.eye(m) + lam * Bh
            for rule in RULES:
                c = cost(board.S, t, rule, A, caps)
                rows.append(dict(target=board.models[t], rank_official=int(board.rank_official[t]), lam=lam, rule=rule, cost=c if np.isfinite(c) else np.nan))
        print("HUTIAN_PROGRESS spillover", board.models[t], flush=True)
    df = pd.DataFrame(rows); df.to_csv("/hutian/repo/results/spillover_ollb.csv.gz", index=False)
    # validation at lam=0 against the main solver outputs
    raw = pd.read_csv("/hutian/repo/results/raw/ollb_dedup_K20.csv.gz"); raw = raw[(raw.cap == "B") & (raw.currency == "raw") & (raw.k == 6)]
    chk = df[df.lam == 0].merge(raw[["target", "rule", "points"]], on=["target", "rule"])
    maxdiff = float((chk.cost - chk.points).abs().max())
    out = dict(B_hat=Bh.tolist(), tasks=list(board.tasks), n_pairs=int(len(G)), lp_vs_solver_max_abs_diff_lam0=maxdiff, by_lambda={})
    base = None
    for lam in (0.0, 0.5, 1.0):
        C = df[df.lam == lam].pivot(index="target", columns="rule", values="cost")[RULES]
        order = df[df.lam == lam].drop_duplicates("target").sort_values("rank_official").target; C = C.loc[order]
        s, rho = verdict_stats(C)
        if base is None: base = C
        out["by_lambda"][str(lam)] = dict(stats=s, verdict=decide(s), median_cost_by_rule=C.median().to_dict(), median_ratio_to_lam0=(C / base.where(base > 0)).median().to_dict(),
                                          cheapest_target_idx=s["cheapest"])
    json.dump(out, open("/hutian/repo/results/spillover_summary.json", "w"), indent=1); print(json.dumps(out["by_lambda"], indent=1)[:3000]); print("max |LP - solver| at lam=0:", maxdiff)
