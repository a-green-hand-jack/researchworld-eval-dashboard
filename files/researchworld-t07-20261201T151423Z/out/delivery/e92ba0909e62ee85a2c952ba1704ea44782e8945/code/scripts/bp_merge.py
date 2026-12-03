#!/usr/bin/env python3
"""Merge the `benchpred` predictions (<bp>/<bench>/<cell>_p<i>.npz, scripts/benchpred_check.py) with our own cell
predictions for the SAME partitions (raw/<bench>/<cell>_p<i>.npz) into one npz per partition, so that aggregate.py
scores their methods and ours with identical metrics and the same family bootstrap.  Only partitions present on both sides
are merged; the targets, sources and truth are asserted equal.

--bp takes several directories (one per group of methods, e.g. the lasso runs of `mmlu_pro` stored apart from its cheap methods);
a BP_ key found in a later directory replaces the same key of an earlier one (the `--fast_metabench` runs of bbh and mmlu_pro
are given last).  `--cell` is the cell file prefix (interp_Sall: the headline cell; interp_S30, interp_S10: the second cell).
`--complete_only` keeps a BP_ key only if every merged partition of that benchmark has it (aggregate.py reads the methods of the
first partition and needs them in all); benchpred_summary.py reads the unrestricted merge and handles partial coverage itself.

usage: bp_merge.py --bp /hutian/results_bp [/hutian/results_bp_pirt ...] --raw /hutian/results_raw --out /hutian/results_merged
                   [--cell interp_Sall] [--benches ...] [--complete_only]
"""
import argparse, glob, json, os
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--bp", nargs="+", default=["/hutian/results_bp"])
ap.add_argument("--raw", default="/hutian/results_raw")
ap.add_argument("--out", default="/hutian/results_merged")
ap.add_argument("--cell", default="interp_Sall")
ap.add_argument("--benches", nargs="*", default=None)
ap.add_argument("--complete_only", action="store_true")
a = ap.parse_args()
benches = a.benches or sorted({b for d in a.bp if os.path.isdir(d) for b in os.listdir(d)})
for b in benches:
    parts = {}
    for d in a.bp:
        for f in glob.glob(os.path.join(d, b, f"{a.cell}_p*.npz")):
            if not f.endswith(".tmp.npz"):
                parts.setdefault(os.path.basename(f), []).append(f)
    merged = {}
    for name in sorted(parts, key=lambda s: int(s.rsplit("_p", 1)[1].split(".")[0])):
        g = os.path.join(a.raw, b, name)
        if not os.path.exists(g):
            continue
        zr = np.load(g, allow_pickle=True)
        d_ = {k: zr[k] for k in zr.files if k != "meta"}
        meta = json.loads(str(zr["meta"]))
        meta["benchpred"] = {}
        for f in parts[name]:
            zb = np.load(f, allow_pickle=True)
            assert np.array_equal(zb["tgt"], zr["tgt"]) and np.array_equal(zb["src"], zr["src"]), (b, f)
            assert np.allclose(zb["truth"], zr["truth"])
            d_.update({k: zb[k] for k in zb.files if k.startswith("BP_")})
            meta["benchpred"].update(json.loads(str(zb["meta"]))["info"])
        merged[name] = (d_, meta)
    if a.complete_only and merged:
        keys = [{k for k in d_ if k.startswith("BP_")} for d_, _ in merged.values()]
        keep = set.intersection(*keys)
        for d_, _ in merged.values():
            for k in [k for k in d_ if k.startswith("BP_") and k not in keep]:
                del d_[k]
    os.makedirs(os.path.join(a.out, b), exist_ok=True)
    for name, (d_, meta) in merged.items():
        np.savez_compressed(os.path.join(a.out, b, name), meta=json.dumps(meta), **d_)
    print(b, len(merged), "partitions merged")
