"""Compare the raw tables of a rerun with a reference run, exactly:  python3 compare_raw.py REF_DIR NEW_DIR [NEW_DIR ...]
Every table in the NEW_DIRs (one directory per rerun job is fine) is matched with the table of the same name in REF_DIR; a table that the
reference holds in parts (X_a.parquet, X_b.parquet: the main run of mmlu_pro was split by regime) is matched with the parts together.
Folds that only the reference holds are reported and left out. Rows are aligned on their identifying columns; the check is bit-for-bit equality of every column (the ceiling tables omit the fold r3_0 in the reference, see MANIFEST)."""
import sys, os, glob
import pandas as pd

REF, NEWS = sys.argv[1], sys.argv[2:]
bad = 0
names = sorted({os.path.basename(p) for N in NEWS for p in glob.glob(os.path.join(N, "*.parquet"))})
for name in names:
    if name.endswith(("_folds.parquet", "_models.parquet")):
        continue
    stem = name[:-len(".parquet")]
    ref = [p for p in [os.path.join(REF, name), os.path.join(REF, stem + "_a.parquet"), os.path.join(REF, stem + "_b.parquet")] if os.path.exists(p)]
    new = [p for N in NEWS for p in glob.glob(os.path.join(N, name))]
    if not ref:
        print("NO-REF", name); bad += 1; continue
    a = pd.concat([pd.read_parquet(p) for p in ref], ignore_index=True)
    b = pd.concat([pd.read_parquet(p) for p in new], ignore_index=True)
    extra = sorted(set(a["fold"]) - set(b["fold"])) if "fold" in a.columns else []
    if extra:  # folds only in the reference (the early ablation runs of musr and ifeval also held r2_*, r3_*; the grid analysis uses r1_10 and r0 only)
        print("     reference-only folds in", name, ":", len(extra), "e.g.", extra[:3]); a = a[~a["fold"].isin(extra)]
    key = [c for c in ["bench", "fold", "n", "method", "model", "draw", "split"] if c in a.columns]
    a = a.sort_values(key).reset_index(drop=True); b = b.sort_values(key).reset_index(drop=True)
    if a.shape != b.shape or list(a.columns) != list(b.columns):
        print("SHAPE", name, a.shape, b.shape); bad += 1; continue
    num = [c for c in a.columns if pd.api.types.is_float_dtype(a[c])]
    oth = [c for c in a.columns if c not in num]
    same = a[oth].equals(b[oth])
    d = max((float((a[c] - b[c]).abs().max()) for c in num), default=0.0) if same else float("nan")
    ok = same and not d > 0
    print("OK  " if ok else "DIFF", name, "rows", len(a), "max|diff|", d)
    if not ok and {"method", "est", "truth"} <= set(a.columns):
        # which estimators differ, and by how much in the quantity the analysis uses: MAE over (regime, n) cells, mean over test models and draws
        a["ea"] = (a.est - a.truth).abs(); a["eb"] = (b.est - b.truth).abs(); a["dd"] = (a.est - b.est).abs()
        a["reg"] = a.fold.str.replace(r"_\d+$", "", regex=True)
        m = a.groupby("method").dd.max(); g = a.groupby(["reg", "n", "method"])[["ea", "eb"]].mean()
        rel = ((g.eb / g.ea - 1).abs() * 100).groupby("method").max()
        print("     differing estimators:", {k: "max|d|=%.3g, max rel. cell-MAE change %.3g%%" % (m[k], rel[k]) for k in m.index[m > 0]})
    bad += not ok
sys.exit(1 if bad else 0)
