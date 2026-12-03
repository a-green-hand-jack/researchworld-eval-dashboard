"""Development / confirmation split of the cached matrix (Outline v2.1 section 1b).

The 60 configurations are split once, by a seeded draw stratified on the demo set (configs.dev_configs): 20 development, 40
confirmation.  Items 0-399 of the pool are the development items.  Development replay (design of the K_eff variant, bootstrap
size, m, hybrid weight, operating point) uses the 20 development configurations on the first 1000 pool items (items 400-999
are also confirmation items); confirmation replay uses the 40 confirmation configurations on the 1600 confirmation items
(items 400-1999), so that no design decision was made on the confirmation configurations, and the 400 development items were
never used for confirmation.  (The pilot of the sizing rule scored all 40 first configurations on items 0-399.)  Disjoint sub-grids share
items: confirmation is independent in configurations, not in items."""
import os
import numpy as np
from configs import dev_configs, widen_dev_configs, N_DEV_ITEMS

N_DEV_ROWS = 1000


def shard_tasks(tasks, spec):
    """spec 'i/m' keeps every m-th task starting at i (jobs of one experiment run in parallel on disjoint cells); '' keeps all."""
    if not spec:
        return tasks
    i, m = (int(x) for x in spec.split("/"))
    return tasks[i::m]


def load_split(path, split):
    """Returns (Y, cols): Y (items, configs) uint8, cols = global configuration ids of its columns."""
    z = np.load(path)
    Y = z["correct"]
    dev, conf = dev_configs()
    if os.environ.get("WIDE"):                       # WIDE=1: the widened grid (PROTOCOL v2.4): 24 development, 48 confirmation configurations
        wd, wc = widen_dev_configs()
        dev, conf = list(dev) + wd, list(conf) + wc
    if split == "dev":
        cols = np.array(dev)
        out = Y[:N_DEV_ROWS][:, cols]
        assert (out != 255).all(), "development part not fully computed"
        if os.environ.get("NEAR"):                   # NEAR=z: development design set (PROTOCOL v2.5): drop configurations whose
            from replay import noise_scale           # accuracy is more than z noise SDs below the median of the development grid
            a = out.mean(0)
            keep = (np.median(a) - a) <= float(os.environ["NEAR"]) * noise_scale(out)
            out, cols = out[:, keep], cols[keep]
        return out, cols
    if split == "confirm":
        cols = np.array(conf)
        out = Y[N_DEV_ITEMS:][:, cols]
        assert (out != 255).all(), "confirmation part not fully computed"
        return out, cols
    raise ValueError(split)
