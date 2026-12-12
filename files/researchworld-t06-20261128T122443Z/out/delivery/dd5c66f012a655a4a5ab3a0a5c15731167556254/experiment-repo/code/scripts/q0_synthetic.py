"""Q0 synthetic checks (SYNTHETIC data; never a study result).  Pass criteria: results/prereg.md.
usage: q0_synthetic.py {a|b} [seed] [n_boards]"""
import sys, json, time
sys.path.insert(0, "code")
import numpy as np
import bt, flip, data


def synth_board(rng, M, N, theta, p_tie=0.2, pairs="uniform"):
    a = rng.integers(0, M, N); b = rng.integers(0, M - 1, N); b = np.where(b >= a, b + 1, b)
    p = bt.sigmoid(theta[a] - theta[b])
    u = rng.random(N)
    tie = rng.random(N) < p_tie
    y = np.where(tie, 0.5, (u < p).astype(float))
    return data.build_board(a, b, y, names=list(range(M)), label="synthetic")


def run_a(seed, nb):
    rng = np.random.default_rng(seed)
    rows = []
    for t in range(nb):
        M = 6
        N = int(rng.integers(80, 201))
        theta = rng.normal(0, 0.4, M)
        bd = synth_board(rng, M, N, theta)
        th = bt.fit(bd)
        o = np.argsort(-th)
        r = int(rng.integers(0, M - 1))
        a, b = int(o[r]), int(o[r + 1])
        mode = "remove" if t % 3 else "flip"
        g = flip.greedy(bd, th, a, b, mode)
        if not g["ok"]:
            rows.append(dict(t=t, mode=mode, N=N, ok=False)); continue
        cv = bt.contrast(bd, a, b)
        rr, rf, _ = bt.influences(bd, bd.n, th, cv)
        k1 = bt.first_order_k(rr if mode == "remove" else rf, bd.n, cv @ th)[0]
        k2 = g["k"]
        k3, x3 = flip.strong(bd, th, a, b, mode, k2, rng)
        k3 = min(k3, k2)
        wit = flip.witness_ok(bd, g["x"], a, b, mode)
        ex = flip.exact_min(bd, a, b, mode, int(k2)) if k2 <= 6 else None
        rows.append(dict(t=t, mode=mode, N=N, rank=r, ok=True, k1=k1, k2=k2, k3=k3, exact=ex, witness_valid=wit))
        print(rows[-1], flush=True)
    return rows


def run_b(seed, reps=20):
    rng = np.random.default_rng(seed)
    M = 20
    out = []
    for N in (5000, 20000, 80000):
        # equally spaced theta, spacing s: gap ~ s; hold z constant: s = s0 * sqrt(5000/N)
        for z_tag, s0 in (("z-const", 0.10),):
            s = s0 * np.sqrt(5000 / N)
            theta = -s * np.arange(M)
            for rep in range(reps):
                bd = synth_board(rng, M, N, theta, p_tie=0.2)
                th = bt.fit(bd)
                o = np.argsort(-th)
                _, H, _ = bt.grad_hess(bd, bd.n, th)
                Hinv = np.linalg.inv(H)
                for r in range(10):
                    a, b = int(o[r]), int(o[r + 1])
                    cv = bt.contrast(bd, a, b)
                    d = cv @ th
                    rr, rf, _ = bt.influences(bd, bd.n, th, cv, Hinv)
                    k_int, k_frac, ibar = bt.first_order_k(rr, bd.n, d)
                    neff, sd = bt.n_eff_sd(rr, bd.n)
                    zij = d / sd
                    tau = k_frac / (zij * np.sqrt(neff))
                    out.append(dict(N=N, spacing=s, rep=rep, r=r, delta=d, k_frac=k_frac, N_eff=neff, z_IJ=zij, tau_IJ=tau,
                                    identity_resid=np.log(k_frac) - (np.log(tau) + np.log(zij) + 0.5 * np.log(neff))))
        print("N", N, "done", flush=True)
    # z-sweep at fixed N
    N = 20000
    for z_target_s in (0.02, 0.05, 0.10, 0.20):
        theta = -z_target_s * np.arange(M)
        for rep in range(reps):
            bd = synth_board(rng, M, N, theta, p_tie=0.2)
            th = bt.fit(bd); o = np.argsort(-th)
            _, H, _ = bt.grad_hess(bd, bd.n, th); Hinv = np.linalg.inv(H)
            for r in range(10):
                a, b = int(o[r]), int(o[r + 1]); cv = bt.contrast(bd, a, b); d = cv @ th
                rr, rf, _ = bt.influences(bd, bd.n, th, cv, Hinv)
                k_int, k_frac, ibar = bt.first_order_k(rr, bd.n, d)
                neff, sd = bt.n_eff_sd(rr, bd.n); zij = d / sd
                out.append(dict(N=N, spacing=z_target_s, rep=rep, r=r, delta=d, k_frac=k_frac, N_eff=neff, z_IJ=zij,
                                tau_IJ=k_frac / (zij * np.sqrt(neff)), sweep="z"))
    return out


if __name__ == "__main__":
    which = sys.argv[1]; seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    nb = int(sys.argv[3]) if len(sys.argv) > 3 else 75
    rows = run_a(seed, nb) if which == "a" else run_b(seed)
    json.dump(rows, open(f"results/q0_synth_{which}_{seed}.json", "w"), default=float)
