"""E6a-ii summary: crowd vs LLM-judge labels on the same 49,938 Arena-55k battles (potsawee), identical claims.
Reads results/e6a_arena/<source>__<adv>.csv and the shared label table; writes results/tables/e6a_arena_summary.csv (one row per judge x adversary)
and results/tables/e6a_arena_pairs.csv (per claim, crowd and judge side by side)."""
import glob, os, sys
import numpy as np, pandas as pd
from scipy.stats import spearmanr
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from payloads import JUDGES

NOTIE = "--notie" in sys.argv   # tie-handled variant: the battles with a decision in every label set (e6a_arena.py --notie)
R = "results/e6a_arena_notie" if NOTIE else "results/e6a_arena"
SUF = "_notie" if NOTIE else ""
cache = os.path.join(os.environ.get("FLIP_CACHE", "votes_cache"), "arena55k_judges.parquet")
lab = pd.read_parquet(cache)
full = lab
if NOTIE:
    lab = lab[(lab[[c for c in lab.columns if c not in ("id", "model_a", "model_b", "cluster")]] != 2).all(axis=1)]
rd = lambda f: pd.read_csv(f, dtype={"snapshot": str})
key = ["nameA", "nameB", "type", "k"]
out, pairs = [], []
for adv in ("remove", "flip"):
    cr = rd(f"{R}/crowd__{adv}.csv")
    assert not cr.duplicated(key).any() and cr.holds.all()
    for j in JUDGES:
        f = f"{R}/{j}__{adv}.csv"
        if not os.path.exists(f):
            print("MISSING", f)
            continue
        d = rd(f)
        assert len(d) == len(cr) and (d[key].fillna('').values == cr[key].fillna('').values).all(), f
        assert d.rev.nunique() == 1 and d.rev.iloc[0] == cr.rev.iloc[0], (f, d.rev.unique())
        assert d.kstar.notna().sum() == d.holds.sum() and (d.verified[d.holds] == True).all()
        m = cr[key + ["z", "kstar", "ratio", "p_boot", "n"]].merge(d[key + ["holds", "z", "kstar", "ratio", "p_boot", "n", "tie_share"]], on=key, suffixes=("_crowd", "_judge"))
        m.insert(0, "source", j); m["adv"] = adv
        pairs.append(m)
        h = m[m.holds]
        sc = lambda a, b: spearmanr(h[a], h[b])[0] if len(h) > 2 else np.nan
        agree = (lab[j] == lab["crowd"]).mean()
        tie_full = float((full[j] == 2).mean())   # the judge's tie share on all 49,938 battles
        out.append(dict(source=j, adv=adv, n_battles=len(lab), label_agree=agree, tie_share_judge_full=tie_full, tie_share=float(d.tie_share.iloc[0]), tie_share_crowd=float(cr.tie_share.iloc[0]),
                        claims=len(m), holds_judge=float(m.holds.mean()), n_hold=len(h),
                        z_crowd_med=h.z_crowd.median(), z_judge_med=h.z_judge.median(), spearman_z=sc("z_crowd", "z_judge"),
                        k_crowd_med=h.kstar_crowd.median(), k_judge_med=h.kstar_judge.median(), spearman_k=sc("kstar_crowd", "kstar_judge"),
                        ratio_crowd_med=h.ratio_crowd.median(), ratio_judge_med=h.ratio_judge.median(),
                        sup_crowd=float((h.p_boot_crowd >= .95).mean()), sup_judge=float((h.p_boot_judge >= .95).mean()),
                        factor_ratio=h.ratio_judge.median() / h.ratio_crowd.median()))
S = pd.DataFrame(out); P = pd.concat(pairs)
for c in ("label_agree", "tie_share", "holds_judge", "sup_crowd", "sup_judge"):
    assert S[c].between(0, 1).all(), c
os.makedirs("results/tables", exist_ok=True)
S.to_csv(f"results/tables/e6a_arena{SUF}_summary.csv", index=False)
P.to_csv(f"results/tables/e6a_arena{SUF}_pairs.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(S.round(3).to_string(index=False)); print(len(S), "rows;", S.source.nunique(), "judges")
for adv in ("remove", "flip"):
    s = S[S.adv == adv]
    print(adv, "Spearman(judge/crowd factor, judge tie share on all battles) =", round(spearmanr(s.factor_ratio, s.tie_share_judge_full)[0], 3), f"over {len(s)} judges")
