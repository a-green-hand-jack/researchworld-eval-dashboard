"""Draw prevalence-only and conditional-score shifts on clearly labeled scales."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from choice import draw_mark, plt, pp
from diagnostics import panel
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

FAR, NEAR = "D10-P03-N1599-FAR", "D10-P03-N1599-NEAR"
METHODS = {"HX-P": "P", "HX-F": "F20", "HX-S": "S"}
FACETS = {
    FAR: ("(a) Prevalence 3% → 20%", {"D_mix": "Reweighted", "D_direct": "Direct draw"}),
    NEAR: ("(b) Boundary NEAR → FAR", {"D_within_B": "Boundary", "D_within_all": "Marginal"}),
}
STYLE = {
    "D_mix": ("s", "#913900", "Reweighted"), "D_direct": ("o", "#005c91", "Direct draw"),
    "D_within_B": ("^", "#913900", "Boundary"), "D_within_all": ("D", "#005c91", "Marginal"),
}


def normalize(results):
    main, checks = [], []
    auxiliary = {FAR: ("D_direct_vs_affine", "D_mix_C_I", "D_mix_C_B"), NEAR: ("D_within_C_I",)}
    for c, (_, endpoints) in FACETS.items():
        for m in METHODS:
            for e in (*endpoints, *auxiliary[c]):
                r = results.get(c, "C-TRANSPORT", e, m)
                results.reconcile_blocks(r)
                if e in endpoints:
                    main.append(r.plot(e, m, "transport-descriptive", with_interval=True))
                else:
                    checks.append(dict(r.data, locator=r.locator))
    return dict(source=results.source(), marks=main, checks=checks)


def render(doc, out, fixture=False):
    lookup = {(r["cell"], r["contrast"], r["metric"]): r for r in doc["marks"]}
    expected = {(c, e, m) for c, (_, ee) in FACETS.items() for e in ee for m in METHODS}
    if lookup.keys() != expected or len(lookup) != len(doc["marks"]):
        raise ValueError("Transport evidence has incomplete or duplicate marks")
    if doc["source"]["stage"] != "production" and not fixture:
        raise ValueError("Only a locked result can be rendered as production")
    out.mkdir(parents=True, exist_ok=True)
    style = {"font.family": "DejaVu Sans", "font.size": 9.2, "pdf.fonttype": 42,
             "axes.spines.top": False, "axes.spines.right": False}
    panels = []
    with plt.rc_context(style):
        fig, axs = plt.subplots(1, 2, figsize=(5.5, 2.26),
                               gridspec_kw={"left": .155, "right": .975, "bottom": .305,
                                            "top": .855, "wspace": .48})
        for ax, (cell, (name, es)) in zip(axs, FACETS.items()):
            vals = [0] + [pp(r[k]) for key, r in lookup.items() if key[0] == cell
                          for k in ("estimate", "lo", "hi") if r[k] is not None]
            extent = max(max(vals) - min(vals), 1.)
            ax.set_ylim(min(vals) - .11 * extent, max(vals) + .13 * extent)
            ax.set_xlim(-.49, 2.49)
            ax.set_title(name, loc="left", fontweight="bold", fontsize=9.2)
            ax.set_ylabel("Coverage change (pp)")
            ax.axhline(0, color="#525252", lw=.8, zorder=0)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
            ax.set_xticks(range(3), list(METHODS.values()))
            marks = []
            for es_i, endpoint in enumerate(es):
                for x, m in enumerate(METHODS):
                    marks.append(draw_mark(ax, x + (-.14, .14)[es_i], lookup[cell, endpoint, m], STYLE))
            handles = [Line2D([], [], marker=STYLE[e][0], color=STYLE[e][1], ls="none", ms=4.4, label=label)
                       for e, label in es.items()]
            ax.legend(handles=handles, ncols=2, frameon=False, loc="upper center", bbox_to_anchor=(.5, -.28),
                      fontsize=9.2, handletextpad=.24, columnspacing=.65)
            panels.append(panel(ax, f"{cell}/transport", marks))
        if fixture:
            fig.text(.99, .99, "TEST FIXTURE", ha="right", va="top")
        fig.savefig(out / "transport.pdf", metadata={"CreationDate": None, "ModDate": None})
        plt.close(fig)
    return dict(source=doc["source"], panels=panels, native_width_in=5.5, native_minimum_type_pt=9.2)


def write(doc, out, path, fixture=False):
    evidence = render(doc, out, fixture)
    evidence["input_sha256"] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    (out / "transport-panels-observed.json").write_text(json.dumps(evidence, indent=2) + "\n")
