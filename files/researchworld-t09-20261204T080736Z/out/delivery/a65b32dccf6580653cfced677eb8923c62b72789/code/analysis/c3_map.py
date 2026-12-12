"""C3 (win/lose map) and Fig. 5 data: paired difference of log RMSE between an estimator A and a comparator B on the same assignments and noise,
pooled over the independent graph instances of a setting (graph family, design, p, outcome). dlog = log RMSE_A - log RMSE_B; its SE is the
influence-function SE from the paired per-rep squared errors: IF_i = 0.5 (e_A,i^2/m_A - e_B,i^2/m_B), SE = sd(IF)/sqrt(n_pairs). Verdict (design.md
amendment 2): A wins if dlog < -2 SE, loses if dlog > 2 SE, else tie (undecided at this R). Pairs use only the reps where both are finite; `n_pairs` and
`n_nan_pairs` are columns. Han-Ugander (`hu`, R=150 in e3b_hu, same keys/seeds) is paired on the first 150 reps of the main grid.
Usage: c3_map.py <grid> [<grid_hu>] ; output results/summary/c3_paired_<grid>.csv"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
import numpy as np, pandas as pd
import common as C

A_SET = ("reg_frac", "reg_frac_cov", "reg_poly2", "chin_frac")

def wide(grid, extra=None):
    d = os.path.join(C.RES, grid); out = []
    for f in sorted(os.listdir(d)):
        if not f.endswith(".parquet"): continue
        df = pd.read_parquet(os.path.join(d, f))
        w = df.pivot_table(index=["outcome", "rep"], columns="estimator", values="err", observed=True)
        st = df[df.estimator.str.startswith("hajek")].groupby(["outcome", "estimator"], observed=True).share_T.mean() if "share_T" in df else None
        m = df.iloc[0]
        w = w.reset_index(); w["graph"] = m.graph; w["design"] = m.design; w["p"] = float(m.p); w["gseed"] = int(m.gseed); w["cell"] = f
        out.append(w)
    return pd.concat(out, ignore_index=True)

def paired(w, ests):
    rows = []
    for (graph, design, p, oc), g in w.groupby(["graph", "design", "p", "outcome"]):
        for a in A_SET:
            if a not in ests or a not in g: continue
            for b in ests:
                if b == a or b not in g: continue
                gg = g[[a, b]].dropna(); n = len(gg)
                if n < 20: continue
                ea, eb = gg[a].values ** 2, gg[b].values ** 2; ma, mb = ea.mean(), eb.mean()
                if ma <= 0 or mb <= 0: continue
                IF = 0.5 * (ea / ma - eb / mb); d = 0.5 * (np.log(ma) - np.log(mb)); se = IF.std(ddof=1) / np.sqrt(n)
                rows.append(dict(graph=graph, design=design, p=p, outcome=oc, A=a, B=b, n_pairs=n, n_nan_pairs=len(g) - n, rmse_A=np.sqrt(ma), rmse_B=np.sqrt(mb),
                                 frac_defined_pairs=n / len(g), dlog_rmse=d, dlog_se=se, ratio_rmse=np.exp(d), z=d / se if se > 0 else np.nan))
    r = pd.DataFrame(rows)
    r["verdict"] = np.where(r.dlog_rmse < -2 * r.dlog_se, "A_wins", np.where(r.dlog_rmse > 2 * r.dlog_se, "A_loses", "tie"))
    # equivalence band (design.md amendment 8): |dlog RMSE| < 0.05 (RMSEs within 5%) is a tie in the headline wording whatever the 2-SE verdict says;
    # `in_scope` = False for Hajek outside cluster designs (it is defined for the cluster design's exposure probabilities; under Bernoulli it is undefined in most replicates)
    r["equivalent"] = r.dlog_rmse.abs() < 0.05
    r["in_scope"] = ~(r.B.str.startswith("hajek") & (r.design != "cluster"))
    return r

if __name__ == "__main__":
    grid = sys.argv[1]; w = wide(grid)
    ests = [c for c in w.columns if c not in ("outcome", "rep", "graph", "design", "p", "gseed", "cell")]
    r = paired(w, ests)
    if len(sys.argv) > 2:
        wh = wide(sys.argv[2]); wm = w[w.rep < 150][["outcome", "rep", "graph", "design", "p", "gseed"] + [a for a in A_SET if a in w]]
        mh = wm.merge(wh[["outcome", "rep", "graph", "design", "p", "gseed", "hu"]], on=["outcome", "rep", "graph", "design", "p", "gseed"], how="inner")
        ph = paired(mh, ["hu"] + [a for a in A_SET if a in w]); r = pd.concat([r, ph[ph.B == "hu"]], ignore_index=True)  # hu block: only the pairs with hu (others are on the full grid)
    # share of units with full exposure in the HT/Hajek estimator (mean over cells of the setting)
    s = pd.read_csv(os.path.join(C.RES, "summary", grid + "_cells.csv"), keep_default_na=False, na_values=[""])
    if "share_T" in s:
        sh = s[s.estimator == "hajek_1"].groupby(["graph", "design", "p", "outcome"]).share_T.mean().rename("ht_share_full_T").reset_index()
        r = r.merge(sh, on=["graph", "design", "p", "outcome"], how="left")
    out = os.path.join(C.RES, "summary", f"c3_paired_{grid}.csv"); r.to_csv(out, index=False, float_format="%.5g"); print(out, len(r))
    # identical estimators on a cell (e.g. oracle_exposure = reg_frac when the form is linear in the fraction): SE = 0, verdict "identical"
    r["identical"] = (r.dlog_se == 0) & (r.dlog_rmse == 0); r.loc[r.identical, "verdict"] = "identical"
    r.to_csv(out, index=False, float_format="%.5g")
    assert r.dlog_se.notna().all() and ((r.dlog_se > 0) | r.identical).all()
    a = r[(r.A == "reg_frac") & r.B.isin(["dim", "hajek_1", "chin_frac", "reg_poly2", "oracle_form", "yu", "hu", "reg_frac_cov"])]
    print(a.groupby(["B", "verdict"]).size().unstack(fill_value=0).to_string())
