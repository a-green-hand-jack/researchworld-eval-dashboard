"""C9 / Table 4: what determines the error. Additive regressions of log RMSE, log SD and log |bias| on factor groups, pooled over E3, E4, E5 (all estimators
for which the cell metric is defined) and E7 if present. Factor groups: estimator, mechanism family (kind[:shape]), graph family (+ real-graph flag), design (type,
clustering), and numeric log n, log mean degree, log sigma, gamma. Variance share of a group = its Shapley (LMG) share of the R^2 of the additive model.
Standardised effects of the numeric terms: coefficient x SD(term) / SD(response). Intervals: percentile bootstrap over graph configurations (gid), B = 200.
|bias| is floored at its Monte-Carlo SE (bias_se) before the log, so that cells without detectable bias enter at the noise level."""
import itertools
from common import *

rng = np.random.default_rng(3)
frames = []
for e in ("e03", "e04", "e05", "e07"):
    if os.path.isdir(os.path.join(RES, e)) and glob.glob(os.path.join(RES, e, "part_*.csv")):
        d = add_gid(load(e)); d["exp"] = e; frames.append(d)
D = pd.concat(frames, ignore_index=True)
D = D[D.rmse.notna() & (D.rmse > 0) & (D.sd > 0)].copy()
D["mechanism"] = mech_label(D)
D["graph"] = D.graph_kind.astype(str)
D["design"] = D.design_type.astype(str) + ":" + D.design_clustering.astype(object).fillna("-").astype(str)
D["lrmse"], D["lsd"] = np.log(D.rmse), np.log(D.sd)
D["lbias"] = np.log(np.maximum(D.bias.abs(), D.bias_se))
D["ln"], D["ld"], D["ls"] = np.log(D.n), np.log(D.g_mean_deg), np.log(D.sigma)
D["gam"] = D.mech_gamma.fillna(0.0).abs()
GROUPS = {"estimator": ["estimator"], "mechanism": ["mechanism"], "graph family": ["graph"], "design": ["design"],
          "n, mean degree, sigma": ["ln", "ld", "ls"], "gamma": ["gam"]}


def group_blocks(df):
    """Design columns of every group (intercept separate): dict group -> (n, k) array; numeric groups are standardised."""
    blocks = {}
    for g, cs in GROUPS.items():
        cols = []
        for c in cs:
            if df[c].dtype == object or str(df[c].dtype).startswith(("str", "category")):
                cols.append(pd.get_dummies(df[c], drop_first=True, dtype=float).values)
            else:
                cols.append(df[[c]].values.astype(float))
        blocks[g] = np.column_stack(cols)
    return blocks


NAMES = list(GROUPS)
BLK = group_blocks(D)
XALL = np.column_stack([np.ones(len(D))] + [BLK[g] for g in NAMES])
SLICE, o = {}, 1
for g in NAMES:
    SLICE[g] = np.arange(o, o + BLK[g].shape[1]); o += BLK[g].shape[1]


def r2_from_gram(G, c, yy, idx, sst):
    """R^2 of the regression on columns idx from the Gram matrix G = X'X, c = X'y, yy = y'y."""
    Gi = G[np.ix_(idx, idx)]
    b = np.linalg.lstsq(Gi, c[idx], rcond=1e-10)[0]
    return 1 - (yy - b @ c[idx]) / sst


def shapley_pick(pick, y):
    from math import factorial
    X = XALL[pick]; t = D[y].values[pick]
    G, c, yy = X.T @ X, X.T @ t, t @ t
    sst = ((t - t.mean()) ** 2).sum()
    k = len(NAMES)
    cache = {}
    for r in range(k + 1):
        for sub in itertools.combinations(range(k), r):
            idx = np.concatenate([[0]] + [SLICE[NAMES[i]] for i in sub]).astype(int)
            cache[sub] = r2_from_gram(G, c, yy, idx, sst) if sub else 0.0
    sh = {}
    for i in range(k):
        v = 0.0
        for r in range(k):
            for sub in itertools.combinations([j for j in range(k) if j != i], r):
                v += factorial(r) * factorial(k - r - 1) / factorial(k) * (cache[tuple(sorted(sub + (i,)))] - cache[sub])
        sh[NAMES[i]] = v
    return sh, cache[tuple(range(k))]


