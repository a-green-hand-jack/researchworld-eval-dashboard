"""Table 1 / appendix tables: relative reduction of MSE (train-sd units^2) against random selection, FA predictor,
selection fitted on the historical models only; paired family-cluster bootstrap 95% CI.
usage: tab_selectors.py TAG PROTOCOL K [K ...]    -> results/tables/selectors_<PROTOCOL>_<TAG>.csv and paper/tables/selectors_<PROTOCOL>_<TAG>_k<K>.tex
Positive = lower error than random. Also reports the benchmark-mean predictor and the all-others-run reference as RMSE."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from common import *
import warnings; warnings.filterwarnings("ignore")
TAG, PROTO = sys.argv[1], sys.argv[2]; KS = [int(x) for x in sys.argv[3:]] or [3, 5, 10]
SELS = ["strat", "cover", "hub", "medoid", "qr", "fa_opt", "emp", "oracle"]
rows = []
for s in SUITES:
    d = load(s, PROTO, TAG)
    if d is None: continue
    models, fams = suite_models(d); B = Boot(models, fams, B=2000)
    for k in sorted(set(d[d.selector != "all_but_one"].k)):
        base = per_model(d, "random", "fa", k).reindex(models).values
        if np.isnan(base).all(): continue
        mean_pred = per_model(d, "none", "mean", k).reindex(models).values
        row = dict(suite=s, k=k, n_models=len(models), rmse_random=np.sqrt(np.mean(base)), rmse_mean_pred=np.sqrt(np.nanmean(mean_pred)))
        for sel in SELS:
            v = per_model(d, sel, "fa", k).reindex(models).values
            if np.isnan(v).all(): continue
            # relative reduction 1 - MSE_sel / MSE_rand, bootstrap over families jointly
            pt, bs = B.mean(v); pb, bb = B.mean(base)
            rel = 1 - bs / bb
            row[f"{sel}_red"] = 100 * (1 - pt / pb); row[f"{sel}_lo"] = 100 * np.percentile(rel, 2.5); row[f"{sel}_hi"] = 100 * np.percentile(rel, 97.5)
        rows.append(row)
df = pd.DataFrame(rows)
os.makedirs(TAB, exist_ok=True)
df.to_csv(os.path.join(TAB, f"selectors_{PROTO}_{TAG}.csv"), index=False)
print(df[df.k.isin(KS)].round(1).to_string())
