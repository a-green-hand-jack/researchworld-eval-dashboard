"""E5 certificate calibration from the nested looks stored by src/adaptive.py (results/raw_e5/<cell>_{kernel,perm}.npz).

A certificate rule maps the first t looks of a run to "certified at look t". Two uses, both on the stored looks:
  fixed look   : certify at a pre-set budget look t (no optional stopping)
  stopping     : deliver at the first certified look (else the last look, counted as not certified)
Quantity: P(top-k of the delivered run == top-k of phi* | certified) -- the delivered run scored against the independent target (accuracy), and
the fresh-rerun repeatability P(an independent rerun at the same budget returns the same top-k set | certified).
Nominal level 1-delta. Percentile bootstrap over instances (ratio of sums), instance = cluster.
Rules (z_a = Phi^-1(1-a)):
  K_plugin   kernel stream, boundary-pair z >= z_delta                    (plug-in SE, selected pair, one look)
  K_maxt     kernel stream, min over S x S^c of z >= z_{delta/(k(d-k))}   (simultaneous over the k(d-k) comparisons)
  K_maxt_L   same with delta/(k(d-k)L)                                     (also simultaneous over the L looks)
  K_split    kernel stream, top-k sets of the two halves of the sample agree
  P_ci       permutation stream, CI separation with radii z_{delta/(2d)} * se (union over the d features; SHAP@k-style, CLT radii)
  P_ci_L     same with delta/(2dL)
  P_split    permutation stream, halves agree
  oracle     kernel stream, instance-level z = gap(phi*)/SD(boundary margin over reruns) >= z_delta (what a perfect-SE certificate gives)
usage: python e5.py --cells german_mlp_s0 german_gbdt_s0 german_lr_s0   -> results/summary/e5_calibration.csv, e5_cost.csv, e5_fixed_curve.csv
"""
import os, sys, argparse
import numpy as np, pandas as pd
from scipy.stats import norm
sys.path.insert(0, os.path.dirname(__file__))
from common import *
from analyze import SUM

RAWE5 = os.path.join(os.path.dirname(__file__), "..", "results", "raw_e5")
RULES = ["K_plugin", "K_maxt", "K_maxt_L", "K_split", "P_ci", "P_ci_L", "P_split", "oracle"]


def load(cell):
    base = cell[:-3] if cell.endswith("_lo") else cell                   # "_lo": same cell, low-budget look grid (adaptive.py --tag _lo)
    meta = load_meta(f"{RAW}/{base}")
    ref, kind, _, _ = load_ref(f"{RAW}/{base}", meta["d"])
    Z = {s: np.load(f"{RAWE5}/{cell}_{s}.npz") for s in ("kernel", "perm") if os.path.exists(f"{RAWE5}/{cell}_{s}.npz")}
    inst = list(meta["inst"]); out = {}
    for s, z in Z.items():
        ix = [inst.index(i) for i in z["inst"]]
        out[s] = {k: z[k] for k in z.files}
        out[s]["ref"] = ref[ix]
    return meta, out, "+".join(sorted(set(kind.tolist())))


def correct_matrix(phi, ref, k):
    """phi [n,R,L,d] -> strict top-k correctness [n,R,L], eps-correct [n,R,L], masks [n,R,L,d]"""
    n, R, L, d = phi.shape
    pos = ranks(phi)[0]; masks = pos < k
    rk = ranks(ref)[0] < k
    ok = (masks == rk[:, None, None, :]).all(-1)
    aref = np.abs(ref)[:, None, None, :]
    minS = np.where(masks, aref, np.inf).min(-1); maxO = np.where(~masks, aref, -np.inf).max(-1)
    return ok, minS >= 0.9 * maxO, masks


