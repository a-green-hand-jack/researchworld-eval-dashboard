"""Conclusion-level effects: comparisons made from reported (search-set) scores versus the truth on T.
Arms are searched on the *same* S (as in a paper comparing methods on one benchmark).  Per replicate we store, for each comparison,
reported difference (naive, on S), holdout-reported difference (70/30 split; arms select on the 70% and are scored on the 30%),
and truth difference theta(deployed A) - theta(deployed B) on T."""
import numpy as np, pandas as pd
import searches as sr

def conclusions_cell(U, T, rng, n, K_small, K_big, nrep, default_idx, F=None, hold=0.3, shared_S=False):
    """default_idx: untuned seed prompt, scored on the same search items as the arm it is compared with and never in the searched pool
    (the caller passes U with that row removed from the searched pool; here the pool is U without row default_idx).
    shared_S=False (primary): every searched arm draws its own search set; shared_S=True: all arms share one S (sensitivity)."""
    theta = T.mean(1); NU = U.shape[1]; rows = []
    keep = np.array([i for i in range(U.shape[0]) if i != default_idx]); P = U[keep]; thP = theta[keep]
    FP = F[keep] if F is not None else None
    specs = [("rand_small", sr.random_search, K_small), ("rand_big", sr.random_search, K_big), ("sh_big", sr.successive_halving, K_big)]
    if F is not None: specs.append(("adapt_big", lambda r, R, S, K: sr.adaptive_proposal(r, R, S, K, FP), K_big))
    for rep in range(nrep):
        S0 = rng.choice(NU, size=n, replace=False)
        arms = {}
        for name, proc, K in specs:
            S = S0 if shared_S else rng.choice(NU, size=n, replace=False)
            perm = rng.permutation(S); nh = int(round(hold * n)); Sh, Ss = perm[:nh], perm[nh:]
            tr = proc(rng, P, S, K); c = tr.E[tr.sel]
            tr2 = proc(rng, P, Ss, K); c2 = tr2.E[tr2.sel]
            arms[name] = dict(rep=P[c, S].mean(), th=thP[c], hrep=P[c2, Sh].mean(), hth=thP[c2],
                              drep=U[default_idx, S].mean(), dhrep=U[default_idx, Sh].mean())
        dth = theta[default_idx]
        def cmp(a, b, label):
            A = arms[a]; B = arms.get(b)
            if b == "default":
                rd, td, hd, htd = A["rep"] - A["drep"], A["th"] - dth, A["hrep"] - A["dhrep"], A["hth"] - dth
            else:
                rd, td, hd, htd = A["rep"] - B["rep"], A["th"] - B["th"], A["hrep"] - B["hrep"], A["hth"] - B["hth"]
            rows.append(dict(rep=rep, n=n, K_small=K_small, K_big=K_big, cmp=label, design="shared" if shared_S else "indep",
                             rep_diff=rd, true_diff=td, hold_diff=hd, hold_true_diff=htd))
        cmp("rand_big", "default", "tuned_vs_untuned")
        cmp("rand_small", "default", "tuned_small_vs_untuned")
        cmp("rand_big", "rand_small", "unequal_budget")
        cmp("sh_big", "rand_big", "optimizer_sh_vs_random")
        if F is not None: cmp("adapt_big", "rand_big", "optimizer_adaptive_vs_random")
    return pd.DataFrame(rows)

def summarize(df, delta=0.01):
    """rates (with Wilson 95% CIs added by the caller): sign flips, false claims (reported >= delta while truth < delta), survival share."""
    out = []
    for key, g in df.groupby(["cmp", "design", "n", "K_small", "K_big"]):
        for kind, rd, td in [("naive", "rep_diff", "true_diff"), ("holdout30", "hold_diff", "hold_true_diff")]:
            claim = g[rd] >= delta
            out.append(dict(cmp=key[0], design=key[1], n=key[2], K_small=key[3], K_big=key[4], report=kind, reps=len(g),
                            mean_reported=g[rd].mean(), mean_true=g[td].mean(),
                            sign_flip=float((np.sign(g[rd]) != np.sign(g[td])).mean()),
                            claim_rate=float(claim.mean()),
                            false_claim=float((claim & (g[td] < delta)).mean()),
                            false_given_claim=float((claim & (g[td] < delta)).sum() / max(claim.sum(), 1)),
                            survive_share=float(g.loc[claim, td].mean() / g.loc[claim, rd].mean()) if claim.sum() > 5 else np.nan))
    return pd.DataFrame(out)
