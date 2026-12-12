"""Check that every plotted/printed number equals a row of its source file, and that the inputs are the files the outputs were made from.
usage: python3 figures/verify.py   (env FIGTAB_RESULTS, FIGTAB_OUT_FIG, FIGTAB_OUT_TAB as for the generators). Exits non-zero on any mismatch."""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *


def source(fname):
    if fname.endswith(".json"):
        c = json.load(open(path(fname)))
        return {"a": pd.DataFrame(c["positive"]), "b": pd.DataFrame(c["null_pool"])}
    return pd.read_csv(path(fname))


def check_rows(plotted_file, errors):
    p = pd.read_csv(plotted_file)
    n_checked = 0
    for fname, grp in p[p.src_row.notna()].groupby("src_file"):
        src = source(fname)
        for _, r in grp.iterrows():
            s = (src[r["panel"]] if isinstance(src, dict) else src).iloc[int(r.src_row)]
            for col in p.columns:
                if col in ("src_row", "src_file", "level", "panel", "rate", "value", "lo", "hi", "adaptive", "proc") or pd.isna(r[col]):
                    continue
                if col not in s.index:
                    continue
                a, b = r[col], s[col]
                ok = np.isclose(float(a), float(b), rtol=1e-9, atol=1e-12) if isinstance(b, (int, float, np.number)) and not isinstance(b, bool) else str(a) == str(b)
                if not ok:
                    errors.append(f"{plotted_file}: row {int(r.src_row)} column {col}: plotted {a} != source {b}")
                n_checked += 1
            if "rate" in p.columns and pd.notna(r.get("rate")):   # fig3 stores value/lo/hi under the rate's name
                for k, c in (("value", r.rate), ("lo", r.rate + "_lo"), ("hi", r.rate + "_hi")):
                    n_checked += 1
                    if not np.isclose(float(r[k]), float(s[c]), rtol=1e-9, atol=1e-12):
                        errors.append(f"{plotted_file}: row {int(r.src_row)} {c}: plotted {r[k]} != source {s[c]}")
    # pooled aggregates: recompute from the source rows
    if "level" in p.columns and (p.level == "pooled").any():
        for _, r in p[p.level == "pooled"].iterrows():
            src = read(r.src_file) if r.src_file.endswith((".csv", ".csv.gz")) else None
            g = src[(src.protocol == r.protocol)]
            g = g[np.isclose(g.alpha, 0.10)]
            if "pool" in p.columns and pd.notna(r.get("pool")):
                g = g[g.pool == r.pool]
            if pd.notna(r.get("proc")):
                g = g[g.search_proc == r.proc]
            if pd.notna(r.get("adaptive")):
                g = g[g.adaptive == bool(r.adaptive)]
            if "cov2_lo" in p.columns and pd.notna(r.get("cov2_lo")):
                c, lo, hi, nn = pooled_coverage(g)
                if not (np.isclose(c, r.coverage2) and np.isclose(lo, r.cov2_lo) and np.isclose(hi, r.cov2_hi)):
                    errors.append(f"{plotted_file}: pooled coverage of {r.protocol} does not match")
            elif pd.notna(r.get("width_mean")):
                if not np.isclose(np.average(g.width_mean, weights=g.n_reps), r.width_mean):
                    errors.append(f"{plotted_file}: pooled width of {r.protocol} does not match")
            n_checked += 1
    return n_checked


def check_provenance(pfile, errors):
    prov = json.load(open(pfile))
    for s, h in prov["inputs"].items():
        if not os.path.exists(path(s)) or sha256(path(s)) != h:
            errors.append(f"{pfile}: input {s} changed since the output was made")


def main():
    errors, n = [], 0
    for d, pat in ((OUT_FIG, "*.plotted.csv"), (OUT_TAB, "*.rows.csv")):
        for f in sorted(glob.glob(os.path.join(d, pat))):
            n += check_rows(f, errors)
    for d in (OUT_FIG, OUT_TAB):
        for f in sorted(glob.glob(os.path.join(d, "*.provenance.json"))):
            check_provenance(f, errors)
    print(f"checked {n} values/aggregates; {len(errors)} problems")
    for e in errors:
        print("  ", e)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
