"""E5 raw material: nested-budget "looks" of one growing run, so that any in-run stopping rule can be applied afterwards.

A run is a growing sample. Kernel stream: paired KernelSHAP coalitions with estimated A (Covert & Lee 2021) at the
budget looks m_t; permutation stream: antithetic permutations with the same looks (in masked-input evaluations).
At every look the file stores the run's own estimate and the in-run statistics every certificate arm needs, for all k:
  kernel stream : phi, z_bnd (boundary-pair z with the delta-method covariance), z_min (min over the k(d-k) pairs of
                  S x S^c, same covariance), agree_half (top-k of the odd-pair half == top-k of the even-pair half)
  perm stream   : phi, cstar (min over S x S^c of (|phi_i|-|phi_j|)/(se_i+se_j): a confidence-interval separation
                  rule with radii c*se separates the top-k set iff c <= cstar), agree_half
A stopping rule is a function of the first t looks only, so applying it afterwards to the stored looks is exactly the
rule run online (the sample is nested). Scoring against phi* happens in analysis/e5.py.
usage: python adaptive.py --dataset german --model gbdt --n_inst 60 --R 10
"""
import argparse, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from run_cell import setup, seed_of
from game import Game
import estimators as E

KS = (1, 3, 5)


def _topk_mask(phi, k):
    m = np.zeros(len(phi), bool); m[np.argsort(-np.abs(phi), kind="stable")[:k]] = True
    return m


def _solve(S, vs, vc, v0, total):
    """paired-sample KernelSHAP solution and per-pair influence values (as in estimators.kernelshap_regression)"""
    d = S.shape[1]; npairs = len(S)
    Sf, Cf = S.astype(float), (~S).astype(float)
    b = 0.5 * (Sf.T @ (vs - v0) + Cf.T @ (vc - v0)) / npairs
    A = 0.5 * (Sf.T @ Sf + Cf.T @ Cf) / npairs
    phi = E._constrained_solve(A, b, total)
    resid = 0.5 * (Sf * (vs - v0 - Sf @ phi)[:, None] + Cf * (vc - v0 - Cf @ phi)[:, None])
    Ainv = np.linalg.pinv(A, hermitian=True); one = np.ones(d)
    Ai1 = Ainv @ one; den = one @ Ai1
    G = Ainv - np.outer(Ai1, Ai1) / den
    return phi, resid @ G.T


def _pair_z(phi, C):
    """z of |phi_i|-|phi_j| for every ordered pair, using the influence covariance; [d,d]"""
    n = len(C)
    Sg = np.cov(C.T, ddof=1) / n
    s = np.sign(phi); s[s == 0] = 1
    diff = np.abs(phi)[:, None] - np.abs(phi)[None, :]
    var = np.diag(Sg)[:, None] + np.diag(Sg)[None, :] - 2 * s[:, None] * s[None, :] * Sg
    return diff / np.sqrt(np.maximum(var, 1e-30)), np.sqrt(np.diag(Sg))


