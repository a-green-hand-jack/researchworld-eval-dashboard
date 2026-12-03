"""Manifest builders. usage: python -m grok.manifests NAME > manifest.jsonl  (cells are cost-sorted, most expensive first)."""
import sys, json

def cost(c):
    cfg = c["cfg"]; d = cfg["d"]; return (cfg["n"] + cfg.get("k", 0)) * (d * d * 16 + 2000 * d / 8 + 30000 / 8) * len(c["seeds"]) * cfg["budget"]

def cell(cid, seeds, **cfg):
    return dict(id=cid, seeds=list(seeds), cfg=cfg)

def pilot1():
    out = []; p = 53; seeds = [1000, 1001, 1002]
    for d in (8, 16, 32, 64, 128):
        for f in (0.2, 0.3, 0.5, 0.7):
            n = round(f * p * p)
            out.append(cell(f"real_p{p}_d{d}_n{n}", seeds, p=p, d=d, n=n, budget=30000, lr=1e-3, wd=1.0, label="real", stop="val"))
    # controls at Nanda-like default width
    out.append(cell(f"real_p{p}_d128_n{round(.3*p*p)}_wd0", seeds, p=p, d=128, n=round(.3 * p * p), budget=30000, lr=1e-3, wd=0.0, label="real", stop="val"))
    for lr in (3e-3,):
        for d in (32, 128):
            n = round(.3 * p * p)
            out.append(cell(f"real_p{p}_d{d}_n{n}_lr{lr}", seeds, p=p, d=d, n=n, budget=30000, lr=lr, wd=1.0, label="real", stop="val"))
    # random-label memorisation pilot (M)
    for d in (8, 16, 32, 64):
        for n in (300, 600, 1200, 2000):
            out.append(cell(f"rand_p{p}_d{d}_n{n}", seeds, p=p, d=d, n=n, budget=30000, lr=1e-3, wd=1.0, label="random", stop="train", grace=0.0))
    return out

def pilot2():
    """lr=3e-3 candidate main protocol, small-width region, 4 seeds, budget 20k (+ lr=1e-3 comparison at f=0.5)."""
    out = []; p = 53; seeds = [2000, 2001, 2002, 2003]
    for d in (6, 8, 11, 16, 23, 32):
        for f in (0.2, 0.3, 0.4, 0.5, 0.7):
            n = round(f * p * p)
            out.append(cell(f"real_p{p}_d{d}_n{n}_lr0.003", seeds, p=p, d=d, n=n, budget=20000, lr=3e-3, wd=1.0, label="real", stop="val"))
    for d in (11, 16, 23):
        n = round(0.5 * p * p)
        out.append(cell(f"real_p{p}_d{d}_n{n}_lr0.001", seeds, p=p, d=d, n=n, budget=20000, lr=1e-3, wd=1.0, label="real", stop="val"))
    for d in (8, 12, 16, 23):
        for n in (200, 400, 800, 1200):
            out.append(cell(f"rand_p{p}_d{d}_n{n}_lr0.003", seeds, p=p, d=d, n=n, budget=20000, lr=3e-3, wd=1.0, label="random", stop="train", grace=0.0))
    return out


MAIN_D = [8, 11, 16, 23, 32, 45, 64, 91, 128, 181, 256]
MAIN_F = [.3, .35, .4, .45, .5, .55, .6, .65, .7, .8]
def main_mask(d, f):
    """cells not run because they are trivially at a known regime in the pilot and cost >90% of the grid (declared in prereg)."""
    return not ((d >= 128 and f < .4) or (d >= 181 and f < .5) or (d <= 11 and f < .5) or (d <= 8 and f > .6))

