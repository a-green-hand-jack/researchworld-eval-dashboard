"""Question-level intervals for the MT-Bench contrasts (experiment-repo#10): reads results/controls/qboot_*.csv (run_controls_qboot.py: each replicate resamples the 80
questions with replacement in both label sources, redraws the one-vote-per-item and N=1367 arms, refits, re-runs the removal search), forms per replicate
the median over rank-pair claims (z >= 2 in both arms) of the difference in log kappa_m, and writes results/controls/qboot_summary.csv
(95% percentile interval over replicates; the point estimate stays the one of controls.csv)."""
import glob, numpy as np, pandas as pd
RES = "/hutian/repo/results/controls"
CON = {("label_contrast", "identical items, N equal"): ("gpt4_on_human_items", "human_one_per_item"),
       ("label_contrast", "all votes of each source"): ("gpt4_all", "human_all"),
       ("label_contrast", "human: all votes vs one per item"): ("human_all", "human_one_per_item"),
       ("matched_N", "MT-Bench human: N=1367 vs 3355"): ("human_N1367", "human_all")}


ORIG = {"gpt4_on_human_items": ("label.csv", "gpt4_on_human_items"), "human_one_per_item": ("label.csv", "human_one_per_item"), "gpt4_all": ("label.csv", "gpt4_all"),
        "human_all": ("label.csv", "human_all"), "human_N1367": ("mt_sub.csv", None)}


def orig_pairs(a, b):
    """rank pairs that enter the contrast in controls.csv: z >= 2 in some row of both original arms (controls_table.contrast)."""
    import controls_table as C
    def arm(n):
        f, v = ORIG[n]; t = C.prep(f"{RES}/{f}"); t = t[t.variant == v] if v else t
        return set(t[t.z_vote >= 2].pair)
    return sorted(arm(a) & arm(b))


def build():
    d = pd.concat([pd.read_csv(f).assign(rep=lambda x, k=k: x.rep + 250 * k) for k, f in enumerate(sorted(glob.glob(f"{RES}/qboot_[0-9].csv")))])  # shard k holds replicates 250k..250k+249
    d["Neff"] = 4.0 / d.se_model ** 2
    d["lk"] = np.log(d.k_best / (d.z_vote * np.sqrt(d.Neff))); d["pair"] = d.rank_i.astype(str) + "-" + d.rank_j.astype(str)
    rows = []
    for (c, lev), (a, b) in CON.items():
        x = d[d.arm == a].set_index(["rep", "pair"]); y = d[d.arm == b].set_index(["rep", "pair"])
        diff = (x.lk - y.lk).dropna().rename("dlk").to_frame(); diff["sig"] = (x.z_vote >= 2) & (y.z_vote >= 2)
        diff = diff.reset_index(); fixed = orig_pairs(a, b)
        r = dict(control=c, level=lev, qboot_reps=int(diff.rep.nunique()))
        for tag, sub in (("resel", diff[diff.sig]), ("fixed", diff[diff.pair.isin(fixed)])):
            med = sub.groupby("rep").dlk.median()
            if tag == "fixed":
                mn = sub.groupby("rep").dlk.mean()
                r.update(qboot_fixed_mean_median=float(mn.median()), qboot_fixed_mean_lo=float(np.percentile(mn, 2.5)), qboot_fixed_mean_hi=float(np.percentile(mn, 97.5)))
            r.update({f"qboot_{tag}_median": float(med.median()), f"qboot_{tag}_lo": float(np.percentile(med, 2.5)), f"qboot_{tag}_hi": float(np.percentile(med, 97.5)),
                      f"qboot_{tag}_n_claims": len(fixed) if tag == "fixed" else float(sub.groupby("rep").size().median())})
        rows.append(r)
    t = pd.DataFrame(rows)
    t["interval_qboot"] = ("95% percentile over replicates; each replicate resamples the 80 MT-Bench questions with replacement (all votes of a drawn question, in both label sources), redraws the one-vote-per-item / N=1367 arms, refits and re-runs the removal search; "
                           "statistic = median over claims of the difference in log kappa_m; 'fixed' = the claims (rank pairs) of the controls.csv contrast whatever their z in the replicate, 'resel' = claims with z>=2 in both arms of the replicate")
    t.to_csv(f"{RES}/qboot_summary.csv", index=False); print(t.drop(columns=["interval_qboot"]).T.to_string()); return t


if __name__ == "__main__": build()