def kernel_looks(game, looks, rng):
    d = game.d; n_pairs = [max(4, m // 2) for m in looks]
    S = E.sample_paired_coalitions(d, n_pairs[-1], rng)
    vs = np.empty(len(S)); vc = np.empty(len(S)); done = 0
    out = dict(phi=np.zeros((len(looks), d)), z_bnd=np.zeros((len(looks), len(KS))), z_min=np.zeros((len(looks), len(KS))),
               agree_half=np.zeros((len(looks), len(KS)), bool), evals=np.zeros(len(looks)))
    total = game.vN - game.v0
    for t, npr in enumerate(n_pairs):
        vs[done:npr] = game.v(S[done:npr]); vc[done:npr] = game.v(~S[done:npr]); done = npr
        phi, C = _solve(S[:npr], vs[:npr], vc[:npr], game.v0, total)
        Z, _ = _pair_z(phi, C)
        pA, _ = _solve(S[:npr:2], vs[:npr:2], vc[:npr:2], game.v0, total)
        pB, _ = _solve(S[1:npr:2], vs[1:npr:2], vc[1:npr:2], game.v0, total)
        order = np.argsort(-np.abs(phi), kind="stable")
        for q, k in enumerate(KS):
            inS = np.zeros(d, bool); inS[order[:k]] = True
            out["z_bnd"][t, q] = Z[order[k - 1], order[k]]
            out["z_min"][t, q] = Z[np.ix_(inS, ~inS)].min()
            out["agree_half"][t, q] = bool((_topk_mask(pA, k) == _topk_mask(pB, k)).all())
        out["phi"][t] = phi; out["evals"][t] = (game.n_evals - game.nb - 1) / game.nb
    return out


def perm_looks(game, looks, rng, block=32):
    d = game.d; per = 2 * (d - 1)
    nperm = [max(4, m // per) for m in looks]
    contrib = np.zeros((nperm[-1], d)); done = 0
    out = dict(phi=np.zeros((len(looks), d)), cstar=np.zeros((len(looks), len(KS))),
               agree_half=np.zeros((len(looks), len(KS)), bool), evals=np.zeros(len(looks)))
    for t, npm in enumerate(nperm):
        while done < npm:
            pb = min(block, npm - done)
            perms = np.argsort(rng.random((pb, d)), axis=1); rank = np.argsort(perms, axis=1)
            tt = np.arange(1, d)[None, :, None]
            Sf = rank[:, None, :] < tt; Sr = (d - 1 - rank)[:, None, :] < tt
            vf = game.v(Sf.reshape(-1, d)).reshape(pb, d - 1); vr = game.v(Sr.reshape(-1, d)).reshape(pb, d - 1)
            for Sv, order in ((vf, perms), (vr, perms[:, ::-1])):
                vals = np.concatenate([np.full((pb, 1), game.v0), Sv, np.full((pb, 1), game.vN)], axis=1)
                inc = 0.5 * np.diff(vals, axis=1)
                np.put_along_axis(contrib[done:done + pb], order, np.take_along_axis(contrib[done:done + pb], order, 1) + inc, 1)
            done += pb
        c = contrib[:npm]
        phi = c.mean(0); se = c.std(0, ddof=1) / np.sqrt(npm)
        pA, pB = c[0::2].mean(0), c[1::2].mean(0)
        order = np.argsort(-np.abs(phi), kind="stable"); a = np.abs(phi)
        for q, k in enumerate(KS):
            S_, O_ = order[:k], order[k:]
            num = a[S_][:, None] - a[O_][None, :]; den = se[S_][:, None] + se[O_][None, :]
            out["cstar"][t, q] = (num / np.maximum(den, 1e-30)).min()
            out["agree_half"][t, q] = bool((_topk_mask(pA, k) == _topk_mask(pB, k)).all())
        out["phi"][t] = phi; out["evals"][t] = (game.n_evals - game.nb - 1) / game.nb
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--model"); ap.add_argument("--mseed", type=int, default=0)
    ap.add_argument("--n_inst", type=int, default=60); ap.add_argument("--R", type=int, default=10)
    ap.add_argument("--nb", type=int, default=50); ap.add_argument("--ref_n_inst", type=int, default=100,
                    help="n_inst of the grid cell whose instances/reference are reused (instances are a prefix)")
    ap.add_argument("--mults", default="0.25,0.5,1,2,4"); ap.add_argument("--streams", default="kernel,perm")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "raw_e5")); ap.add_argument("--tag", default="")
    a = ap.parse_args()
    cell = f"{a.dataset}_{a.model}_s{a.mseed}{a.tag}"
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    S = setup(a.dataset, a.model, a.mseed, a.nb, a.ref_n_inst)
    X, f = S["X"], S["f"]; d = X.shape[1]; inst = S["inst"][:a.n_inst]
    m0 = min(2 * d + 2048, 2 ** d - 2)
    looks = [max(2 * d + 2, int(m0 * float(q))) for q in a.mults.split(",")]
    for stream in a.streams.split(","):
        fp = f"{a.out}/{cell}_{stream}.npz"
        if os.path.exists(fp): continue
        fn = kernel_looks if stream == "kernel" else perm_looks
        res = []
        for i, ix in enumerate(inst):
            row = []
            for r in range(a.R):
                g = Game(f, X[ix], S["B"]); rng = np.random.default_rng(seed_of("e5", cell, stream, int(ix), r))
                row.append(fn(g, looks, rng))
            res.append(row)
            if i % 10 == 0: print(f"[{cell}/{stream}] inst {i+1}/{len(inst)} {time.time()-t0:.0f}s", flush=True)
        keys = res[0][0].keys()
        arrs = {k: np.array([[r[k] for r in row] for row in res]) for k in keys}
        np.savez(fp, inst=inst, looks=np.array(looks), m_default=m0, d=d, R=a.R, ks=np.array(KS), **arrs)
        print(f"[{cell}/{stream}] done {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
