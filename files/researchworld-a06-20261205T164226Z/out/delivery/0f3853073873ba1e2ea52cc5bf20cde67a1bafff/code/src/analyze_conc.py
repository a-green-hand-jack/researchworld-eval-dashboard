"""Conclusion-level rates (E5) from replicate files of run_synth_conc.py (or the real-arm equivalent).
usage: analyze_conc.py 'GLOB/conc_*.parquet' OUT.csv[.gz] ARM   -> results/conclusions_<arm>.csv.gz
Rates are over replicates (= independent A/B pairs in the primary design); Wilson 95% CI = binomial MC error (ignores dependence of replicates drawn
from one finite universe); survive_share CI = percentile bootstrap over replicates (the claims are resampled with their differences)."""
import sys, glob, numpy as np, pandas as pd

KEYS = ["pool_struct", "pool_tau", "pool_base", "pool_poolseed", "cmp", "design", "n", "K_small", "K_big"]
DELTAS = (0.01, 0.02)
REPORTS = [("naive", "rep_diff", "true_diff"), ("holdout30", "hold_diff", "hold_true_diff")]
COMPARISONS = {"tuned_vs_untuned": "tuned (random search K_big) vs untuned seed prompt (outside the search), both scored on the same search items",
               "tuned_small_vs_untuned": "tuned (random search K_small) vs untuned seed prompt",
               "unequal_budget": "random search K_big (A) vs random search K_small (B), same n, equal-quality pool when tau=0",
               "optimizer_sh_vs_random": "successive halving (A) vs random search (B), same K_big and n",
               "optimizer_adaptive_vs_random": "adaptive proposal (A) vs random search (B), same K_big and n"}

def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d

def summarize(df, B=300, seed=0, keys=KEYS):
    rng = np.random.default_rng(seed); out = []
    for key, g in df.groupby(keys, observed=True):
        for rep_name, rd, td in REPORTS:
            r = g[rd].values.astype(float); t = g[td].values.astype(float); R = len(g)
            flip = np.sign(r) != np.sign(t)
            for delta in DELTAS:
                claim = r >= delta; false = claim & (t < delta); nc = int(claim.sum())
                row = dict(zip(keys, key)); row.update(report=rep_name, delta=delta, n_reps=R, mean_reported=r.mean(), mean_true=t.mean(),
                                                        sign_flip=flip.mean(), claim_rate=claim.mean(), false_claim=false.mean(),
                                                        false_given_claim=false.sum() / nc if nc else np.nan, n_claims=nc)
                for nm, k, nn in [("sign_flip", flip.sum(), R), ("claim_rate", nc, R), ("false_claim", false.sum(), R), ("false_given_claim", false.sum(), nc)]:
                    row[nm + "_lo"], row[nm + "_hi"] = wilson(k, nn) if nn > 0 else (np.nan, np.nan)
                if nc >= 20:
                    row["survive_share"] = t[claim].mean() / r[claim].mean()
                    idx = rng.integers(0, nc, (B, nc)); rc, tc = r[claim], t[claim]
                    bs = tc[idx].mean(1) / rc[idx].mean(1); row["survive_share_lo"], row["survive_share_hi"] = np.percentile(bs, [2.5, 97.5])
                else: row["survive_share"] = row["survive_share_lo"] = row["survive_share_hi"] = np.nan
                out.append(row)
    o = pd.DataFrame(out)
    o["comparison"] = o.cmp; o = o.drop(columns="cmp")
    o["rule"] = ("claim = reported A-B >= delta (" + o.report + " report); sign_flip = sign(reported A-B) != sign(true A-B on T); false_claim = claim while true A-B < delta; "
                 "false_given_claim = false_claim / claim; survive_share = mean true / mean reported difference among claims; " + o.comparison.map(COMPARISONS))
    return o

if __name__ == "__main__":
    fs = sorted(glob.glob(sys.argv[1])); df = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    assert not df.duplicated(KEYS + ["rep"]).any(), "duplicate replicate rows"
    cnt = df.groupby(KEYS, observed=True).size(); assert cnt.nunique() == 1, f"replicates per cell differ: {cnt.unique()}"
    o = summarize(df); o.insert(0, "arm", sys.argv[3]); o.to_csv(sys.argv[2], index=False)
    print(len(fs), "files; cells", len(cnt), "reps per cell", cnt.iloc[0], "rows", len(o))
