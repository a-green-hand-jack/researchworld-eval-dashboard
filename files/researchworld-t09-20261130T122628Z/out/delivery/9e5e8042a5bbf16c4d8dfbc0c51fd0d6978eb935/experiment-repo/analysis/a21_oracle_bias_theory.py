"""Oracle bias on sat_count c = 3 (experiment-repo#15, from story-repo#15; post hoc). The Oracle regresses on [1, z, tanh(s/c)], the correct form, but the unit baselines a_i
(drawn once per graph, N(0, sa^2)) are unobserved and, on one graph, correlate by chance with the unit's expected feature E[tanh(s_i/c)] (a function of its degree).
Plug-in (population least-squares, pooled over units and Bernoulli(p) assignments; z is independent of the neighbour count, so Cov(z, g) = Cov(z, a) = 0 pooled):
    bias_tau = mean_i tanh(d_i/c) * Cov(g, a) / Var(g),   Cov(g, a) = mean_i E[g_i] a_i - gbar abar,  Var(g) = mean_i E[g_i^2] - gbar^2,
    E[g_i] = E tanh(Bin(d_i, p)/c).  Its sampling distribution over graph draws is a mean-zero normal of SD about c0 / sqrt(n), c0 = mean tanh(d/c) sd_i(E g_i) sa / Var(g)
    (computed from the degree distribution, no a_i needed). Compared with the measured signed Oracle bias of E9 (n = 500..32000, gamma = 1) and E13 (gamma = 1) and, when present, E13b."""
import numpy as np, pandas as pd, os
from scipy.stats import binom
from common import load, save, OUT
from gatesim.runner import Cache, crc
from gatesim.mechanisms import Mechanism

p, c = 0.5, 3.0


def theory(gcfg, sa=1.0, count_scale=c):
    cache = Cache()
    gkey, (A, info, ctx) = cache.get_graph(gcfg)
    mech = Mechanism("sat_count", gamma=1.0, count_scale=count_scale, sa=sa, seed=crc(gkey, "mech")).bind(ctx)
    d = ctx.d.astype(int)
    Eg = np.zeros(len(d)); Eg2 = np.zeros(len(d))
    for dd in np.unique(d):
        k = np.arange(dd + 1); w = binom.pmf(k, dd, p); t = np.tanh(k / count_scale)
        m = d == dd
        Eg[m] = (w * t).sum(); Eg2[m] = (w * t ** 2).sum()
    gbar, var_g = Eg.mean(), Eg2.mean() - Eg.mean() ** 2
    cov = (Eg * mech.a).mean() - gbar * mech.a.mean()
    dg = np.tanh(d / count_scale).mean()
    sd_unit = Eg.std()
    return dict(pred_bias=dg * cov / var_g, c0=dg * sd_unit * sa / var_g, n=len(d))


def cell_graph(r):
    g = dict(kind=r.graph_kind, n=int(r.graph_n), d=int(r.graph_d), seed=int(r.graph_seed))
    if r.graph_kind == "sbm":
        g.update(k=int(r.graph_k), mu=float(r.graph_mu))
    return g


rows = []
for exp, src in (("e09", "E9"), ("e13", "E13"), ("e13b", "E13b")):
    try:
        df = load(exp)
    except ValueError:
        continue
    df = df[(df.mech_kind == "sat_count") & (df.estimator == "Oracle") & (df.mech_gamma == 1.0)]
    for _, r in df.iterrows():
        t = theory(cell_graph(r))
        rows.append(dict(src=src, graph=r.graph_kind, seed=int(r.graph_seed), n=int(r.graph_n), obs_bias=r.bias, obs_se=r.bias_se,
                         pred_bias=t["pred_bias"], c0=t["c0"], obs_sqrt_n=abs(r.bias) * np.sqrt(r.graph_n), pred_sqrt_n=abs(t["pred_bias"]) * np.sqrt(r.graph_n)))
out = pd.DataFrame(rows).sort_values(["src", "graph", "seed", "n"])
out["z_obs_minus_pred"] = (out.obs_bias - out.pred_bias) / out.obs_se
out.to_csv(os.path.join(OUT, "e13_oracle_bias_theory.csv"), index=False)
print(out.round(4).to_string())
x = out[out.n >= 2000]
res = dict(n_cells=len(x), corr_obs_pred=float(np.corrcoef(x.obs_bias, x.pred_bias)[0, 1]),
           median_abs_diff=float((x.obs_bias - x.pred_bias).abs().median()), median_z=float(x.z_obs_minus_pred.abs().median()),
           rms_z=float(np.sqrt((x.z_obs_minus_pred ** 2).mean())), c0_range=[float(x.c0.min()), float(x.c0.max())])
