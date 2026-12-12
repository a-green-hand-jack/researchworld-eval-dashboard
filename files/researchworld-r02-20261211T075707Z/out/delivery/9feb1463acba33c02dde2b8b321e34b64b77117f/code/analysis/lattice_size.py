"""Size of the whole lattice {k/N_i} of the real-data cases, next to the region sizes of results/real/real_summary.csv.
usage: python3 code/analysis/lattice_size.py results/real/real_summary.csv OUT_DIR [DATA_DIR=/hutian/data FEAT_DIR=/hutian/feat [RAW_DIR]]
The lattice of item i is the set of compositions k/N_i with k in the nonnegative integers, sum k = N_i: ln C(N_i+K-1, K-1) points
(counting measure, the measure of `logcount` in real_summary.csv). N_i is the item's number of votes (CIFAR-10H: 47..63 votes, K = 10;
SNLI and MNLI-matched, ChaosNLI: 100 votes, K = 3). F1, F1m, F2, F2m are the failure-case runs; their test set is MNLI-matched (F1, F1m) or SNLI (F2, F2m).
Writes
  real_lattice_size.csv      per case: K, items, N range, mean / min / max of ln(lattice size) over all items of the case
  real_lattice_fraction.csv  per (case, n_cal, family): range over the family's methods of `logcount` (mean log number of lattice points in the region,
                             over the counted test items of the splits), the ln lattice size, the gap ln lattice - logcount and the ratio logcount / ln lattice
  real_lattice_peritem.csv   (only with RAW_DIR = the unconsolidated results/real_raw) per (case, n_cal, method): over the items with a count, the share of items
                             whose mean log count over the splits is within 0.05 of that item's own ln lattice size (the region is the whole lattice), and the mean gap
`logcount` is a mean over the counted items only: all test items at K = 3 (first 300), the first 50 test items of each split at K = 10, items whose importance-sampling count failed
excluded (`count_fail` is their share)."""
import sys, os, glob, re
import numpy as np, pandas as pd
from scipy.special import gammaln


def ln_lattice(N, K):
    return gammaln(N + K) - gammaln(K) - gammaln(np.asarray(N) + 1.0)


def case_counts(case, data, feat):
    if case.startswith("cifar10h"):
        return np.load(f"{data}/c10h/cifar10h-counts.npy").astype(float)
    ds = {"snli": "snli", "mnli": "mnli_m"}[case.split("-")[0]]
    pred = {"deberta": "nli-deberta-v3-small", "minilm": "nli-MiniLM2-L6-H768"}[case.split("-")[1]]
    return np.load(f"{feat}/{ds}.{pred}.npz", allow_pickle=False)["counts"].astype(float)


# the failure-case runs count the test items of the other dataset
FAIL_SRC_TGT = {"F1": ("snli-deberta", "mnli-deberta"), "F1m": ("snli-minilm", "mnli-minilm"),
                "F2": ("mnli-deberta", "snli-deberta"), "F2m": ("mnli-minilm", "snli-minilm")}
FAMILY = {"raw balls": ["raw|0.0", "raw|0.25", "raw|0.5", "raw|0.75", "raw|1.0", "raw|hell"],
          "raw ellipsoid, box": ["raw|ell", "box|bonf"],
          "raw2x, norm, mond balls": [f"{v}|{g}" for v in ("raw2x", "norm", "mond") for g in ("0.0", "0.25", "0.5", "0.75", "1.0", "hell")],
          "no conformal": ["nocf"]}


def main(summary, out, data="/hutian/data", feat="/hutian/feat", raw=None):
    os.makedirs(out, exist_ok=True)
    S = pd.read_csv(summary)
    lat, per_item = {}, {}
    rows = []
    for c in sorted(S.case.unique()):
        cnt = case_counts(FAIL_SRC_TGT[c][1] if c in FAIL_SRC_TGT else c, data, feat)
        N = cnt.sum(1)
        K = cnt.shape[1]
        L = ln_lattice(N, K)
        lat[c], per_item[c] = L.mean(), L
        rows.append(dict(case=c, K=K, n_items=len(N), N_min=int(N.min()), N_max=int(N.max()), ln_lattice_mean=L.mean(),
                         ln_lattice_min=L.min(), ln_lattice_max=L.max(), lattice_points_at_mean=float(np.exp(L.mean()))))
    pd.DataFrame(rows).to_csv(os.path.join(out, "real_lattice_size.csv"), index=False, float_format="%.6g")

    rows = []
    for (c, n), g in S.groupby(["case", "n_cal"]):
        for fam, ms in FAMILY.items():
            h = g[g.method.isin(ms) & g.logcount.notna()]
            if h.empty:
                continue
            lo, hi = h.logcount.min(), h.logcount.max()
            rows.append(dict(case=c, n_cal=n, family=fam, n_methods=len(h), logcount_min=lo, logcount_max=hi, ln_lattice=lat[c],
                             gap_min=lat[c] - hi, gap_max=lat[c] - lo, ratio_min=lo / lat[c], ratio_max=hi / lat[c],
                             count_fail_max=h.count_fail.max()))
    pd.DataFrame(rows).to_csv(os.path.join(out, "real_lattice_fraction.csv"), index=False, float_format="%.6g")

    if raw:
        sums = {}
        for f in sorted(glob.glob(os.path.join(raw, "real-*.npz"))):
            m = re.match(r"real-(.+)-n(\d+)-r\d+", os.path.basename(f))
            z = np.load(f, allow_pickle=True)
            k = (m.group(1), int(m.group(2)))
            if k not in sums:
                sums[k] = dict(methods=list(z["methods"]), lc=z["lc"].copy(), nlc=z["nlc"].copy())
            else:
                sums[k]["lc"] += z["lc"]; sums[k]["nlc"] += z["nlc"]
        rows = []
        for (c, n), s in sorted(sums.items()):
            if c in FAIL_SRC_TGT:
                # failure-case sums are over the concatenation (source items, then target items): only the target items are tested
                src, tgt = FAIL_SRC_TGT[c]
                L = np.concatenate([ln_lattice(*(lambda x: (x.sum(1), x.shape[1]))(case_counts(src, data, feat))), per_item[c]])
            else:
                L = per_item[c]
            for j, m in enumerate(s["methods"]):
                ok = s["nlc"][:, j] > 0
                if not ok.any():
                    continue
                mean_lc = s["lc"][ok, j] / s["nlc"][ok, j]
                gap = L[ok] - mean_lc
                rows.append(dict(case=c, n_cal=n, method=m, n_items_counted=int(ok.sum()), share_whole_lattice=float((np.abs(gap) < 0.05).mean()),
                                 share_gap_gt_1=float((gap > 1).mean()), mean_gap=float(gap.mean()), min_gap=float(gap.min())))
        pd.DataFrame(rows).to_csv(os.path.join(out, "real_lattice_peritem.csv"), index=False, float_format="%.6g")


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1], *(a[2:4] if len(a) >= 4 else ()), raw=a[4] if len(a) > 4 else None)