def main1(extra_seeds=0):
    """Tier 1, pass 1: regime map (real labels) and random-label capacity M. p=53, add, lr 3e-3, wd 1, budget 30000, stop val95 (+win 3000)."""
    out = []; p = 53; seeds = list(range(3000, 3006))
    for d in MAIN_D:
        for f in MAIN_F:
            if not main_mask(d, f): continue
            n = round(f * p * p)
            parts = [("", seeds)] if d < 128 else [("_sA", seeds[:3]), ("_sB", seeds[3:])]   # wide cells split in two batches (job time limit)
            for sfx, sd in parts:
                out.append(cell(f"real_p{p}_d{d}_n{n}{sfx}", sd, p=p, d=d, n=n, budget=30000, lr=3e-3, wd=1.0, label="real", stop="val95", win=3000, grace=0.25))
    for d in (8, 11, 16, 23, 32, 45, 64):
        for n in (300, 420, 600, 840, 1200, 1700, 2400):
            out.append(cell(f"rand_p{p}_d{d}_n{n}", list(range(4000, 4006)), p=p, d=d, n=n, budget=30000, lr=3e-3, wd=1.0, label="random", stop="train", grace=0.0))
    return out

def main1_pass2(cells_json="results/main1/pass2_cells.json"):
    """Tier 1, pass 2 (prereg v1, seeds): +4 seeds (3006-3009) in the cells listed in pass2_cells.json (written by analysis.pass2_cells before this runs)."""
    out = []; p = 53; seeds = list(range(3006, 3010))
    for c in json.load(open(cells_json))["cells"]:
        d, n = c["d_model"], c["n_train"]
        parts = [("_p2", seeds)] if d < 128 else [("_p2A", seeds[:2]), ("_p2B", seeds[2:])]
        for sfx, sd in parts:
            out.append(cell(f"real_p{p}_d{d}_n{n}{sfx}", sd, p=p, d=d, n=n, budget=30000, lr=3e-3, wd=1.0, label="real", stop="val95", win=3000, grace=0.25))
    return out

def tier1b():
    """Tier 1b (prereg v2a): (A) width-stable parametrization ('ws') at p=53, same widths/seeds as main1 at 3 diagnostic f, with its own
    random-label M; (B) second prime p=43 (standard parametrization), reduced grid, own M. lr 3e-3, wd 1, budget 30000, stop val95."""
    out = []; seeds = list(range(3000, 3006))
    p = 53
    for d in (16, 23, 45, 64, 91, 128):
        for f in (.4, .5, .7):
            n = round(f * p * p)
            parts = [("", seeds)] if d < 128 else [("_sA", seeds[:3]), ("_sB", seeds[3:])]
            for sfx, sd in parts:
                out.append(cell(f"ws_real_p{p}_d{d}_n{n}{sfx}", sd, p=p, d=d, n=n, budget=30000, lr=3e-3, wd=1.0, label="real", stop="val95", win=3000, grace=0.25, param="ws"))
    for d in (11, 16, 23, 45, 64):
        for n in (420, 600, 840, 1200, 1700, 2400):
            out.append(cell(f"ws_rand_p{p}_d{d}_n{n}", list(range(4000, 4006)), p=p, d=d, n=n, budget=30000, lr=3e-3, wd=1.0, label="random", stop="train", grace=0.0, param="ws"))
    p = 43
    for d in (11, 16, 23, 32, 45, 64):
        for f in (.4, .5, .6, .7):
            n = round(f * p * p)
            out.append(cell(f"real_p{p}_d{d}_n{n}", list(range(6000, 6006)), p=p, d=d, n=n, budget=30000, lr=3e-3, wd=1.0, label="real", stop="val95", win=3000, grace=0.25))
    for d in (11, 16, 23, 32, 45):
        for n in (300, 420, 600, 840, 1200, 1700):
            out.append(cell(f"rand_p{p}_d{d}_n{n}", list(range(6100, 6106)), p=p, d=d, n=n, budget=30000, lr=3e-3, wd=1.0, label="random", stop="train", grace=0.0))
    return out

