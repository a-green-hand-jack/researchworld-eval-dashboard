"""Build the anonymised code+data archive for the venue (one ZIP, <= 100 MB): README.md, docs/, code/ and results/ of this repository, without .git, caches, author names or e-mail addresses.
usage: python3 code/tools_make_archive.py OUT.zip      (run from the repository root; exits non-zero if the archive exceeds 100 MB or a forbidden string is found)"""
import sys, os, re, zipfile, hashlib
LIMIT = 100_000_000   # 100 MB, counted in decimal bytes (the stricter reading)
# Per-replicate slice files of the 39 kappa/s extension cells (D=3, 5, 10; added for the kappa-curve table) are left out for size: the slice means they hold are in results/claims/C1_slice_coverage_gap.csv,
# the per-replicate worst-slice gaps (_gap.parquet, which every net-gap number is computed from) are in. Regenerate with `bash code/experiments/run_grid.sh 6 300 <cell>` (2-6 min per cell).
# Also left out (the four misspecified size cells results/size/mis{0.5,1.0}_kappa{20,100}.parquet, 5 MB; their summaries are in summary_size*.csv and claims/C2_*.csv, regenerate with code/experiments/run_size_all.sh), after the P3R cells were added; and to stay under the limit after the P3 size cells were added: the per-split arrays (_chat.npz) of the CIFAR-10H sensitivity runs (intermediate epochs 3, 6, 10; epoch 16 with eps 1e-1, 1e-2, 1e-6; their summaries real_gap_/real_slices_ are in; ~15 s each to regenerate with code/experiments/run_real_all.sh) and the concept-figure (Fig. 6) region mask results/fig1/regions_D3.parquet (regenerate with code/experiments/fig1_regions.py).
EXCLUDE = re.compile(r'results/synth/D\d+_(n\d+_k\d+|s[\d.]+_k\d+)_slice\.parquet$|results/real/cifar10h_ep(3|6|10)_chat\.npz$|results/real/cifar10h_ep16_eps[\de-]+_chat\.npz$|results/fig1/regions_D3\.parquet$|results/size/mis[\d.]+_kappa\d+\.parquet$')
FORBIDDEN = re.compile("(@[A-Za-z0-9-]+[.](com|org|edu|net)\\b|Co-Authored-By|forge" + "jo|world/(experiment|paper|idea|story|figtab|venue)-repo)", re.I)
# Duplicates left out (lossless): cells that the grid defines twice give byte-identical synthetic result files (e.g. base_slice.parquet = ks_k20_s1.0_slice.parquet), and the size files s0.5 / s1.5 hold the same rows as
# ks_k20_s0.5 / ks_k20_s1.5 (only the `cell` label differs; checked with DataFrame.equals). Each is listed in EXCLUDED_FROM_ARCHIVE.txt with the file that holds the same data.
SAME_ROWS = {'results/size/s0.5.parquet': 'results/size/ks_k20_s0.5.parquet', 'results/size/s1.5.parquet': 'results/size/ks_k20_s1.5.parquet'}
out = sys.argv[1]; n = 0; bad = []; allp = sorted(os.path.join(d, f) for d, _, fs in os.walk('results') for f in fs); dup = {}; seen = {}
for p in allp:
    if p.endswith('.parquet') and os.path.getsize(p) > 100_000 and not EXCLUDE.search(p):
        h = hashlib.md5(open(p, 'rb').read()).hexdigest()
        if h in seen: dup[p] = seen[h]
        else: seen[h] = p
dup.update(SAME_ROWS)
skipped = [p for p in allp if EXCLUDE.search(p)]
note = 'Files of this repository left out of the archive for size (see code/tools_make_archive.py):\n' + ''.join(f'{p}  {os.path.getsize(p)} bytes\n' for p in sorted(skipped))
note += '\nFiles left out because another file in the archive holds the same data (byte-identical, or the same rows under another cell label):\n' + ''.join(f'{p}  = {q}\n' for p, q in sorted(dup.items()))
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for top in ("README.md", "docs", "code", "results"):
        paths = [top] if os.path.isfile(top) else [os.path.join(d, f) for d, _, fs in os.walk(top) for f in fs]
        for p in sorted(paths):
            if "__pycache__" in p or p.endswith(".pyc") or EXCLUDE.search(p) or p in dup: continue
            scan = os.path.basename(p) != "tools_make_archive.py"
            if scan and p.endswith((".py", ".md", ".sh", ".txt", ".json", ".csv")) and os.path.getsize(p) < 5_000_000:
                if FORBIDDEN.search(open(p, errors="ignore").read()): bad.append(p)
            z.write(p, os.path.join("cpc-simplex", p)); n += 1
    z.writestr('cpc-simplex/results/EXCLUDED_FROM_ARCHIVE.txt', note)
size = os.path.getsize(out)
print(f"{n} files, {size / 2**20:.1f} MiB; files with forbidden strings: {bad}")
sys.exit(1 if size > LIMIT or bad else 0)
