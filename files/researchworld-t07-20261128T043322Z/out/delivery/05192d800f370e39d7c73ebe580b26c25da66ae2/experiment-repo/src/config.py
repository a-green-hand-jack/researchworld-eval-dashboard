"""Run configuration. PILOT overrides are only for the pilot; the full grid reads prespec.json."""
import json, os

PILOT = dict(
    d=2, lam_lr=0.05, steps=300, lam=0.5, seeds=10,
    n_grid=[10, 24, 50, 100, 200, 500],
    selections=["srs", "strat", "neyman", "anchor", "info", "anchor_det", "info_det"],
    sel_n={"strat": [50, 200], "anchor": [50, 200], "info": [50, 200], "anchor_det": [50, 200], "info_det": [50, 200]},
)


def load(path=None):
    if path:
        return json.load(open(path))
    return dict(PILOT)
