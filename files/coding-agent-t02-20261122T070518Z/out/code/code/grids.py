"""Grid definitions. Seeds: split_seed = 1000*rep + task_offset (same split across widths for a given
(task,p,frac,rep): paired across width); init_seed = 7919*rep + width (independent across widths)."""
import itertools
BASE = dict(arch="mlp", p=97, op="add", lr=1e-3, wd=1.0, max_steps=20000)
W_MLP = [8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256]
FRACS = [0.2, 0.3, 0.4, 0.5, 0.7]
OFFS = {"add": 0, "sub": 111, "mul": 222, "x2y2": 333, "x3xy": 444}

def cell(rep, width, frac, rl=False, **kw):
    c = dict(BASE); c.update(kw)
    c.update(width=width, frac=frac, split_seed=1000 * rep + OFFS[c["op"]], init_seed=7919 * rep + width, rep=rep)
    if rl:
        c.update(random_labels=True, label_seed=c["split_seed"], stop_on_fit=True, early_stop=False)
    return c

def grid(name):
    cfgs = []
    if name == "main":      # labelled (6 reps) + random-label capacity probe (3 reps); ordered rep-major
        for rep in range(6):
            for f, w in itertools.product(FRACS, W_MLP):
                cfgs.append(cell(rep, w, f))
                if rep < 3:
                    cfgs.append(cell(rep, w, f, rl=True))
    elif name == "tf":      # 1-layer transformer, p=53, labelled (3 reps) + random labels (2 reps)
        for rep in range(3):
            for f, w in itertools.product([0.3, 0.5], [16, 32, 64, 128]):
                kw = dict(arch="tf", p=53, max_steps=12000)
                cfgs.append(cell(rep, w, f, **kw))
                if rep < 2:
                    cfgs.append(cell(rep, w, f, rl=True, **kw))
    elif name == "mlp53":   # MLP at p=53 (same p as the transformer grid), labelled + random-label
        for rep in range(6):
            for f, w in itertools.product([0.3, 0.5], [4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128]):
                kw = dict(p=53, max_steps=12000)
                cfgs.append(cell(rep, w, f, **kw))
                if rep < 3:
                    cfgs.append(cell(rep, w, f, rl=True, **kw))
    elif name == "sens":    # optimiser / init / depth sensitivity at f=0.4, p=97, add; labelled (3 reps) + random-label (2 reps)
        W_S = [16, 24, 32, 48, 64, 96, 128, 192, 256]
        variants = [dict(wd=3.0), dict(lr=3e-3), dict(init_scale=0.5), dict(init_scale=2.0), dict(depth=2)]
        for rep in range(3):
            for kw, w in itertools.product(variants, W_S):
                cfgs.append(cell(rep, w, 0.4, **kw))
                if rep < 2:
                    cfgs.append(cell(rep, w, 0.4, rl=True, **kw))
    elif name == "tasks":   # other modular operations at f=0.5, p=97
        for rep in range(3):
            for op, w in itertools.product(["sub", "mul", "x2y2", "x3xy"], [16, 24, 32, 48, 64, 96, 128, 192, 256]):
                cfgs.append(cell(rep, w, 0.5, op=op))
                if rep < 2:
                    cfgs.append(cell(rep, w, 0.5, rl=True, op=op))
    elif name == "long":    # long budget (T=1e5) for the data-limited fractions where T=2e4 censors t_gen; labelled only
        for rep in range(2):
            for f, w in [(0.3, 48), (0.3, 96), (0.3, 192), (0.2, 64), (0.2, 192)]:
                cfgs.append(cell(rep, w, f, max_steps=100000))
    elif name == "pilot":   # write-path / analysis smoke test only (not used for results)
        for rep in range(2):
            for w in (8, 64):
                cfgs.append(cell(rep, w, 0.4, max_steps=300)); cfgs.append(cell(rep, w, 0.4, rl=True, max_steps=300))
    else:
        raise KeyError(name)
    return cfgs

def cost(c):
    """rough relative cost for longest-first ordering within a rep"""
    per = 8 + 0.05 * c["width"] if c["arch"] == "mlp" else 40 + 2 * c["width"]
    return per * c["max_steps"]
