"""E4 / R3: is log price within a rule predicted by the rule-specific gap alone?  price = depth_min at the ceiling budget (B=100) from E1,
y = log(depth/m).  Gap = A_leader - A_target in the rule's own aggregate (score points for mean/median/min, rank-score for Borda, task wins for
plurality, pairwise wins for Copeland).  Extra predictors: target and leader dispersion (std across tasks), mean headroom of the target.
Fit on the first board, evaluate held-out on the others; also grouped 5-fold CV (by family) within the fit board.
Held-out columns per test board tb: r2_heldout_tb (coefficients fitted on the fit board, applied as they are; _lo/_hi: wider of the incumbent- and
family-clustered 95% bootstrap over test rows), r2_shift_tb (same slopes, intercept re-estimated on the test board: removes the board-level offset
from m and the score scale), r2_cvgap_tb / r2_cvfull_tb (grouped 5-fold CV by family on the test board itself, gap only / gap+disp+headroom, with
_lo/_hi on the paired difference r2_cvfull - r2_cvgap as dcv_tb, dcv_tb_lo, dcv_tb_hi).
Usage: analyze_e4.py OUT_CSV FIT_BOARD:E1_CSV [TEST_BOARD:E1_CSV ...]   boards: helm, olb6, olb_fine"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ltb import boards as BD
from ltb.rules import aggregate
from ltb.families import helm_family, olb_family
from ltb.stats import cluster_boot

def kw(rule, m):
    return {"mean": ("lin", dict(a=np.ones(m) / m)), "micro": None}.get(rule, (rule, {}))

def feats(board, csv):
    bd = {"helm": BD.load_helm, "olb6": BD.load_olb_main, "olb_fine": BD.load_olb_fine}[board](); S = bd.S; N, m = S.shape
    d = pd.read_csv(csv); d = d[(d.B == 100) & (d.own_rank > 1) & d.feas.astype(bool) & (d.depth_min > 0)]
    idx = {n: i for i, n in enumerate(bd.models)}; rows = []
    for rule, g in d.groupby("rule"):
        spec = kw(rule, m)
        if spec is None: continue
        A = aggregate(spec[0], S, **spec[1])
        for _, r in g.iterrows():
            t = idx[r.target]; l = idx[r.leader]
            rows.append(dict(board=board, rule=rule, target=r.target, inc=r.leader, fam=helm_family(r.target) if board == "helm" else olb_family(r.target),
                             gap=A[l] - A[t], disp_t=S[t].std(), disp_l=S[l].std(), headroom=(100 - S[t]).mean(), y=np.log(r.depth_min / m)))
    return pd.DataFrame(rows)

def fit(X, y):
    X1 = np.column_stack([np.ones(len(X)), X]); beta, *_ = np.linalg.lstsq(X1, y, rcond=None); return beta
def pred(beta, X): return np.column_stack([np.ones(len(X)), X]) @ beta
def r2(y, p): return 1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum()
SPECS = {"gap": ["lg"], "gap+disp": ["lg", "disp_t", "disp_l"], "gap+disp+headroom": ["lg", "disp_t", "disp_l", "headroom"]}

def cvpred(tr, cols):
    fams = tr.fam.unique(); rng = np.random.default_rng(0); fold = dict(zip(fams, rng.integers(0, 5, len(fams)))); f = tr.fam.map(fold).values; pc = np.zeros(len(tr))
    for k in range(5):
        bk = fit(tr[cols].values[f != k], tr.y.values[f != k]); pc[f == k] = pred(bk, tr[cols].values[f == k])
    return pc
def wide(fn, te):
    """fn(rows)->scalar over a bootstrap resample of positions; wider of incumbent- and family-clustered percentile CIs."""
    ix = np.arange(len(te)); out = []
    for c in (te.inc.values, te.fam.values):
        _, lo, hi = cluster_boot(ix, c, lambda i: fn(i.astype(int)), n=1000); out.append((lo, hi))
    return min(o[0] for o in out), max(o[1] for o in out)

out = sys.argv[1]; fb, fc = sys.argv[2].split(":"); tests = [a.split(":") for a in sys.argv[3:]]
F = {fb: feats(fb, fc)}; F.update({b: feats(b, c) for b, c in tests})
for f in F.values(): f["lg"] = np.log(f.gap.clip(lower=1e-9))
rows = []
for rule in sorted(F[fb].rule.unique()):
    tr = F[fb][F[fb].rule == rule]
    if len(tr) < 15: continue
    for spec, cols in SPECS.items():
        b = fit(tr[cols].values, tr.y.values); row = dict(rule=rule, spec=spec, fit_board=fb, n_fit=len(tr), r2_fit=r2(tr.y.values, pred(b, tr[cols].values)))
        fams = tr.fam.unique(); rng = np.random.default_rng(0); fold = dict(zip(fams, rng.integers(0, 5, len(fams)))); f = tr.fam.map(fold).values; pc = np.zeros(len(tr))
        for k in range(5):
            bk = fit(tr[cols].values[f != k], tr.y.values[f != k]); pc[f == k] = pred(bk, tr[cols].values[f == k])
        row["r2_cv_fam"] = r2(tr.y.values, pc)
        for tb in [t[0] for t in tests]:
            te = F[tb][F[tb].rule == rule]
            row[f"n_{tb}"] = len(te)
            if len(te) >= 15:
                pt = pred(b, te[cols].values); y = te.y.values; row[f"r2_heldout_{tb}"] = r2(y, pt)
                row[f"r2_heldout_{tb}_lo"], row[f"r2_heldout_{tb}_hi"] = wide(lambda i: r2(y[i], pt[i]), te)
                ps = pt + (y - pt).mean(); row[f"r2_shift_{tb}"] = r2(y, ps)
                row[f"r2_shift_{tb}_lo"], row[f"r2_shift_{tb}_hi"] = wide(lambda i: r2(y[i], pt[i] + (y[i] - pt[i]).mean()), te)
                if spec == "gap":
                    pg = cvpred(te, SPECS["gap"]); pf = cvpred(te, SPECS["gap+disp+headroom"])
                    row[f"r2_cvgap_{tb}"] = r2(y, pg); row[f"r2_cvfull_{tb}"] = r2(y, pf); row[f"dcv_{tb}"] = r2(y, pf) - r2(y, pg)
                    row[f"dcv_{tb}_lo"], row[f"dcv_{tb}_hi"] = wide(lambda i: r2(y[i], pf[i]) - r2(y[i], pg[i]), te)
            else: row[f"r2_heldout_{tb}"] = np.nan
            row[f"corr_gap_{tb}"] = np.corrcoef(te.lg, te.y)[0, 1] if len(te) >= 15 else np.nan
        rows.append(row)
R = pd.DataFrame(rows); R.to_csv(out, index=False); print(R.round(3).to_string())