def cert_matrix(rule, S, k, qi, delta, d, L, ref=None):
    kernel = rule.startswith("K_") or rule == "oracle"
    z = S["kernel"] if kernel else S["perm"]
    if rule == "K_plugin": return z["z_bnd"][..., qi] >= norm.ppf(1 - delta)
    if rule == "K_maxt": return z["z_min"][..., qi] >= norm.ppf(1 - delta / (k * (d - k)))
    if rule == "K_maxt_L": return z["z_min"][..., qi] >= norm.ppf(1 - delta / (k * (d - k) * L))
    if rule in ("K_split", "P_split"): return z["agree_half"][..., qi]
    if rule == "P_ci": return z["cstar"][..., qi] >= norm.ppf(1 - delta / (2 * d))
    if rule == "P_ci_L": return z["cstar"][..., qi] >= norm.ppf(1 - delta / (2 * d * L))
    if rule == "oracle":
        phi, refm = z["phi"], z["ref"]
        a = np.take_along_axis(refm, np.argsort(-np.abs(refm), -1, kind="stable"), -1)
        order = np.argsort(-np.abs(refm), -1, kind="stable"); ia, ib = order[:, k - 1], order[:, k]
        n = len(refm); I = np.arange(n)
        dm = np.abs(phi[I, :, :, ia]) - np.abs(phi[I, :, :, ib])                 # [n,R,L]
        gap = np.abs(refm[I, ia]) - np.abs(refm[I, ib])
        zt = gap[:, None] / np.maximum(dm.std(1, ddof=1), 1e-12)                  # [n,L]
        return np.broadcast_to((zt >= norm.ppf(1 - delta))[:, None, :], dm.shape)
    raise ValueError(rule)


def ratio_ci(num, den, B=1000, seed=0):
    """ratio of sums over instances with percentile bootstrap; num, den [n]"""
    rng = np.random.default_rng(seed); n = len(num)
    est = num.sum() / den.sum() if den.sum() > 0 else np.nan
    ix = rng.integers(0, n, (B, n)); dn = den[ix].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        v = num[ix].sum(1) / dn
    v = v[np.isfinite(v)]
    return est, (np.percentile(v, 2.5) if len(v) else np.nan), (np.percentile(v, 97.5) if len(v) else np.nan)


def analyse(cell, B=1000):
    meta, S, refkind = load(cell)
    d = meta["d"]; rows, curve, inst_rows = [], [], []
    ks = list(S["kernel"]["ks"]) if "kernel" in S else list(S["perm"]["ks"])
    first = S.get("kernel", S.get("perm"))
    looks = first["looks"]; L = len(looks); m0 = int(first["m_default"])
    for qi, k in enumerate(ks):
        okk, epsk, mk = correct_matrix(S["kernel"]["phi"], S["kernel"]["ref"], k) if "kernel" in S else (None,) * 3
        okp, epsp, mp = correct_matrix(S["perm"]["phi"], S["perm"]["ref"], k) if "perm" in S else (None,) * 3
        for stream, ok, mk_, eps_ in (("kernel", okk, mk, epsk), ("perm", okp, mp, epsp)):
            if ok is None: continue
            ev = S[stream]["evals"]                                                 # [n,R,L] evaluations/|B| actually spent
            n, R = ok.shape[:2]
            for t in range(L):
                curve.append(dict(cell=cell, stream=stream, k=k, look=t, budget_mult=looks[t] / m0, evals=ev[..., t].mean(),
                                  r_mean=ok[..., t].mean(), r_eps=eps_[..., t].mean(), **dict(zip(("r_lo", "r_hi"), boot_mean(ok[..., t].mean(1), B=500, seed=1)[1:]))))
        for rule in RULES:
            stream = "kernel" if rule.startswith("K_") or rule == "oracle" else "perm"
            if stream not in S: continue
            ok, eps_, masks = (okk, epsk, mk) if stream == "kernel" else (okp, epsp, mp)
            ev = S[stream]["evals"]; n, R = ok.shape[:2]
            for delta in (0.05, 0.10):
                C = np.asarray(cert_matrix(rule, S, k, qi, delta, d, L), bool)       # [n,R,L]
                for mode in ["stop"] + [f"look{t}" for t in range(L)]:
                    if mode == "stop":
                        first_c = np.where(C.any(-1), C.argmax(-1), L - 1)           # index of the delivered look
                        cert = C.any(-1)
                        sel = lambda a: np.take_along_axis(a, first_c[..., None], -1)[..., 0]
                        okd, epsd, evd = sel(ok), sel(eps_), sel(ev)
                        # fresh-rerun repeatability: another independent run at the same look returns the same top-k set
                        rep = np.zeros((n, R))
                        for r in range(R):
                            m_r = np.take_along_axis(masks[:, r], first_c[:, r, None, None], 1)[:, 0]          # [n,d]
                            same = np.zeros(n)
                            for r2 in range(R):
                                if r2 == r: continue
                                m2 = masks[np.arange(n), r2, first_c[:, r]]
                                same += (m2 == m_r).all(-1)
                            rep[:, r] = same / (R - 1)
                    else:
                        t = int(mode[4:]); cert = C[..., t]
                        okd, epsd, evd = ok[..., t], eps_[..., t], ev[..., t]
                        rep = np.zeros((n, R))
                        for r in range(R):
                            same = np.zeros(n)
                            for r2 in range(R):
                                if r2 == r: continue
                                same += (masks[:, r2, t] == masks[:, r, t]).all(-1)
                            rep[:, r] = same / (R - 1)
                    nc = cert.sum(1).astype(float)
                    inst_rows.append(pd.DataFrame(dict(cell=cell, dataset=meta["dataset"], model=meta["model"], model_seed=meta["mseed"], arm=rule,
                        delta=delta, k=k, mode=mode, instance_id=np.asarray(S[stream]["inst"]), R=R, n_certified=cert.sum(1),
                        n_correct_certified=(okd * cert).sum(1), n_eps_correct_certified=(epsd * cert).sum(1),
                        budget_spent_sum=(evd * cert).sum(1), budget_spent_all_sum=evd.sum(1), n_correct_all=okd.sum(1),
                        fresh_same_sum=(rep * cert).sum(1))))
                    row = dict(cell=cell, ref_kind=refkind, rule=rule, stream=stream, delta=delta, nominal=1 - delta, k=k, mode=mode,
                               n_inst=n, R=R, cert_rate=cert.mean(),
                               evals_mean=evd.mean(), evals_cert_mean=(evd * cert).sum() / max(cert.sum(), 1),
                               p_correct_all=okd.mean())
                    p, lo, hi = ratio_ci((okd * cert).sum(1), nc, B=B, seed=2); row.update(p_cert=p, p_cert_lo=lo, p_cert_hi=hi)
                    p, lo, hi = ratio_ci((epsd * cert).sum(1), nc, B=B, seed=3); row.update(p_eps_cert=p, p_eps_cert_lo=lo, p_eps_cert_hi=hi)
                    p, lo, hi = ratio_ci((rep * cert).sum(1), nc, B=B, seed=4); row.update(rep_cert=p, rep_cert_lo=lo, rep_cert_hi=hi)
                    rows.append(row)
    return pd.DataFrame(rows), pd.DataFrame(curve), pd.concat(inst_rows, ignore_index=True)


