"""Builds the anonymised submission ZIP from a delivered tree: python3 make_zip.py <root> <out.zip>
Contents: code/, README.md, results/ without per-replicate .npz files; refuses to write if a file contains a URL other than the data sources."""
import os, re, sys, zipfile
root, out = sys.argv[1:3]
ok_hosts = ("nrvis.com", "snap.stanford.edu", "download.pytorch.org")
bad = []
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for top in ("code", "README.md", "results"):
        p = os.path.join(root, top)
        paths = [p] if os.path.isfile(p) else [os.path.join(d, f) for d, _, fs in os.walk(p) for f in fs]
        for f in paths:
            if f.endswith(".npz") or "__pycache__" in f: continue
            if f.endswith((".py", ".md", ".sh", ".txt", ".json")):
                for u in re.findall(r"https?://([^/\s)`\"']+)", open(f, errors="ignore").read()):
                    if not u.endswith(ok_hosts): bad.append((f, u))
            z.write(f, os.path.relpath(f, root))
if bad:
    os.remove(out); sys.exit(f"non-anonymous URLs: {bad}")
print(os.path.getsize(out) / 1e6, "MB")
