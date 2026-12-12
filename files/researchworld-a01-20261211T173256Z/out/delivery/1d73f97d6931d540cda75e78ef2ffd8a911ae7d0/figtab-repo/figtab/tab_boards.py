"""Appendix table tab_boards: the three boards (sizes computed by the analysis loaders on the pinned board files, snapshot ids from the manifest).
Usage: tab_boards.py OUT_DIR [RESULTS_DIR]  (the analysis code and boards are read from the sibling experiment-repo checkout)"""
import sys, os, json
import numpy as np
from data import *
out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
root = os.path.dirname(os.path.abspath(res)); sys.path.insert(0, os.path.join(root, "code"))
from ltb import boards as BD
man = json.load(open(os.path.join(root, "data", "boards", "boards_manifest.json")))
H = BD.load_helm(); O6 = BD.load_olb_main(); OF = BD.load_olb_fine()
rng = lambda x: f"{int(np.min(x)):,}--{int(np.max(x)):,}".replace(",", "\\,")
nt = {b: json.load(open(os.path.join(res, "analysis", f"e1_{b}_meta.json")))["n_targets"] for b in ("helm", "olb6", "olb_fine")}
rows = [
 ("HELM MMLU", "v1.13.0, 2025-01-10", H.m, H.N, rng(H.n_items), "30", nt["helm"]),
 ("OLLB, benchmark level", "\\texttt{contents} \\texttt{9c09a7c}", O6.m, O6.N, "--", "30", nt["olb6"]),
 ("OLLB, sub-task level", "\\texttt{results} \\texttt{aa81ecc}", OF.m, OF.N, rng(OF.n_items), "30", nt["olb_fine"]),
]
L = [r"\begin{tabular}{@{}l l r r l r r@{}}", r"\toprule", r"Board & Snapshot & $m$ & $N$ & Items per task & Targets & Paired \\", r"\midrule"]
for b, s, m, n, nz, t, p in rows: L.append(f"{b} & {s} & {m} & {n} & {nz} & {t} & {p} \\\\")
L += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab_boards.tex"), "w").write("\n".join(L) + "\n")
json.dump({"N_after_exclusion": {"helm": int(H.N), "olb6": int(O6.N), "olb_fine": int(OF.N)}, "manifest_raw_shapes": {"olb_main": man["olb_main"]["shape"], "olb_fine_models": man["olb_fine"]["n_models"], "olb_fine_consistent": man["olb_fine"]["n_consistent"]}, **provenance(res)}, open(os.path.join(out, "tab_boards.json"), "w"), indent=1)
