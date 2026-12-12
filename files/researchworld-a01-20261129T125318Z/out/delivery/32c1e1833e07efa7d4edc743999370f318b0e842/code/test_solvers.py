"""Exactness tests: every solver against brute force on random small instances."""
import sys, numpy as np
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I

def main(trials=300, seed=0):
    rng = np.random.default_rng(seed); bad = 0; cnt = 0
    for trial in range(trials):
        n = rng.integers(3, 7); m = rng.integers(3, 6)
        X = np.round(rng.random((n, m)), 1 + trial % 2) if trial % 2 else rng.random((n, m))
        t = int(rng.integers(n)); cap = [("top", 1), ("rel", 0.3), ("top", 2), ("abs",)][trial % 4]
        rules = list(I.RANK_RULES) + [("pmean", 1), ("pmean", 0), ("pmean", -np.inf), ("pmean", np.inf),
                                      ("pmean", -1), ("pmean", 2), ("kth", 1), ("kth", 2), ("kth", (m + 1) // 2)]
        for rule in rules:
            b, bb = I.breadth(X, t, rule, cap), I.brute_breadth(X, t, rule, cap); cnt += 1
            if b != bb: bad += 1; print("BREADTH", trial, rule, cap, b, bb)
            if rule in I.RANK_RULES and trial % 3 == 0 and n * m <= 24:
                d, dd = I.depth(X, t, rule, cap), I.brute_depth(X, t, rule, cap); cnt += 1
                if not (np.isinf(d) and np.isinf(dd)) and abs(d - dd) > 1e-7:
                    bad += 1; print("DEPTH", trial, rule, cap, d, dd)
    print("checks", cnt, "mismatches", bad); return bad

if __name__ == "__main__":
    sys.exit(1 if main() else 0)