def cost_table(Cal, Cur):
    """For every stopping rule: the fixed-budget look (interpolated on the same stream's fixed curve) that has the same delivered accuracy
    over all runs, and the ratio of mean evaluations."""
    out = []
    for (cell, rule, delta, k), g in Cal[Cal["mode"] == "stop"].groupby(["cell", "rule", "delta", "k"]):
        stream = g["stream"].iloc[0]
        c = Cur[(Cur.cell == cell) & (Cur.stream == stream) & (Cur.k == k)].sort_values("evals")
        acc = g["p_correct_all"].iloc[0]; ev = g["evals_mean"].iloc[0]
        x, y = c["evals"].to_numpy(), c["r_mean"].to_numpy()
        if acc <= y[0]: fixed = x[0]; flag = "fixed_curve_already_at_or_above"
        elif acc > y.max(): fixed = np.nan; flag = "above_fixed_curve"
        else:
            j = int(np.argmax(y >= acc)); f = (acc - y[j - 1]) / max(y[j] - y[j - 1], 1e-12)
            fixed = float(np.exp(np.log(x[j - 1]) + f * (np.log(x[j]) - np.log(x[j - 1])))); flag = "interpolated"
        out.append(dict(cell=cell, rule=rule, delta=delta, k=k, acc_adaptive=acc, evals_adaptive=ev, evals_fixed_equal_acc=fixed,
                        cost_ratio=ev / fixed if fixed == fixed else np.nan, note=flag, cert_rate=g["cert_rate"].iloc[0],
                        p_cert=g["p_cert"].iloc[0]))
    return pd.DataFrame(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--cells", nargs="+"); ap.add_argument("--B", type=int, default=1000)
    a = ap.parse_args()
    cal, cur, ins = [], [], []
    for c in a.cells:
        x, y, z = analyse(c, a.B); cal.append(x); cur.append(y); ins.append(z); print("done", c, flush=True)
    cal, cur = pd.concat(cal), pd.concat(cur)
    pd.concat(ins, ignore_index=True).to_parquet(f"{SUM}/e5_certificates.parquet", index=False)
    cal.to_csv(f"{SUM}/e5_calibration.csv", index=False); cur.to_csv(f"{SUM}/e5_fixed_curve.csv", index=False)
    cost_table(cal, cur).to_csv(f"{SUM}/e5_cost.csv", index=False)
