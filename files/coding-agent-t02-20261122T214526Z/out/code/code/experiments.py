"""Experiment definitions. Each function returns a list of run configs (dicts)."""
import itertools
import json
import zlib

P_MAIN = 53


def base(**kw):
    c = dict(arch="tf", p=P_MAIN, op="add", lr=1e-3, wd=1.0, steps=20000, eval_every=50, layers=1)
    c.update(kw)
    assert c["eval_every"] <= 50, "first_cross needs >= 3 evaluations in its 100-step window"
    return c


def pilot1():
    out = []
    p = P_MAIN
    for d in [8, 16, 32, 64, 128]:
        for frac in [0.3, 0.5]:
            for rep in range(2):
                out.append(base(d=d, n_train=int(frac * p * p), split_seed=1000 + rep, init_seed=2000 + 10 * d + rep))
    return out


def pilot2():
    out = []
    p = P_MAIN
    for d in [8, 16, 32, 64, 128]:
        for frac in [0.4, 0.5, 0.7]:
            for rep in range(2):
                out.append(base(d=d, n_train=int(frac * p * p), split_seed=1000 + rep, init_seed=2000 + 10 * d + rep, steps=15000, eval_every=50))
    for rep in range(2):
        out.append(base(d=256, n_train=int(0.5 * p * p), split_seed=1000 + rep, init_seed=2000 + 2560 + rep, steps=15000, eval_every=50))
    return out


def crc(*parts):
    return zlib.crc32("-".join(str(x) for x in parts).encode()) % (2 ** 31)


FRAC_MAIN = [0.25, 0.3, 0.35, 0.4, 0.5, 0.6, 0.7]
D_MAIN = [8, 12, 16, 24, 32, 48, 64, 96, 128, 256]


def e1_width_data(reps=4):
    out = []
    p = P_MAIN
    for d in D_MAIN:
        for frac in FRAC_MAIN:
            n = int(frac * p * p)
            for rep in range(reps):
                out.append(base(d=d, n_train=n, split_seed=crc("split", p, n, rep), init_seed=crc("init", "tf", d, n, rep),
                                steps=20000, eval_every=50))
    return out


def e2_lr_wd(reps=3):
    """lr x wd x width factorial at frac .5, plus lr-scaled variants (reference width 64). Seeds: rep 10.. (disjoint from E1)."""
    out = []
    p = P_MAIN
    n = int(0.5 * p * p)
    for d in [32, 64, 128, 256]:
        for rep in range(10, 10 + reps):
            kw = dict(d=d, n_train=n, split_seed=crc("split", p, n, rep), init_seed=crc("init", "tf", d, n, rep), steps=40000, eval_every=50)
            for lr in [5e-4, 1e-3, 2e-3]:
                for wd in [0.5, 1.0, 2.0]:
                    out.append(base(lr=lr, wd=wd, **kw))
            if d != 64:  # d=64 is the reference width: its (1e-3, 1) cell is shared by both variants
                out.append(base(lr=1e-3 * 64 / d, wd=1.0, **kw))          # lr ∝ 1/d, wd fixed
                out.append(base(lr=1e-3 * 64 / d, wd=1.0 * d / 64, **kw))  # lr ∝ 1/d, wd ∝ d (decay clock lr*wd fixed)
    uniq = {}
    for c in out:  # some scaled cells coincide with factorial cells (e.g. d=128, lr=5e-4, wd=1): run each config once
        uniq[json.dumps(c, sort_keys=True)] = c
    return list(uniq.values())


def e3_capacity():
    """Random-label memorization capacity under the same optimizer: can the model reach 99% train acc on n random pairs?"""
    out = []
    p = P_MAIN
    for d in [8, 12, 16, 24]:
        for n in [350, 702, 1123, 1404, 1966, 2500]:
            for rep in range(5):
                # eval_every must be <= 50: the detector needs >= 3 evaluations inside its 100-step window (first_cross, min_evals=3);
                # the first version of E3 used 100 and could not detect fits after step 1000 (see paper Appendix B, results/superseded/)
                out.append(base(d=d, n_train=n, split_seed=crc("split", p, n, rep), init_seed=crc("init", "tf-rand", d, n, rep),
                                labels="random", stop_on="train", steps=20000, eval_every=50))
    return out


def e4_scope(reps=3):
    """Scope checks at fewer seeds: MLP, 2-layer transformer, other operations, p = 97. Seeds: rep 20.. (disjoint from E1/E2)."""
    out = []
    def add(p, arch, d, frac, rep, **kw):
        n = int(frac * p * p)
        out.append(base(p=p, arch=arch, d=d, n_train=n, split_seed=crc("split", p, n, rep), init_seed=crc("init", arch, d, n, rep, kw.get("op", ""), kw.get("layers", 1)),
                        steps=kw.pop("steps", 20000), eval_every=50, **kw))
    for rep in range(20, 20 + reps):
        for frac in [0.5, 0.7]:
            for d in [16, 32, 64, 128, 256, 512]:
                add(P_MAIN, "mlp", d, frac, rep)
            for d in [16, 32, 64, 128]:
                add(P_MAIN, "tf", d, frac, rep, layers=2)
            for op in ["sub", "mul", "quad"]:
                for d in [32, 64, 128, 256]:
                    add(P_MAIN, "tf", d, frac, rep, op=op)
        for frac in [0.4, 0.6]:
            for d in [32, 64, 128]:
                add(97, "tf", d, frac, rep, steps=15000)
    return out


def e5_ref_replicates(reps=8):
    """More independent splits for the reference setting (lr 1e-3, wd 1) at fracs .5/.6/.7 to sharpen the width slopes. Seeds: rep 30.."""
    out = []
    p = P_MAIN
    for d in [24, 32, 48, 64, 96, 128, 256]:
        for frac in [0.5, 0.6, 0.7]:
            n = int(frac * p * p)
            for rep in range(30, 30 + reps):
                out.append(base(d=d, n_train=n, split_seed=crc("split", p, n, rep), init_seed=crc("init", "tf", d, n, rep),
                                steps=20000, eval_every=50))
    return out
