"""Record which inputs produced which output (sha256), and fail if a figure's type is below the minimum."""
import hashlib, json, os, sys

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def record(output, script, inputs):
    """MANIFEST.json next to the output: script and sha256 of every input and of the output."""
    MANIFEST = os.path.join(os.path.dirname(os.path.abspath(output)), "MANIFEST.json")
    m = json.load(open(MANIFEST)) if os.path.exists(MANIFEST) else {}
    m[os.path.basename(output)] = {
        "script": script,
        "inputs": {os.path.basename(p): sha256(p) for p in inputs},
        "output_sha256": sha256(output),
    }
    json.dump(m, open(MANIFEST, "w"), indent=1, sort_keys=True)


def check_min_font(fig, min_pt):
    """Every text object of the figure, as drawn, must be >= min_pt."""
    bad = [(t.get_text(), t.get_fontsize()) for t in fig.findobj(lambda a: hasattr(a, "get_fontsize") and hasattr(a, "get_text"))
           if t.get_text().strip() and t.get_fontsize() < min_pt - 1e-6]
    if bad:
        sys.exit(f"text below {min_pt} pt: {bad[:5]}")
