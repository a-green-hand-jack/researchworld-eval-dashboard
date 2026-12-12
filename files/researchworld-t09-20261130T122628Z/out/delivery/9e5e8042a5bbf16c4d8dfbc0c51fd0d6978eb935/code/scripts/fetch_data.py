"""Download the two public graphs into $GATESIM_DATA (default: <root>/data_raw) and verify SHA-256.
Stanford3 (Facebook100): Traud, Mucha & Porter 2012; Network Repository, Rossi & Ahmed 2015, CC BY-SA.
ego-Facebook (SNAP): McAuley & Leskovec 2012, no licence stated."""
import hashlib, os, sys, urllib.request, zipfile

OUT = os.environ.get("GATESIM_DATA", os.path.join(os.path.dirname(__file__), "..", "data_raw"))
FILES = [
    ("socfb-Stanford3.zip", "https://nrvis.com/download/data/socfb/socfb-Stanford3.zip",
     "b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d"),
    ("facebook_combined.txt.gz", "https://snap.stanford.edu/data/facebook_combined.txt.gz",
     "125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7"),
]
MTX_SHA = "0f9a203557575fc2c8196c58f9537f9b8713d3f90bdaedc89a4b8d69a3105670"  # socfb-Stanford3.mtx inside the zip


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


os.makedirs(OUT, exist_ok=True)
for name, url, want in FILES:
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        print("downloading", url, flush=True)
        urllib.request.urlretrieve(url, p)
    got = sha(p)
    print(name, got, "OK" if got == want else "MISMATCH (expected %s)" % want)
    if got != want:
        sys.exit(1)
mtx = os.path.join(OUT, "socfb-Stanford3.mtx")
if not os.path.exists(mtx):
    with zipfile.ZipFile(os.path.join(OUT, "socfb-Stanford3.zip")) as z:
        z.extract("socfb-Stanford3.mtx", OUT)
got = sha(mtx)
print("socfb-Stanford3.mtx", got, "OK" if got == MTX_SHA else "MISMATCH")
sys.exit(0 if got == MTX_SHA else 1)
