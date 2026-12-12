"""E1b: estimators compared at equal nominal evaluations (DESIGN 7.3). usage: e1b.py [cell ...] -> results/e1b_paired.csv, results/e1b_oppoint.csv
Population instances only (first 100). Paired difference of instance-mean reliability r_i(A)-r_i(B) with the same instance-bootstrap resamples
(2000, fixed seed) for both estimators; operating-point difference log2(m_op(A)/m_op(B)) recomputed on every resample (m_op = smallest grid budget
with share(r_i>=tau)>=0.90 at tau=0.9; 'not reached' is censored at 2x the top budget and counted in `censored_*`). Realised budgets differ slightly
between estimators at equal nominal m (perm uses whole permutation pairs): both are in the columns `n_evals_*`."""
import os, sys, glob
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from summarize import inst_reliability

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.environ.get("SHAPSTAB_OUT", os.path.join(os.path.dirname(__file__), "..", "results"))
NAME = {"ks": "kernel_paired", "ks_cl": "kernel_paired_cl", "perm": "permutation_antithetic", "lib": "kernel_default"}
PAIRS = [("ks", "perm"), ("ks", "ks_cl"), ("ks_cl", "perm"), ("lib", "ks")]
CLAIMS = {"top1": "top1", "top3set": "topk3", "top5set": "topk5", "rank3rbo": "rbo", "sign": "sign", "l2ok10": "rel_l2_le_0.10"}
NB, TAU = 2000, 0.9


def op_index(share, valid):
    ok = (share >= 0.90) & valid[None, :]
    first = np.where(ok.any(1), ok.argmax(1), share.shape[1])
    return first


def main(cells):
    rp, ro = [], []
    for cell in cells:
        ds, model = cell.split("_")
        z = np.load(f"{WORK}/scores/{cell}.npz"); budgets = z["budgets"].astype(float)
        bi = np.random.default_rng(4242).integers(0, 100, size=(NB, 100))
        for A, B in PAIRS:
            if f"n__{A}" not in z.files or f"n__{B}" not in z.files:
                continue
            for claim, cname in CLAIMS.items():
                if f"{claim}__{A}" not in z.files or f"{claim}__{B}" not in z.files:
                    continue
                ra = inst_reliability(z[f"{claim}__{A}"], claim)[:100]; rb = inst_reliability(z[f"{claim}__{B}"], claim)[:100]
                d = ra - rb                                              # (100, B)
                dm = d.mean(0); db = d[bi].mean(1)                       # (NB, B)
                for b in range(len(budgets)):
                    if np.isnan(dm[b]):
                        continue
                    rp.append(dict(dataset=ds, model=model, claim=cname, estimator_a=NAME[A], estimator_b=NAME[B], budget=int(budgets[b]),
                                   n_evals_a=int(z[f"n__{A}"][b]), n_evals_b=int(z[f"n__{B}"][b]), n_instances=100,
                                   n_repeats_a=int((~np.isnan(z[f"{claim}__{A}"][0, :, b])).sum()), n_repeats_b=int((~np.isnan(z[f"{claim}__{B}"][0, :, b])).sum()),
                                   mean_a=float(np.nanmean(ra[:, b])), mean_b=float(np.nanmean(rb[:, b])),
                                   diff=float(dm[b]), diff_lo=float(np.percentile(db[:, b], 2.5)), diff_hi=float(np.percentile(db[:, b], 97.5))))
                # operating point difference, tau = 0.9
                sa = (ra[bi] >= TAU).mean(1); sb = (rb[bi] >= TAU).mean(1)
                va = ~np.isnan(ra).all(0); vb = ~np.isnan(rb).all(0)
                ia = op_index(sa, va); ib = op_index(sb, vb)
                ext = np.append(budgets, 2 * budgets[-1])
                la = np.log2(ext[ia]); lb = np.log2(ext[ib])
                pa = op_index((ra >= TAU).mean(0)[None, :], va)[0]; pb = op_index((rb >= TAU).mean(0)[None, :], vb)[0]
                dif = la - lb
                ro.append(dict(dataset=ds, model=model, claim=cname, estimator_a=NAME[A], estimator_b=NAME[B], tau=TAU,
                               op_a=float(ext[pa]) if pa < len(budgets) else np.nan, op_b=float(ext[pb]) if pb < len(budgets) else np.nan,
                               log2_ratio=float(np.log2(ext[pa] / ext[pb])), log2_ratio_lo=float(np.percentile(dif, 2.5)), log2_ratio_hi=float(np.percentile(dif, 97.5)),
                               censored_a=bool(pa >= len(budgets)), censored_b=bool(pb >= len(budgets)),
                               boot_censored_share_a=float((ia >= len(budgets)).mean()), boot_censored_share_b=float((ib >= len(budgets)).mean())))
    os.makedirs(OUT, exist_ok=True)
    P = pd.DataFrame(rp); O = pd.DataFrame(ro)
    P.to_csv(f"{OUT}/e1b_paired.csv", index=False); O.to_csv(f"{OUT}/e1b_oppoint.csv", index=False)
    return P, O


if __name__ == "__main__":
    cells = sys.argv[1:] or sorted(os.path.basename(f)[:-4] for f in glob.glob(f"{WORK}/scores/*.npz"))
    P, O = main(cells)
    pd.set_option("display.width", 200)
    print(O.groupby(["estimator_a", "estimator_b", "claim"]).log2_ratio.agg(["median", "min", "max", "count"]).round(2))
    print(P.assign(excl0=(P.diff_lo > 0) | (P.diff_hi < 0)).groupby(["estimator_a", "estimator_b"]).excl0.mean().round(2))