save("e13_oracle_bias_theory.json", res)
print(res)

# ---- E13b: the four E13 cells at n = 32000 on a new graph seed (seed 2), and seeds 3, 4 (gamma = 1); Oracle and cubic regression, all gammas
from scipy.stats import norm
e13b = load("e13b")
e13b = e13b[(e13b.mech_kind == "sat_count") & e13b.estimator.isin(["Oracle", "OLS_poly3"])].copy()
e13b["abs_bias"] = e13b.bias.abs()
e13b["bias_sqrt_n"] = e13b.abs_bias * np.sqrt(e13b.graph_n)
e13b["mc_se_sqrt_n"] = e13b.bias_se * np.sqrt(e13b.graph_n)
c0 = out.c0.mean()
# two-sided tail probability of |bias| sqrt(n) at least this large if the bias is N(0, c0^2 / n) over graph draws (c0 from the degree distribution)
e13b["tail_p_half_normal"] = 2 * norm.sf(e13b.bias_sqrt_n / c0)
cols = ["graph_kind", "graph_seed", "mech_gamma", "estimator", "bias", "bias_se", "abs_bias", "bias_sqrt_n", "mc_se_sqrt_n", "tail_p_half_normal", "sd", "rmse"]
t = e13b[cols].sort_values(["estimator", "graph_kind", "graph_seed", "mech_gamma"])
t.to_csv(os.path.join(OUT, "e13b_n32000.csv"), index=False)
print(t.round(4).to_string())
orc = e13b[(e13b.estimator == "Oracle") & (e13b.mech_gamma == 1.0)]
# all Oracle |bias| sqrt(n) at gamma = 1 (E9 n >= 2000, E13, E13b): is the spread that of |N(0, c0^2)|?
allo = out[out.n >= 2000]
res2 = dict(c0_mean=float(c0), e13b_oracle_abs_bias=[float(v) for v in orc.abs_bias], e13b_oracle_sqrt_n=[float(v) for v in orc.bias_sqrt_n],
            e13b_oracle_abs_bias_range=[float(orc.abs_bias.min()), float(orc.abs_bias.max())],
            seed2_cells_abs_bias=[float(v) for v in e13b[(e13b.estimator == "Oracle") & (e13b.graph_seed == 2)].abs_bias],
            all_oracle_sqrt_n_mean=float(allo.obs_sqrt_n.mean()), all_oracle_sqrt_n_median=float(allo.obs_sqrt_n.median()), all_oracle_cells=int(len(allo)),
            half_normal_mean=float(c0 * np.sqrt(2 / np.pi)), half_normal_median=float(c0 * norm.ppf(0.75)),
            ks_p=None)
from scipy.stats import kstest
res2["ks_p"] = float(kstest(allo.obs_sqrt_n / c0, lambda x: 2 * norm.cdf(x) - 1).pvalue)
res.update(res2)
save("e13_oracle_bias_theory.json", res)
print(res2)

# ---- count of the refit table per independent comparison (graph, n, estimator): the two gamma rows share draws
M = pd.read_csv(os.path.join(OUT, "e13_floor_from_bias.csv"))
cnt = []
for v in ("nnls", "prim", "rms", "oracle0"):
    g = M.groupby(["graph", "n", "estimator"])["agrees_" + v].agg(["sum", "size"])
    cnt.append(dict(variant=v, rows_agree=int(M["agrees_" + v].sum()), rows=len(M), both_rows_agree=int((g["sum"] == 2).sum()), one_row_agrees=int((g["sum"] == 1).sum()),
                    neither_agrees=int((g["sum"] == 0).sum()), comparisons=len(g)))
cnt = pd.DataFrame(cnt)
cnt.to_csv(os.path.join(OUT, "e13_floor_comparisons.csv"), index=False)
print(cnt.to_string())
# the Oracle SD at n = 64000 and 128000 (source of the ratio 0.652-0.654 quoted in story-repo#15)
S = pd.read_csv(os.path.join(OUT, "e13_sd_law.csv"))
O = S[(S.estimator == "Oracle") & (S.src == "E13") & (S.gamma == 1.0)].pivot(index="graph", columns="n", values="sd_emp")
O["sd128_over_sd64"] = O[128000] / O[64000]
print(O.round(6).to_string())
