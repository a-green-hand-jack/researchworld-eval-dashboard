"""Budget-matched control (Outline E6): one run at 4x the budget vs the mean of 4 independent runs at the budget (same total evaluations up to the estimator's pair rounding).
usage: bigrun.py [cell ...] -> results/bigrun_control.csv   (population instances; claims top1 and top3set)
For budget index b (b+2 is 4x): the 100 repeats are cut into 25 disjoint groups of 4; the averaged estimate of a group is the mean of its 4 estimates at budget b; reliability r_i^avg = share of successes
over groups; r_i^big = share of the 100 single runs at budget index b+2 that succeed. Both are raw shares (no prior), so a saturated cell gives diff 0. `diff` = mean_i (r_i^avg - r_i^big) with an instance-bootstrap 95% interval (1000 resamples).
Library runs are not included (not simulated at these budgets for all repeats)."""
import os, sys, glob
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from metrics import claim_scores

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.path.join(os.path.dirname(__file__), "..", "results")
EST = ("ks", "ks_cl", "perm")
NPOP = 100


def main(cells):
    rows = []
    rng = np.random.default_rng(4242)
    for cell in cells:
        ds, model = cell.split("_")
        z = np.load(f"{WORK}/runs/{cell}.npz"); sc = np.load(f"{WORK}/scores/{cell}.npz")
        PHI = z["PHI"][:NPOP]; budgets = z["budgets"]; B = len(budgets)
        for e in EST:
            phi = z[f"{e}_phi"][:NPOP].astype(np.float64); n = z[f"{e}_n"]
            for b in range(B - 2):
                if n[b] < 1:
                    continue
                avg = phi[:, :, b].reshape(NPOP, -1, 4, phi.shape[-1]).mean(2)   # (inst, 25, d)
                res = [claim_scores(avg[i][:, None, :], PHI[i]) for i in range(NPOP)]
                for claim in ("top1", "top3set"):
                    s = np.array([np.asarray(r[claim], dtype=float).reshape(avg.shape[1], -1)[:, 0] for r in res])   # (inst, 25)
                    r_avg = s.mean(1)
                    big = sc[f"{claim}__{e}"][:NPOP, :, b + 2]; r_big = np.nanmean(big, 1)
                    d = r_avg - r_big; bi = rng.integers(0, NPOP, (1000, NPOP)); db = d[bi].mean(1)
                    rows.append(dict(dataset=ds, model=model, estimator=e, claim=claim, budget_small=int(budgets[b]), budget_big=int(budgets[b + 2]),
                                     n_evals_small=int(n[b]), n_evals_big=int(n[b + 2]), mean_avg4_small=r_avg.mean(), mean_single_big=r_big.mean(),
                                     diff=d.mean(), diff_lo=np.percentile(db, 2.5), diff_hi=np.percentile(db, 97.5)))
    df = pd.DataFrame(rows); df.to_csv(f"{OUT}/bigrun_control.csv", index=False)
    pd.set_option("display.width", 220)
    print(df.groupby(["dataset", "estimator", "claim"])["diff"].agg(["mean", "min", "max"]).round(4))


if __name__ == "__main__":
    main(sys.argv[1:] or [c for c in sorted(os.path.basename(f)[:-4] for f in glob.glob(f"{WORK}/scores/*.npz")) if c.split("_")[0] in ("pima", "acs", "german")])
