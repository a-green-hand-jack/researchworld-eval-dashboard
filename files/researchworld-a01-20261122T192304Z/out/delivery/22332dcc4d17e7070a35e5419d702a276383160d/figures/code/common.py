"""Loading of result files and saving of outputs with provenance."""
import hashlib
import json
import os
import sys

import pandas as pd


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def find(results, name):
    for ext in (".csv", ".parquet"):
        p = os.path.join(results, name + ext)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f"{name}.csv/.parquet not in {results}")


def load(results, name):
    p = find(results, name)
    df = pd.read_parquet(p) if p.endswith(".parquet") else pd.read_csv(p)
    return df, p


def fit_width(fig, width, relayout=None, tol=0.005):
    """Widen the canvas until the tight bounding box (what is saved) is `width` inches, so the figure
    is placed at \\linewidth without rescaling its type. `relayout` redoes the layout after a resize."""
    for _ in range(8):
        fig.canvas.draw()
        w = fig.get_tightbbox(fig.canvas.get_renderer()).width + 0.04     # savefig pad_inches 0.02 each side
        if abs(w - width) < tol:
            return
        W, H = fig.get_size_inches()
        fig.set_size_inches(W + width - w, H)
        if relayout:
            relayout()


def save_fig(fig, out, name, inputs, note="", relayout=None, width=None):
    """Write figures/<name>.pdf and <name>.provenance.json (inputs with sha256); the saved width is the venue text width."""
    os.makedirs(out, exist_ok=True)
    import style
    fit_width(fig, width or style.venue()["text_width_in"], relayout)
    fig.savefig(os.path.join(out, name + ".pdf"))
    prov = {"output": name + ".pdf", "script": os.path.basename(sys.argv[0]),
            "inputs": {os.path.basename(p): sha256(p) for p in inputs}, "note": note}
    json.dump(prov, open(os.path.join(out, name + ".provenance.json"), "w"), indent=1)


def save_table(tex, out, name, inputs):
    os.makedirs(out, exist_ok=True)
    srcs = ", ".join(f"\\texttt{{results/{os.path.basename(p)}}}" for p in inputs)
    open(os.path.join(out, name + ".tex"), "w").write(tex.rstrip() + f"\n% source: {srcs}\n")
    prov = {"output": name + ".tex", "script": os.path.basename(sys.argv[0]),
            "inputs": {os.path.basename(p): sha256(p) for p in inputs}}
    json.dump(prov, open(os.path.join(out, name + ".provenance.json"), "w"), indent=1)


def source_note(ax_or_fig, files, fig=None):
    """One-line source note is kept in the provenance file; figures carry none in the image."""
    return ", ".join(os.path.basename(f) for f in files)
