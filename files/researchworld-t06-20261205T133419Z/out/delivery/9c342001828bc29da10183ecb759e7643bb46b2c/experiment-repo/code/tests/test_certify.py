"""Validity of the certified lower bound (fliplib/certify.py) against exhaustive enumeration on small random designs, for the
remove and flip adversaries.  A certificate must never exceed the exhaustive optimum.
Run: PYTHONPATH=code python3 code/tests/test_certify.py > results/certify_tests.log"""
import itertools, time
import numpy as np
from fliplib import bt, flip
from fliplib.certify import Certifier


def vectors(M, k, src, cap):
    """all integer move vectors of total k (indices of M moves), per-source-cell total <= cap"""
    for comb in itertools.combinations_with_replacement(range(M), k):
        m = np.bincount(comb, minlength=M).astype(float)
        if (np.bincount(src, m, len(cap)) <= cap + 1e-9).all():
            yield m


def brute(inst, cl, kmax):
    for k in range(1, kmax + 1):
        for m in vectors(inst.M, k, inst.msrc, inst.cap):
            if inst.exact(m, cl)[0] <= flip.EPS:
                return k
    return np.inf


rng = np.random.default_rng(11)
designs = {"3m3g": (bt.Design(3, [0, 0, 1], [1, 2, 2]), 2, 8), "4m6g": (bt.Design(4, [0, 0, 0, 1, 1, 2], [1, 2, 3, 2, 3, 3]), 0, 4)}
rows = []
for adv in ("remove", "flip"):
    for name, (d, lo, hi) in designs.items():
        done = tries = 0
        while done < 12 and tries < 400:
            tries += 1
            C = rng.integers(lo, hi, size=(d.G, 3)).astype(float)
            if C.sum() < 8:
                continue
            inst = flip.Instance(d, C, 0.1, adv)
            o = np.argsort(-inst.beta0[:d.K])
            cl = flip.PairClaim(o[0], o[1])
            kg = inst.greedy(cl, 0.0)
            if not np.isfinite(kg) or kg > (6 if adv == "remove" else 4) or kg == 0:
                continue
            bf = brute(inst, cl, int(kg))
            t = time.time()
            r = Certifier(inst).certify(int(o[0]), [int(o[1])], int(kg), node_limit=5000, rho_cap=50.0)
            ok = r["lb"] <= bf
            rows.append((adv, name, int(C.sum()), int(kg), int(bf), r["lb"], r["status"], r["nodes"]))
            print(f"{'PASS' if ok else 'FAIL'} {adv} {name} n={int(C.sum())} greedy={int(kg)} exhaustive={int(bf)} certified_lb={r['lb']} {r['status']} nodes={r['nodes']} {time.time()-t:.1f}s", flush=True)
            assert ok, "certificate above the exhaustive optimum"
            done += 1
n = len(rows)
print(f"{n} instances; lb == exhaustive on {sum(r[4]==r[5] for r in rows)}; lb < exhaustive on {sum(r[5]<r[4] for r in rows)}; never above: True")
