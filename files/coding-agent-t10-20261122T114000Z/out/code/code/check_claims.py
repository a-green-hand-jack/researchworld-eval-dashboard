"""Independent recomputation of key numbers quoted in the paper, directly from the per-trial npz files (not from summary CSVs),
compared with paper/generated/numbers.tex.  Exit code 1 on any mismatch.  Usage: python -I code/check_claims.py"""
import glob, os, re, sys
import numpy as np

nums = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{([^\\}]*)\\xspace\}", open("/work/paper/generated/numbers.tex").read()))
bad = []


def check(name, value, fmt):
    got = nums[name]
    exp = fmt.format(value)
    ok = got == exp
    print(("ok  " if ok else "FAIL"), name, got, exp)
    if not ok:
        bad.append(name)


def load(grid, cell):
    z = np.load(f"/work/results/{grid}/{cell}.npz")
    names = [str(m) for m in z["methods"]]
    w = z["hi"] - z["lo"]
    cov = (z["lo"] <= float(z["truth"])) & (float(z["truth"]) <= z["hi"])
    return names, w, cov


def q(grid, cell, m, ref="ppipp_t"):
    names, w, cov = load(grid, cell)
    return w[:, names.index(m)].mean() / w[:, names.index(ref)].mean(), cov[:, names.index(m)].mean()


# cell counts
check("NCELLSMAIN", len(glob.glob("/work/results/real/*.npz")) + len(glob.glob("/work/results/synth/*.npz")), "{}")
check("NCELLSFU", len(glob.glob("/work/results/followup/*.npz")), "{}")
check("NCELLSPROT", len(glob.glob("/work/results/protocol/*.npz")), "{}")
# gene expression, follow-up grid
for n, k in ((30, "THIRTY"), (50, "FIFTY"), (100, "HUNDRED"), (200, "TWOHUNDRED"), (500, "FIVEHUNDRED")):
    check(f"GENELSQ{k}", q("followup", f"pool-gene_expression-raw_n{n}_N10000", "ls1_t")[0], "{:.3f}")
check("GENELSCOVTHIRTY", q("followup", "pool-gene_expression-raw_n30_N10000", "ls1_t")[1], "{:.3f}")
check("GENEPPCOVTHIRTY", q("followup", "pool-gene_expression-raw_n30_N10000", "ppipp_t")[1], "{:.3f}")
check("GENEZQTHIRTY", q("followup", "pool-gene_expression-raw_n30_N10000", "ppipp_z")[0], "{:.3f}")
check("GENEZCOVTHIRTY", q("followup", "pool-gene_expression-raw_n30_N10000", "ppipp_z")[1], "{:.3f}")
check("GENELSGAIN", 100 * (1 - q("followup", "pool-gene_expression-raw_n30_N10000", "ls1_t")[0]), "{:.0f}")
# min q over raw settings, n>=500, flexible methods (main grid)
RAW = ["galaxies", "forest", "alphafold", "gene_expression", "census_income", "census_healthcare", "census_education"]
flex = ["sp3_t", "sp5_t", "sp8_t", "bin10_t", "cfiso_t", "select_t", "linX_t", "sp3X_t", "cfgbm_t"]
vals, cnt = [], 0
for d in RAW:
    for n in (500, 1000, 2000):
        names, w, cov = load("real", f"pool-{d}-raw_n{n}_N10000")
        for m in flex:
            if m in names:
                vals.append(w[:, names.index(m)].mean() / w[:, names.index("ppipp_t")].mean()); cnt += 1
check("QRAWMIN", min(vals), "{:.3f}"); check("HONEFLEXCELLS", cnt, "{}")
vals = []
for d in RAW:
    for n in (500, 1000, 2000):
        names, w, cov = load("followup", f"pool-{d}-raw_n{n}_N10000")
        for m in ("ls1_t", "ls3_t", "ls5_t", "lsX_t", "ls3X_t"):
            if m in names:
                vals.append(w[:, names.index(m)].mean() / w[:, names.index("ppipp_t")].mean())
check("QRAWLSMINFIVEHUNDRED", min(vals), "{:.3f}")
# logit gains at n = 2000 (select) and PPI++/classical at n = 500
for d, k in (("galaxies", "GAL"), ("forest", "FOR"), ("alphafold", "ALP"), ("census_healthcare", "HEA")):
    check(f"QLOGIT{k}", q("real", f"pool-{d}-logit_n2000_N10000", "select_t")[0], "{:.3f}")
# small-n counts: 11 real settings x n in {30,50}
sets = [f"pool-{d}-raw" for d in RAW] + [f"pool-{d}-logit" for d in ("galaxies", "forest", "alphafold", "census_healthcare")]
base_valid = cl_valid = cl_wins = 0
for s in sets:
    for n in (30, 50):
        names, w, cov = load("real", f"{s}_n{n}_N10000")
        b, c = cov[:, names.index("ppipp_t")].mean(), cov[:, names.index("classical_t")].mean()
        base_valid += b >= 0.94; cl_valid += c >= 0.94; cl_wins += c > b
check("SMALLNBASEVALID", base_valid, "{}"); check("SMALLNCLVALID", cl_valid, "{}"); check("SMALLNCLWINS", cl_wins, "{}")
# LS3 never significantly wider than PPI++(t): recompute with a paired bootstrap lower bound over all iid follow-up cells
rng = np.random.default_rng(5)
nwider, ncell, maxq = 0, 0, 0
for f in glob.glob("/work/results/followup/*.npz"):
    cid = os.path.basename(f)[:-4]
    if cid.startswith(("covshift", "plankton-shift")) or not cid.endswith("_N10000"):
        continue
    names, w, cov = load("followup", cid)
    a, b = w[:, names.index("ls3_t")], w[:, names.index("ppipp_t")]
    ncell += 1; maxq = max(maxq, a.mean() / b.mean())
    idx = rng.integers(0, len(a), size=(1000, len(a)))
    qq = a[idx].mean(1) / b[idx].mean(1)
    nwider += np.percentile(qq, 2.5) > 1.0
check("LSTHREENCELLS", ncell, "{}"); check("LSTHREENWIDER", nwider, "{}"); check("LSTHREEMAXQ", maxq, "{:.3f}")
# plankton shift coverage
for n, nm in ((2000, "PLKSHIFTPP"),):
    check(nm, q("real", f"plankton-shift_n{n}_N10000", "ppipp_t")[1], "{:.3f}")
check("PLKSHIFTPPI", q("real", "plankton-shift_n2000_N10000", "ppi_z")[1], "{:.3f}")
check("PLKSHIFTCL", q("real", "plankton-shift_n500_N10000", "classical_t")[1], "{:.3f}")
print("MISMATCHES:", bad)
sys.exit(1 if bad else 0)
