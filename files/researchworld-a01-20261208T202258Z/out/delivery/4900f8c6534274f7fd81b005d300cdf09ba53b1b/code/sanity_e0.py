"""E0: sanity gates and board facts -> results/e0_sanity.json."""
import sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_data import *
import boards as B

out = {}
sc, ne, off = load_helm(); off = off.reindex(sc.index)
macro = sc.mean(axis=1); micro = (sc * ne).sum(axis=1) / ne.sum(axis=1)
out["helm_official_vs_macro_mean_maxabsdiff"] = float((macro - off).abs().max())
out["helm_official_vs_micro_maxabsdiff"] = float((micro - off).abs().max())
out["helm_note"] = ("The HELM MMLU v1.13.0 all-subjects table has columns EM, inference time, #eval, ...; no mean-win-rate column. Its EM equals the macro mean of the "
                    "57 subject EMs (diff 0). The board's official aggregate is therefore the macro mean (an equal-weight mean), NOT a Borda-type mean win rate; "
                    "mean win rate is analysed as the counterfactual `borda` rule.")
out["helm_same_item_counts_all_models"] = bool((ne.nunique(axis=0) == 1).all())
d = load_ollb()
out["ollb_average_vs_mean_of_6_normalised_maxabsdiff"] = float((d[OLLB_TASKS].mean(axis=1) - d["Average ⬆️"]).abs().max())
out["ollb_raw_columns_are_unnormalised"] = bool((d[[t + " Raw" for t in OLLB_TASKS]].mean(axis=1) * 100 - d["Average ⬆️"]).abs().max() > 1)
facts = {}
for name, bd in [("HELM", B.helm_board(True)), ("OLLB dedup", B.ollb_board(True)), ("OLLB nodedup", B.ollb_board(False)), ("OLLB-raw dedup", B.ollb_board(True, raw=True))]:
    Z = (bd.S - bd.S.mean(0)) / bd.sd
    ev = np.linalg.svd(Z, compute_uv=False) ** 2
    top = np.argsort(-bd.official)[:20]
    facts[name] = dict(n_before_dedup=int(bd.n_before), n=int(bd.n), m=int(bd.m), first_factor_variance_share=float(ev[0] / ev.sum()),
                       task_sd=[float(x) for x in bd.sd], field_best=[float(x) for x in bd.best], contender20_official_min=float(bd.official[top[-1]]),
                       contender20_official_max=float(bd.official[top[0]]), leader=bd.models[top[0]],
                       gap_leader_to_20th=float(bd.official[top[0]] - bd.official[top[-1]]))
out["boards"] = facts
q, npairs, G = B.ollb_gain_quantile(0.9)
out["ollb_gain_pairs_with_base_on_board"] = int(npairs); out["ollb_gain_q90_per_task"] = dict(zip(OLLB_TASKS, map(float, q)))
out["ollb_gain_correlation"] = pd.DataFrame(G, columns=OLLB_TASKS).corr().round(3).to_dict()
json.dump(out, open("/hutian/repo/results/e0_sanity.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "boards"}, indent=1)[:1500]); print({k: (v["n"], v["m"], round(v["first_factor_variance_share"], 3)) for k, v in facts.items()})
