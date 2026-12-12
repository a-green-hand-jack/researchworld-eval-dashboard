"""Table 2: how many benchmarks are enough? Fixed-target protocol (targets = 30% of the benchmarks, never selectable; same targets for every k
and selector, so curves are comparable). k*(eps) = smallest k whose MSE <= (1+eps) * MSE of the same predictor given all candidate
benchmarks ('all others run'). Bootstrap over held-out families (2000 resamples); '>' = not reached within the candidates.
Also the share of the benchmark-mean predictor's MSE removed at k=3 and 5 ('R2').
usage: tab_required_k.py TAG [PROTOCOL] -> results/tables/required_k_<TAG>.csv, paper/tables/required_k.tex"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from common import *
import warnings; warnings.filterwarnings("ignore")
TAG = sys.argv[1] if len(sys.argv) > 1 else "ft30"; PROTO = "family"
EPS = [0.25, 0.5]
rows = []
for s in SUITES:
    d = load(s, PROTO, TAG)
    if d is None: continue
    models, fams = suite_models(d); B = Boot(models, fams, B=2000)
    ab = d[d.selector == "all_but_one"]; kfull = int(ab.k.max())
    allv = ab.groupby("model").mse_z.mean().reindex(models).values
    _, ball = B.mean(allv)
    ks = sorted(set(d[d.selector == "random"].k))
    for sel in ["random", "strat", "medoid", "fa_opt", "emp"]:
        curves = []
        for k in ks:
            v = per_model(d, sel, "fa", k).reindex(models).values
            curves.append(B.mean(v)[1])
        curves = np.array(curves)                 # nk x B
        pt = [B.mean(per_model(d, sel, "fa", k).reindex(models).values)[0] for k in ks]
        ptall = float(np.mean(allv))
        mean_mse = {k: B.mean(per_model(d, "none", "mean", k).reindex(models).values)[0] for k in ks}
        row = dict(suite=s, selector=sel, kfull=kfull, mse_all_others=ptall, n_models=len(models))
        for eps in EPS:
            ok = curves <= (1 + eps) * ball[None]
            first = np.where(ok.any(0), np.array(ks)[np.argmax(ok, 0)], 10 ** 6)
            point = next((k for k, m in zip(ks, pt) if m <= (1 + eps) * ptall), 10 ** 6)
            row[f"k{int(eps * 100)}"] = point
            row[f"k{int(eps * 100)}_lo"], row[f"k{int(eps * 100)}_hi"] = np.percentile(first, 2.5), np.percentile(first, 97.5)
        for k in (3, 5):
            if k in ks: row[f"R2_k{k}"] = 1 - pt[ks.index(k)] / mean_mse[k]
        row["R2_all_others"] = 1 - ptall / np.mean(list(mean_mse.values()))
        rows.append(row)
df = pd.DataFrame(rows); df.to_csv(os.path.join(TAB, f"required_k_{TAG}.csv"), index=False)
pd.set_option("display.width", 250); print(df.round(2).to_string())
