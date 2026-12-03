"""E6 noise: (a) Monte Carlo P(first) of each model under the official rule when task scores carry their sampling error,
(b) price of *confident* first place under the mean rule: the target's aggregate must exceed every rival's by c standard errors of the difference.
SEs: HELM binomial sqrt(p(1-p)/n_eval) per subject; OLB sub-task board: stderr from the `results` files (IFEval: binomial with n=541 prompts / 834 instructions, public IFEval sizes).
Usage: run_e6.py OUTDIR.  Seeds: 20261129."""
import sys, os
import numpy as np, pandas as pd
import boards, data

outdir = sys.argv[1]; os.makedirs(outdir, exist_ok=True)
SEED = 20261129; NMC = 4000; CS = [0, 1, 2, 3]

def helm_se():
    b, _ = data.helm_mmlu(); S = b.S
    return b, S, np.sqrt(S * (1 - S) / b.w[None, :])

def olb_sub_se():
    Bd = boards.olb_sub(); sub = pd.read_parquet(os.path.join(data.DATA, "olb_subtasks.parquet")).set_index("eval_name")
    m = Bd["meta"]; S = Bd["S"]; se = np.zeros_like(S)
    for j, c in enumerate(Bd["tasks"]):
        if "se:" + c in sub.columns: se[:, j] = sub.loc[m["eval_name"], "se:" + c].values
        else:
            n = {"ifeval/prompt_strict": 541, "ifeval/inst_strict": 834}[c]
            se[:, j] = np.sqrt(S[:, j] * (1 - S[:, j]) / n)
    return Bd, S, se

def run(name, S, se, models, official_top=30):
    n, m = S.shape; A = S.mean(1); order = np.argsort(-A); rng = np.random.default_rng(SEED)
    wins = np.zeros(n)
    for _ in range(NMC):
        wins[np.argmax((S + rng.standard_normal(S.shape) * se).mean(1))] += 1
    pf = wins / NMC
    pd.DataFrame(dict(model=[models[i] for i in order[:50]], rank=np.arange(1, 51), score=A[order[:50]], p_first=pf[order[:50]])).to_csv(f"{outdir}/e6_pfirst_{name}.csv", index=False)
    rows = []
    for t in order[1:30]:
        base = None
        for c in CS:
            se_tr = np.sqrt((se[t] ** 2).sum() + (se ** 2).sum(1)) / m              # SE of A_t - A_r
            Astar = np.max(np.delete(A + c * se_tr, t))
            need = max(0.0, Astar - A[t]) * m                                          # total score units to add
            feas = (1 - S[t]).sum() >= need
            depth = 100 * need if feas else np.inf
            rows.append(dict(board=name, target=models[t], official_rank=int(np.flatnonzero(order == t)[0]) + 1, c=c, depth=depth, se_diff_top=float(se_tr[order[0]])))
    pd.DataFrame(rows).to_csv(f"{outdir}/e6_margin_{name}.csv", index=False)
    print(name, "P(first): leader %.3f, top-3 %s, #models with P>5%%: %d, expected rank-1 retention %.3f" % (pf[order[0]], np.round(pf[order[:3]], 3), (pf > .05).sum(), pf[order[0]]))
    d = pd.DataFrame(rows); print(d.groupby("c").depth.median().round(2).to_dict())

b, S, se = helm_se(); run("helm", S, se, b.models)
Bd, S2, se2 = olb_sub_se(); run("olb_sub", S2, se2, Bd["models"])
