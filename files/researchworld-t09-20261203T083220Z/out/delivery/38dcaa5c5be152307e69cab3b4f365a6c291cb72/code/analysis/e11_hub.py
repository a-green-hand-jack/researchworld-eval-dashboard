"""Post-hoc check (e11): does the degree loading of the baseline drive the under-coverage of OLS-rho on hub-dominated graphs?

Writes paper/tables/tab_hub.tex and the 'e11' block of results/summary.json.
"""
import numpy as np
from .common import *


def e11():
    d = load("e11")
    d = d[d["estimator"].isin(["ols_rho", "ols_rich"])]
    L, summ = [], {}
    for gk in ("egofb", "stanford3"):
        for bd in (0.0, 0.5, 1.0):
            for est in ("ols_rho", "ols_rich"):
                x = d[(d["graph"] == gk) & (d["wk_base_deg"] == bd) & (d["estimator"] == est) & (d["p"] == 0.5)]
                if len(x) == 0:
                    continue
                r = dict(cover=float(x["cover"].mean()), sd_over_se=float((x["sd"] / x["se_mean"]).mean()), worlds=int(len(x)))
                summ[f"{gk}|{est}|{bd}"] = r
                en = EST_STYLE[est][0].replace("rho", "$\\rho$")
                L.append(f"{GRAPH_LABEL[gk]} & {bd:g} & {en} & {r['cover']:.2f} & {r['sd_over_se']:.2f} & {r['worlds']} \\\\")
    open(os.path.join(TABS, "tab_hub.tex"), "w").write(
        "\\begin{tabular}{@{}llcccc@{}}\n\\toprule\ngraph & degree loading & estimator & coverage (HC1) & sd / mean SE & worlds \\\\\n\\midrule\n" + "\n".join(L) + "\n\\bottomrule\n\\end{tabular}\n")
    k = {}
    for key, name in (("egofb|ols_rho|0.0", "EgoLoadZero"), ("egofb|ols_rho|1.0", "EgoLoadOne"), ("stanford3|ols_rho|0.5", "StanHalf")):
        if key in summ:
            k[name + "Cover"] = f"{summ[key]['cover']:.2f}"; k[name + "SdSe"] = f"{summ[key]['sd_over_se']:.1f}"
    put_summary("e11", k)
    put_summary("e11_cells", summ)
    return summ


if __name__ == "__main__":
    import json
    print(json.dumps(e11(), indent=1, default=float))