def tier1c():
    """Tier 1c (prereg v2c): denser f for the C8/C10 boundary tests. ws arm (p=53) at f = .35, .45, .55 (n = 983, 1264, 1545) and p=43 standard at f = .35 (n = 647),
    same widths, seeds, lr, wd, budget, stop rule as tier1b. Chosen from the p=53 standard P(D) grid (pass 1), not from any ws or p=43 outcome."""
    out = []; seeds = list(range(3000, 3006)); p = 53
    for d in (16, 23, 45, 64, 91, 128):
        for f in (.35, .45, .55):
            if d == 128 and f < .4: continue          # main1 standard has no d=128 cell below f=.4 (declared mask): no pair
            n = round(f * p * p)
            parts = [("", seeds)] if d < 128 else [("_sA", seeds[:3]), ("_sB", seeds[3:])]
            for sfx, sd in parts:
                out.append(cell(f"ws_real_p{p}_d{d}_n{n}{sfx}", sd, p=p, d=d, n=n, budget=30000, lr=3e-3, wd=1.0, label="real", stop="val95", win=3000, grace=0.25, param="ws"))
    p = 43
    for d in (11, 16, 23, 32, 45, 64):
        n = round(.35 * p * p)
        out.append(cell(f"real_p{p}_d{d}_n{n}", list(range(6000, 6006)), p=p, d=d, n=n, budget=30000, lr=3e-3, wd=1.0, label="real", stop="val95", win=3000, grace=0.25))
    return out

C11_N = (843, 983, 1124, 1264, 1404, 1545, 1685, 1826)
def c11wd():
    """C11a (prereg v2c): weight decay at one width (d=64, p=53, standard, lr 3e-3) on the boundary-resolving n grid; wd = 1 is the main1 cells (same seeds). Budget in steps unchanged (30000)."""
    out = []
    for wd in (0.5, 2.0):
        for n in C11_N:
            out.append(cell(f"c11_wd{wd}_p53_d64_n{n}", list(range(3000, 3006)), p=53, d=64, n=n, budget=30000, lr=3e-3, wd=wd, label="real", stop="val95", win=3000, grace=0.25))
    return out

def c11lr():
    """C11b (prereg v2c): learning rate at d=64 (wd = 1), lr in {1.5e-3, 6e-3}; lr = 3e-3 is the main1 cells (same seeds)."""
    out = []
    for lr in (1.5e-3, 6e-3):
        for n in C11_N:
            out.append(cell(f"c11_lr{lr}_p53_d64_n{n}", list(range(3000, 3006)), p=53, d=64, n=n, budget=30000, lr=lr, wd=1.0, label="real", stop="val95", win=3000, grace=0.25))
    return out

def c11fine():
    """Finer early-grid rerun of the d=64 C11 cells (internal-review M5, experiment-repo#12): same cells, seeds 3000-3005, standard parametrization, p=53, evaluated every 2 steps to
    step 300 (stop at the first step with 99% training accuracy). The training trajectory does not depend on the evaluation grid; the 20-step t_train99 of the stored runs is checked against it."""
    out = []
    for lr, wd in ((3e-3, 1.0), (3e-3, 0.5), (3e-3, 2.0), (1.5e-3, 1.0), (6e-3, 1.0)):
        for n in C11_N:
            out.append(cell(f"c11fine_lr{lr}_wd{wd}_p53_d64_n{n}", list(range(3000, 3006)), p=53, d=64, n=n, budget=300, lr=lr, wd=wd, label="real", stop="train", grace=0.0,
                            eval=dict(dense_until=300, dense_every=2)))
    return out

def c0():
    """C0 reference reproduction: Nanda et al. default (1 layer, d=128, 4 heads of dim 32, d_mlp=512, p=113, 30 % train, full-batch
    AdamW lr 1e-3, wd 1, betas (0.9, 0.98)) and the wd=0 control; one seed per cell (job time limit)."""
    out = []; p = 113; n = round(.3 * p * p)
    for s in (7000, 7001, 7002):
        out.append(cell(f"c0_nanda_p{p}_d128_n{n}_wd1_s{s}", [s], p=p, d=128, head_dim=32, n=n, budget=20000, lr=1e-3, wd=1.0, label="real", stop="val", grace=0.25))
    for s in (7000, 7001):
        out.append(cell(f"c0_nanda_p{p}_d128_n{n}_wd0_s{s}", [s], p=p, d=128, head_dim=32, n=n, budget=20000, lr=1e-3, wd=0.0, label="real", stop="val", grace=0.25))
    return out

if __name__ == "__main__":
    cells = globals()[sys.argv[1]]()
    cells.sort(key=cost, reverse=True)
    for c in cells: print(json.dumps(c))
