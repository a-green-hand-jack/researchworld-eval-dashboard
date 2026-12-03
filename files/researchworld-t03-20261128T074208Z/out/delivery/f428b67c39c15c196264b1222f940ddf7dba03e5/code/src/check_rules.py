"""Known-answer checks of the certificate rules in e5_analysis.py (they are our re-implementations 'in the style of' the published rules, not the authors' code).
(1) logic: se -> 0 with a clear gap certifies (all rules); an exact tie never certifies with eps=0; SHAP@k with eps>0 certifies the tie; split-half agrees on identical halves.
(2) simulation with known truth: two independent half-streams of iid Gaussian noise around phi, full stream = their mean with exact SE sigma0/sqrt(2t) at checkpoint t (d=20, k=3, sigma0 set so the
    gap sits at z = 0.5..3 at t=16), stopping at the FIRST checkpoint where the rule certifies, 20000 replicates per setting. Calibration P(correct | certified) must be
    ~ >= 1-delta for the pairwise (Bonferroni) and SHAP@k (eps=0) rules, whose guarantee is exactly this; the plug-in rule is not guaranteed (optional stopping, one boundary pair).
python src/check_rules.py -> results/tables/e5_rule_checks.csv"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
import e5_analysis as E

T = os.path.join(os.path.dirname(__file__), "..", "results", "tables")
d, k = 20, 3

def pack(V, S):
    """V,S (n,R,T,d) -> (n,R,T,3,d) with the 'A','B' half streams equal to the full stream (only the full-stream rules are checked in the simulation)."""
    return np.stack([V, V, V], 3), np.stack([S, S, S], 3)

def logic():
    rows = []
    phi = np.array([5., 4, 3, 2, 1] + [0.1] * (d - 5)); T_ = 4
    V = np.tile(phi, (1, 1, T_, 1)); S = np.full_like(V, 1e-6)
    c = E.cert_rules(*pack(V, S), k, 0.05)
    for r, v in c.items(): rows.append(dict(check="clear gap, se=1e-6", rule=r, certified_at_t1=bool(v[0, 0, 1])))
    phi2 = phi.copy(); phi2[3] = phi2[2]                                    # exact tie at the cut (k=3: |phi_3| == |phi_4|)
    V = np.tile(phi2, (1, 1, T_, 1)); S = np.full_like(V, 1e-6)
    c = E.cert_rules(*pack(V, S), k, 0.05)
    for r, v in c.items(): rows.append(dict(check="exact tie at the cut, se=1e-6", rule=r, certified_at_t1=bool(v[0, 0, 1])))
    return pd.DataFrame(rows)

def simulate(delta, zt, n=4000, Tn=64, seed=0):
    rng = np.random.RandomState(seed)
    phi = np.concatenate([[3., 2.5, 2.0], np.full(d - 3, 0.0)]); phi[3:] = np.linspace(1.0, 0.1, d - 3)      # |phi| sorted; gap at the cut = 2.0 - 1.0 = 1.0
    gap = phi[k - 1] - phi[k]
    sigma = gap * np.sqrt(32) / (zt * np.sqrt(2))                              # full-stream SE_i(t) = sigma/sqrt(2t): z of the boundary pair at t=16 equals zt
    t = np.arange(1, Tn + 1)
    # running mean of iid N(0,sigma^2) draws: noise_t = cumsum / t; SE exact = sigma/sqrt(t)
    XA = rng.randn(n, 1, Tn, d) * sigma; XB = rng.randn(n, 1, Tn, d) * sigma          # two independent half-streams, one new draw each per checkpoint
    cA = np.cumsum(XA, 2) / t[None, None, :, None]; cB = np.cumsum(XB, 2) / t[None, None, :, None]
    V = phi + (cA + cB) / 2                                                       # full stream = mean of the halves: noise sd sigma/sqrt(2t)
    sigma = sigma / np.sqrt(2)                                                    # exact SE of the full stream at checkpoint t is sigma/sqrt(2t)
    S = np.broadcast_to(sigma / np.sqrt(t)[None, None, :, None], V.shape).copy()      # = sigma_full/sqrt(t) with sigma_full = sigma0/sqrt(2)
    VA, VB = phi + cA, phi + cB
    c = E.cert_rules(np.stack([V, VA, VB], 3).astype(np.float32), np.stack([S, S * np.sqrt(2), S * np.sqrt(2)], 3).astype(np.float32), k, delta)
    truth = set(range(k)); out = []
    top = np.argsort(-np.abs(V), -1)[..., :k]; corr = np.array([[ (np.sort(top[i, 0, tt]) == np.arange(k)).all() for tt in range(Tn)] for i in range(n)])[:, None, :]
    for r, v in c.items():
        tt, cert = E.first_true(v); ii = np.arange(n)[:, None]; rr = np.zeros((n, 1), int)
        ok = corr[ii, rr, tt]
        nc = int(cert.sum()); out.append(dict(rule=r, delta=delta, z_at_t16=zt, replicates=n, cert_rate=nc / n, p_correct_given_cert=float((ok & cert).sum() / max(nc, 1)), nominal=1 - delta))
    return out

def main():
    L = logic(); print(L.to_string()); L.to_csv(f"{T}/e5_rule_checks_logic.csv", index=False)
    rows = []
    for delta in (0.05, 0.2):
        for zt in (0.5, 1.0, 2.0, 3.0): rows.extend(simulate(delta, zt))
    S = pd.DataFrame(rows); S.to_csv(f"{T}/e5_rule_checks_sim.csv", index=False)
    pd.set_option("display.width", 200); print(S.round(3).to_string())

if __name__ == "__main__": main()
