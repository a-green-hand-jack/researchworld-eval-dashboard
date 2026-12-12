"""E9 diagnostic for the E2 degree exponent of the SD (0.90 for ws beta=0.1 with a smooth baseline).
Per graph family (er; ws with rewiring beta), baseline (iid / smooth) and estimator, fit log SD = a + b_d log d_mean over the
five target degrees (4..64) at n=2000 (SD pools 3 graph instances x 100 replicates), with a 95% t-interval and a test
of b_d = 1/2. The SD at each target degree is also written (`sd_d<degree>`).
Usage: python code/analysis/ws_degree.py [results/E9.parquet] -> results/summary/E9_degree_slopes.csv"""
import os, sys
import numpy as np, pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, HERE)
from common import to_long, summarize

ROOT = os.path.dirname(os.path.dirname(HERE))


def main(path=None):
    path = path or os.path.join(ROOT, "results", "E9.parquet")
    df = pd.read_parquet(path)
    L = to_long(df)
    L = L.assign(beta=L["g_beta"].where(L["graph"].eq("ws"), np.nan))
    cells = summarize(L, ["graph", "beta", "s_base", "g_deg_target"])
    rows = []
    for (g, b, base, e), c in cells.groupby(["graph", "beta", "s_base", "est"], dropna=False):
        x, y = np.log(c["dmean"].to_numpy()), np.log(c["sd"].to_numpy())
        r = stats.linregress(x, y); t = stats.t.ppf(0.975, len(x) - 2)
        rows.append(dict(graph=g, beta=b, base=base, est=e, n_deg=len(x), b_d=r.slope, b_d_lo=r.slope - t * r.stderr,
                         b_d_hi=r.slope + t * r.stderr, b_d_p_vs_half=2 * stats.t.sf(abs((r.slope - 0.5) / r.stderr), len(x) - 2),
                         **{f"sd_d{int(k)}": v for k, v in zip(c["g_deg_target"], c["sd"])}))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(ROOT, "results", "summary", "E9_degree_slopes.csv"), index=False)
    return out


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    print(main(sys.argv[1] if len(sys.argv) > 1 else None).round(3).to_string())