def coefs_pick(pick, y):
    X = XALL[pick]; t = D[y].values[pick]
    return np.linalg.lstsq(X.T @ X, X.T @ t, rcond=1e-10)[0], t


out = dict(n_rows=len(D), n_cells=int(D.groupby(["exp", "cell"]).ngroups), n_graph_configs=int(D.gid.nunique()), experiments=sorted(D.exp.unique().tolist()))
gl = [np.flatnonzero(D.gid.values == g) for g in np.unique(D.gid.values)]
rows = []
for y in ("lrmse", "lsd", "lbias"):
    allrows = np.arange(len(D)); sh, tot = shapley_pick(allrows, y)
    boots = []
    for _ in range(200):
        pick = np.concatenate([gl[i] for i in rng.integers(0, len(gl), len(gl))])
        sb, tb = shapley_pick(pick, y)
        boots.append(list(sb.values()) + [tb])
    boots = np.array(boots)
    for j, (g, v) in enumerate(sh.items()):
        rows.append(dict(response=y, group=g, share_of_total_variance=v, lo=float(np.quantile(boots[:, j], .025)), hi=float(np.quantile(boots[:, j], .975))))
    rows.append(dict(response=y, group="(model R^2)", share_of_total_variance=tot, lo=float(np.quantile(boots[:, -1], .025)), hi=float(np.quantile(boots[:, -1], .975))))
    # interaction check: estimator x mechanism
    Xb = XALL; inter = pd.get_dummies(D.estimator + "|" + D.mechanism, drop_first=True, dtype=float).values
    X2 = np.column_stack([Xb, inter]); t = D[y].values
    b2 = np.linalg.lstsq(X2, t, rcond=1e-10)[0]
    rows.append(dict(response=y, group="(R^2 with estimator x mechanism interaction)",
                     share_of_total_variance=float(1 - ((t - X2 @ b2) ** 2).sum() / ((t - t.mean()) ** 2).sum())))
vs = pd.DataFrame(rows)
vs.to_csv(os.path.join(OUT, "c9_variance_shares.csv"), index=False)
# standardised effects of numeric terms (full additive model), bootstrap over graph configurations
num = ["ln", "ld", "ls", "gam"]
eff = []
numcol = {"ln": SLICE["n, mean degree, sigma"][0], "ld": SLICE["n, mean degree, sigma"][1], "ls": SLICE["n, mean degree, sigma"][2], "gam": SLICE["gamma"][0]}


def std_effects(pick, y):
    b, t = coefs_pick(pick, y)
    return {c: float(b[numcol[c]] * D[c].values[pick].std() / t.std()) for c in num}


for y in ("lrmse", "lsd", "lbias"):
    pt = std_effects(np.arange(len(D)), y)
    bs = [std_effects(np.concatenate([gl[i] for i in rng.integers(0, len(gl), len(gl))]), y) for _ in range(200)]
    for c in num:
        v = np.array([b[c] for b in bs])
        eff.append(dict(response=y, term=c, standardised_effect=pt[c], lo=float(np.quantile(v, .025)), hi=float(np.quantile(v, .975)),
                        raw_coef=float(pt[c] * D[y].std() / D[c].std())))
ef = pd.DataFrame(eff)
ef.to_csv(os.path.join(OUT, "c9_standardised_effects.csv"), index=False)
out["variance_shares"] = rows; out["standardised_effects"] = eff
save("c9_variance.json", out)
print(vs.round(3).to_string()); print(ef.round(3).to_string())
