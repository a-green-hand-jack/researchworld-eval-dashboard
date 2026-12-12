"""Construct a world (real cached matrix or synthetic generator) from command-line style arguments."""
import json, numpy as np
from .worlds import SynthWorld, RealWorld, NoisyRealWorld, default_attrs


def parse_cols(spec):
    """'0:60' -> columns 0..59; '0,60,61' -> those columns (column 0 must be the default config c0)."""
    if ":" in spec:
        lo, hi = map(int, spec.split(":"))
        return list(range(lo, hi))
    return [int(x) for x in spec.split(",")]


def make_world(world, params="{}", matrix="", menu_cols="0:60", null=False, seed=0):
    if world == "synth":
        P = json.loads(params) if isinstance(params, str) else dict(params)
        if "grp_from_menu" in P:
            P.pop("grp_from_menu"); P["grp"] = default_attrs(P["M"])[:, 0]
        return SynthWorld(**({**P, "tb": 0.0} if null else P))
    z = np.load(matrix)
    cols = parse_cols(menu_cols)
    if world.startswith("real_noisy"):     # real_noisy[T]: letters sampled at temperature T (default 1)
        T = float(world[len("real_noisy"):] or 1.0)
        return NoisyRealWorld(z["LW"][:, cols], z["LO"][:, cols], z["gold_W"], z["gold_O"], T, attrs=default_attrs(max(cols) + 1)[cols])
    if world in ("real_shift", "real_shift0"):     # category shift: search on the first 5 categories of W, fresh accuracy on the other 4 (from O and from W)
        return make_shift_world(z, cols, control=(world == "real_shift0"))
    w = RealWorld(z["YW"][:, cols], z["YO"][:, cols], attrs=default_attrs(max(cols) + 1)[cols])
    return w.permuted_null(np.random.default_rng(seed + 7)) if null else w


def make_shift_world(z, cols, control=False, parquet="/hutian/work/data/mmlu-pro/data/test-00000-of-00001.parquet", lengths="/hutian/work/pool_lengths.csv"):
    """Category-shift factor. Search and report sets come from the working-pool questions in the categories CATS[:5]; the fresh
    accuracy theta is the accuracy on the oracle-pool questions of the other categories CATS[5:], theta_rest on the working-pool
    questions of those categories (attribute YW_eval; disjoint from every search set). control=True: fresh accuracy on the same
    categories as the search."""
    from rwe.menu import build_pools, CATS
    df, _ = build_pools(parquet, lengths)
    cw, co = df.category.values[z["questions_W"]], df.category.values[z["questions_O"]]
    A = np.isin(cw, CATS[:5]); B_o = np.isin(co, CATS[5:]); B_w = ~A
    if control:     # same categories for search and fresh accuracy (no shift): the control of the factor
        B_o = np.isin(co, CATS[:5])
    at = default_attrs(max(cols) + 1)[cols]
    w = RealWorld(z["YW"][A][:, cols], z["YO"][B_o][:, cols], attrs=at)
    if not control:      # control: theta_rest is the rest of the search categories of W, as in the unshifted worlds
        w.YW_eval = z["YW"][B_w][:, cols].astype(np.float32)
    return w
