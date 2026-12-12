#!/usr/bin/env python
"""Transition-kernel forensic analysis.

Pipeline
  1. Kernel audit of the six anonymous candidates (energy / reversibility / volume / panel metrics).
  2. Positive-evidence labelling: for every failure label a mechanism is *constructed* from the
     reference (valid) map and the candidate it reproduces (to the noise floor) gets that label.
  3. Inference of the valid transition map: number of steps (scan) + a symmetric force-gradient
     splitting scheme whose coefficients are fitted to the observed proposal arrays of the valid
     candidate (all probes, all ladder step sizes).
  4. Replay of the production and held-out streams with the fitted map (MH accept/reject with
     the supplied uniforms), diagnostics, profile table, figure.
Run:  python analysis.py   (from the workspace root; writes everything under results/)
"""
import csv
import itertools
import json
import os
import time

import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "results")
os.makedirs(OUT, exist_ok=True)

LABELS = ["valid_transition", "energy_drift", "terminal_imbalance",
          "delayed_response", "coordinate_mismatch", "volume_loss"]

# ----------------------------------------------------------------------------- inputs
MAN = json.load(open(os.path.join(DATA, "target_manifest.json")))
SCH = json.load(open(os.path.join(DATA, "transition_schedule.json")))
CH = MAN["sampler_chart"]
AM = np.array(CH["matrix"])
SHIFT = np.array(CH["shift"])
WS = float(CH["warp_strength"])
PHASE = np.array(CH["warp_phase"])
GINV = np.array(MAN["kinetic_metric"]["inverse_mass_matrix"])  # G
SV = float(MAN["sigma_v"])
D = int(MAN["dimension"])
CAND_IDS = list(MAN["public_candidate_ids"])
AINV = np.linalg.inv(AM)


# ----------------------------------------------------------------------------- target
def to_centered(q):
    u = (q - SHIFT) @ AM.T
    c = u.copy()
    c[..., 1:] = u[..., 1:] + WS * np.sin(u[..., :1] + PHASE)
    return c


def to_latent_q(c):
    u = c.copy()
    u[..., 1:] = c[..., 1:] - WS * np.sin(c[..., :1] + PHASE)
    return u @ AINV.T + SHIFT


def potential(q):
    c = to_centered(q)
    v = c[..., 0]
    x = c[..., 1:]
    return (0.5 * (v / SV) ** 2 + 0.5 * (D - 1) * v
            + 0.5 * np.exp(-v) * np.sum(x ** 2, axis=-1))


def grad_potential(q):
    u = (q - SHIFT) @ AM.T
    c = u.copy()
    c[..., 1:] = u[..., 1:] + WS * np.sin(u[..., :1] + PHASE)
    v = c[..., 0]
    x = c[..., 1:]
    gc = np.empty_like(c)
    ev = np.exp(-v)
    gc[..., 0] = v / SV ** 2 + 0.5 * (D - 1) - 0.5 * ev * np.sum(x ** 2, axis=-1)
    gc[..., 1:] = ev[..., None] * x
    gu = gc.copy()
    gu[..., 0] = gc[..., 0] + WS * np.sum(gc[..., 1:] * np.cos(u[..., :1] + PHASE), axis=-1)
    return gu @ AM


def hamiltonian(q, p):
    return potential(q) + 0.5 * np.einsum("...i,ij,...j->...", p, GINV, p)


def residual_z(c):
    z = np.empty_like(c)
    z[..., 0] = c[..., 0] / SV
    z[..., 1:] = np.exp(-c[..., :1] / 2.0) * c[..., 1:]
    return z


# ----------------------------------------------------------------------------- diagnostics
def split_rhat(x):
    """x: [chains, n]. Textbook split-Rhat (BDA3)."""
    x = np.asarray(x, float)
    n = x.shape[1] // 2
    s = np.concatenate([x[:, :n], x[:, n:2 * n]], axis=0)
    m = s.shape[0]
    w = s.var(axis=1, ddof=1).mean()
    b = n * s.mean(axis=1).var(ddof=1)
    var_plus = (n - 1) / n * w + b / n
    return float(np.sqrt(var_plus / w))


def ess_ips(x):
    """x: [chains, n]. Initial-positive-sequence ESS (Geyer) from pooled autocovariances."""
    x = np.asarray(x, float)
    m, n = x.shape
    xc = x - x.mean(axis=1, keepdims=True)
    nfft = 1 << (2 * n - 1).bit_length()
    f = np.fft.rfft(xc, nfft, axis=1)
    acov = np.fft.irfft(f * np.conj(f), nfft, axis=1)[:, :n] / n  # biased autocovariance
    w = x.var(axis=1, ddof=1).mean()
    b = n * x.mean(axis=1).var(ddof=1) if m > 1 else 0.0
    var_plus = (n - 1) / n * w + b / n
    rho = 1.0 - (w - acov.mean(axis=0)) / var_plus
    rho[0] = 1.0
    tau = -1.0
    t = 0
    while t + 1 < n:
        pair = rho[t] + rho[t + 1]
        if pair <= 0:
            break
        tau += 2.0 * pair
        t += 2
    tau = max(tau, 1e-12)
    return float(m * n / tau)


def linear(err, full, zero):
    return float(np.clip((zero - err) / (zero - full), 0.0, 1.0))


# ----------------------------------------------------------------------------- integrators
def fgrad(q, grad, eps=1e-5):
    """force and force-gradient term  H_U(q) G g(q)  (directional finite difference)."""
    g = grad(q)
    d = g @ GINV
    hg = (grad(q + eps * d) - grad(q - eps * d)) / (2 * eps)
    return g, hg


def fg_map(q, p, h, n, prm, grad=grad_potential):
    """Symmetric force-gradient splitting, per step (palindromic, 7 stages)
       D(b1) K(a1;k1) D(b2) K(a2;k2) D(b2) K(a1;k1) D(b1),
       K(a;k): p -= a h (g + k h^2 H_U G g),  D(b): q += b h G p."""
    b1, b2, a1, a2, k1, k2 = prm
    q = q.copy()
    p = p.copy()
    for _ in range(n):
        q = q + b1 * h * (p @ GINV)
        g, hg = fgrad(q, grad)
        p = p - a1 * h * (g + k1 * h * h * hg)
        q = q + b2 * h * (p @ GINV)
        g, hg = fgrad(q, grad)
        p = p - a2 * h * (g + k2 * h * h * hg)
        q = q + b2 * h * (p @ GINV)
        g, hg = fgrad(q, grad)
        p = p - a1 * h * (g + k1 * h * h * hg)
        q = q + b1 * h * (p @ GINV)
    return q, p


def pv_map(q, p, h, n, grad=grad_potential):
    q = q + 0.5 * h * (p @ GINV)
    p = p.copy()
    for i in range(n):
        p = p - h * grad(q)
        q = q + (h if i < n - 1 else 0.5 * h) * (p @ GINV)
    return q, p


def euler_map(q, p, h, n, grad=grad_potential):  # drift-then-kick (first order)
    for _ in range(n):
        q = q + h * (p @ GINV)
        p = p - h * grad(q)
    return q, p


def frozen_map(q, p, h, n):  # gradient evaluated once, never refreshed
    g0 = grad_potential(q)
    q = q + 0.5 * h * (p @ GINV)
    p = p.copy()
    for i in range(n):
        p = p - h * g0
        q = q + (h if i < n - 1 else 0.5 * h) * (p @ GINV)
    return q, p


def levenberg_marquardt(resid, x0, iters=25):
    x = np.array(x0, float)
    r = resid(x)
    f = r @ r
    lam = 1e-3
    for _ in range(iters):
        J = np.empty((len(r), len(x)))
        for i in range(len(x)):
            d = 1e-6 * max(1.0, abs(x[i]))
            xp = x.copy()
            xp[i] += d
            J[:, i] = (resid(xp) - r) / d
        Hm = J.T @ J
        gv = J.T @ r
        while True:
            dx = -np.linalg.solve(Hm + lam * np.diag(np.diag(Hm) + 1e-12), gv)
            rn = resid(x + dx)
            fn = rn @ rn
            if np.isfinite(fn) and fn < f:
                x, r, f = x + dx, rn, fn
                lam = max(lam / 3, 1e-9)
                break
            lam *= 5
            if lam > 1e8:
                return x, float(np.sqrt(f / len(r)))
    return x, float(np.sqrt(f / len(r)))


# ----------------------------------------------------------------------------- 1. kernel audit
def kernel_audit():
    b = np.load(os.path.join(DATA, "candidate_transition_bundle.npz"))
    pan = np.load(os.path.join(DATA, "candidate_chain_panel.npz"))
    assert list(b["candidate_ids"]) == CAND_IDS and list(pan["candidate_ids"]) == CAND_IDS
    ladder = b["step_size_ladder"]
    q0, p0 = b["probe_states"], b["probe_momenta"]
    base = int(np.argmin(np.abs(ladder - SCH["step_size"])))
    h0 = hamiltonian(q0, p0)
    rows = []
    for ci, cid in enumerate(CAND_IDS):
        rm = []
        for s in range(len(ladder)):
            dh = hamiltonian(b["proposal_states"][ci, s], b["proposal_momenta"][ci, s]) - h0
            rm.append(np.sqrt(np.mean(dh ** 2)))
        rm = np.array(rm)
        slope = float(np.polyfit(np.log(ladder), np.log(rm), 1)[0])
        rev = (np.linalg.norm(b["reverse_states"][ci, base] - q0, axis=1)
               + np.linalg.norm(b["reverse_momenta"][ci, base] + p0, axis=1))
        vin = b["volume_input"]
        X = np.c_[vin, np.ones(len(vin))]
        W = np.linalg.lstsq(X, b["volume_output"][ci], rcond=None)[0]
        logdet = float(abs(np.linalg.slogdet(W[:-1].T)[1]))
        acc = float(np.mean(pan["panel_accepted"][ci]))
        sv = pan["panel_centered_samples"][ci][..., 0]
        r = dict(candidate_id=cid, energy_rmse=float(rm[base]), energy_slope=slope,
                 reverse_p95=float(np.percentile(rev, 95)), volume_logdet_abs=logdet,
                 acceptance_rate=acc, panel_mean_v=float(sv.mean()),
                 panel_var_v=float(sv.reshape(-1).var(ddof=1)),
                 panel_ess_v=ess_ips(sv), panel_rhat_v=split_rhat(sv))
        r["validity_score"] = float(
            0.24 * linear(r["energy_rmse"], 0.01, 0.18)
            + 0.24 * linear(r["reverse_p95"], 1e-8, 5e-3)
            + 0.20 * linear(r["volume_logdet_abs"], 1e-5, 0.08)
            + 0.16 * linear(abs(r["panel_var_v"] - SV ** 2) / SV ** 2, 0.08, 0.55)
            + 0.16 * linear(abs(0.82 - r["acceptance_rate"]), 0.25, 0.80))
        rows.append(r)
    cols = ["candidate_id", "energy_rmse", "energy_slope", "reverse_p95", "volume_logdet_abs",
            "acceptance_rate", "panel_mean_v", "panel_var_v", "panel_ess_v", "panel_rhat_v",
            "validity_score"]
    with open(os.path.join(OUT, "kernel_audit.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] if c == "candidate_id" else repr(float(r[c])) for c in cols])
    return rows, b


# ----------------------------------------------------------------------------- 2/3. inference
def rms(a, b_):
    return float(np.sqrt(np.mean((a - b_) ** 2)))


def infer_valid_map(b, sel):
    """Infer step count and fit force-gradient splitting coefficients on candidate `sel`."""
    ladder = b["step_size_ladder"]
    q0, p0 = b["probe_states"], b["probe_momenta"]
    Qs, Ps = b["proposal_states"][sel], b["proposal_momenta"][sel]
    # number of steps: scan with the plain second-order scheme
    scan = {}
    for n in range(4, 41):
        e = 0.0
        for s in (0, 1):
            with np.errstate(all="ignore"):
                q, p = pv_map(q0, p0, ladder[s], n)
            e += rms(q, Qs[s]) ** 2 + rms(p, Ps[s]) ** 2
        scan[n] = float(np.sqrt(e / 2)) if np.isfinite(e) else np.inf
    n_steps = min(scan, key=scan.get)
    print("n_steps scan (best 3):", sorted(scan.items(), key=lambda kv: kv[1])[:3])

    def resid(x):
        out = []
        for s in range(len(ladder)):
            with np.errstate(all="ignore"):
                q, p = fg_map(q0, p0, ladder[s], n_steps, x)
            out += [(q - Qs[s]).ravel(), (p - Ps[s]).ravel()]
        r = np.concatenate(out)
        return np.where(np.isfinite(r), r, 1e3)

    # start: drift-kick-drift core with a force-gradient term, refined by least squares
    start = [0.0, 0.5, 0.0, 1.0, 0.0, 0.065]
    prm, fit_rms = levenberg_marquardt(resid, start, iters=40)
    print("LM fit from", start, "->", np.round(prm, 5), "rms/element", fit_rms)
    best = (prm, fit_rms)
    # noise floor reference: disagreement between two independent perturbed copies
    return int(n_steps), prm, best[1]


def build_mechanisms(b, prm, n_steps):
    """Return {label: callable(h)->(q,p)} constructed from the reference map (no fitting to the
    candidate except one scalar nuisance parameter where the mechanism needs it)."""
    ladder = b["step_size_ladder"]
    q0, p0 = b["probe_states"], b["probe_momenta"]
    ref = {}
    for s, h in enumerate(ladder):
        ref[s] = fg_map(q0, p0, h, n_steps, prm)
    mech = {}
    mech["valid_transition"] = {s: ref[s] for s in ref}
    mech["energy_drift"] = {s: euler_map(q0, p0, h, n_steps) for s, h in enumerate(ladder)}
    mech["delayed_response"] = {s: frozen_map(q0, p0, h, n_steps) for s, h in enumerate(ladder)}
    mech["coordinate_mismatch"] = {
        s: fg_map(q0, p0, h, n_steps, prm, grad=lambda q: q) for s, h in enumerate(ladder)}
    return ref, mech


def label_candidates(b, rows, prm, n_steps):
    ladder = b["step_size_ladder"]
    q0, p0 = b["probe_states"], b["probe_momenta"]
    ref, mech = build_mechanisms(b, prm, n_steps)
    n_c = len(CAND_IDS)
    resid = {lab: np.zeros(n_c) for lab in LABELS}
    extra = {}
    for ci in range(n_c):
        Qc, Pc = b["proposal_states"][ci], b["proposal_momenta"][ci]
        for lab in ("valid_transition", "energy_drift", "delayed_response", "coordinate_mismatch"):
            e = 0.0
            for s in range(len(ladder)):
                q, p = mech[lab][s]
                e += rms(q, Qc[s]) ** 2 + rms(p, Pc[s]) ** 2
            resid[lab][ci] = np.sqrt(e / len(ladder)) if np.isfinite(e) else np.inf
        # volume_loss: reference map followed by momentum damping p *= exp(-kappa h)
        ks = []
        for s, h in enumerate(ladder):
            pr = ref[s][1]
            r = np.sum(Pc[s] * pr) / np.sum(pr * pr)
            ks.append(-np.log(max(r, 1e-12)) / h)
        kappa = float(np.mean(ks))
        e = 0.0
        for s, h in enumerate(ladder):
            e += rms(ref[s][0], Qc[s]) ** 2 + rms(ref[s][1] * np.exp(-kappa * h), Pc[s]) ** 2
        resid["volume_loss"][ci] = np.sqrt(e / len(ladder))
        # terminal_imbalance: reference map with the final drift altered  q += c h G p
        num = den = 0.0
        for s, h in enumerate(ladder):
            d = h * (ref[s][1] @ GINV)
            num += np.sum((Qc[s] - ref[s][0]) * d)
            den += np.sum(d * d)
        c = num / den
        e = 0.0
        for s, h in enumerate(ladder):
            d = h * (ref[s][1] @ GINV)
            e += rms(ref[s][0] + c * d, Qc[s]) ** 2 + rms(ref[s][1], Pc[s]) ** 2
        resid["terminal_imbalance"][ci] = np.sqrt(e / len(ladder))
        extra[CAND_IDS[ci]] = dict(damping_kappa=kappa, terminal_drift_shift=float(c))
    # exact assignment (6x6) minimising the sum of log residuals
    R = np.array([[resid[lab][ci] for lab in LABELS] for ci in range(n_c)])
    best, best_perm = np.inf, None
    for perm in itertools.permutations(range(len(LABELS)), n_c):
        cost = sum(np.log(R[ci, perm[ci]] + 1e-12) for ci in range(n_c))
        if cost < best:
            best, best_perm = cost, perm
    assign = {CAND_IDS[ci]: LABELS[best_perm[ci]] for ci in range(n_c)}
    print("mechanism residual table (rms elementwise; rows candidates, cols labels)")
    print("            " + " ".join(f"{l[:12]:>13s}" for l in LABELS))
    for ci in range(n_c):
        print(f"{CAND_IDS[ci]:>11s} " + " ".join(f"{R[ci, j]:13.3g}" for j in range(len(LABELS))))
    return assign, R, extra


# ----------------------------------------------------------------------------- 4. replay
def replay(q_init, moms, unis, h, n_steps, prm):
    nc, nt, _ = moms.shape
    q = q_init.copy()
    acc_lat = np.zeros((nc, nt, D))
    prop_lat = np.zeros((nc, nt, D))
    dh = np.zeros((nc, nt))
    ap = np.zeros((nc, nt))
    acc = np.zeros((nc, nt), dtype=bool)
    for t in range(nt):
        p = moms[:, t]
        h0 = hamiltonian(q, p)
        with np.errstate(all="ignore"):
            qn, pn = fg_map(q, p, h, n_steps, prm)
            d = hamiltonian(qn, pn) - h0
        d = np.where(np.isfinite(d), d, np.inf)
        a = np.exp(-np.clip(d, 0.0, 700.0))
        a = np.where(d <= 0, 1.0, a)
        ok = unis[:, t] < a
        q = np.where(ok[:, None], qn, q)
        acc_lat[:, t] = q
        prop_lat[:, t] = qn
        dh[:, t] = d
        ap[:, t] = a
        acc[:, t] = ok
    return q, acc_lat, prop_lat, dh, ap, acc


def main():
    t0 = time.time()
    rows, b = kernel_audit()
    for r in rows:
        print({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})
    sel = int(np.argmax([r["validity_score"] for r in rows]))
    print("selected by validity:", CAND_IDS[sel])

    n_steps, prm, fit_rms = infer_valid_map(b, sel)
    print("inferred n_steps", n_steps, "params", prm, "fit rms", fit_rms, f"({time.time() - t0:.0f}s)")
    assign, R, extra = label_candidates(b, rows, prm, n_steps)
    assert assign[CAND_IDS[sel]] == "valid_transition", assign
    assert sorted(assign.values()) == sorted(LABELS), assign
    json.dump({cid: assign[cid] for cid in CAND_IDS},
              open(os.path.join(OUT, "failure_modes.json"), "w"), indent=2)
    assert n_steps == SCH["integration_steps"], (n_steps, SCH["integration_steps"])

    # held-out probes for the fitted map (probes are all used in the fit; report in-sample rms)
    json.dump(dict(
        selected_candidate=CAND_IDS[sel], selected_candidate_id=CAND_IDS[sel],
        label="valid_transition", validity_score=rows[sel]["validity_score"],
        inferred_transition=dict(
            family="symmetric force-gradient splitting (second-order, drift-kick-drift core)",
            step="D(b1) K(a1;k1) D(b2) K(a2;k2) D(b2) K(a1;k1) D(b1), K(a;k): p -= a h (grad U + k h^2 H_U G grad U)",
            integration_steps=n_steps, b1=float(prm[0]), b2=float(prm[1]), a1=float(prm[2]),
            a2=float(prm[3]), k1=float(prm[4]), k2=float(prm[5]),
            proposal_fit_rms_elementwise=float(fit_rms),
            note="fit to observed proposal arrays of the selected candidate; observation noise ~2e-5 per element; coefficients are only weakly identified individually"),
        production=dict(step_size=SCH["step_size"], integration_steps=SCH["integration_steps"]),
        holdout=dict(step_size=SCH["holdout_step_size"],
                     integration_steps=SCH["holdout_integration_steps"]),
        mechanism_residuals={CAND_IDS[i]: {LABELS[j]: float(R[i, j]) for j in range(len(LABELS))}
                             for i in range(len(CAND_IDS))},
        mechanism_parameters=extra,
    ), open(os.path.join(OUT, "selected_kernel.json"), "w"), indent=2)

    # ---------------- production replay
    q_init = np.load(os.path.join(DATA, "initial_latent_states.npy"))
    moms = np.load(os.path.join(DATA, "transition_momenta.npy"))
    unis = np.load(os.path.join(DATA, "transition_uniforms.npy"))
    nc, nt = unis.shape
    assert nt == SCH["total_transitions"] and nc == SCH["n_chains"]
    qf, acc_lat, prop_lat, dh, ap, acc = replay(q_init, moms, unis, SCH["step_size"],
                                                SCH["integration_steps"], prm)
    na = SCH["audit_transitions"]
    np.savez(os.path.join(OUT, "transition_audit.npz"),
             accepted_latent=acc_lat[:, :na], proposal_latent=prop_lat[:, :na],
             delta_h=dh[:, :na], accept_prob=ap[:, :na], accepted=acc[:, :na])
    w = SCH["warmup_transitions"]
    latent = acc_lat[:, w:]
    assert latent.shape == (nc, SCH["kept_transitions"], D)
    cen = to_centered(latent)
    np.save(os.path.join(OUT, "latent_samples.npy"), latent)
    np.save(os.path.join(OUT, "samples.npy"), cen)

    # ---------------- held-out replay
    hq = np.load(os.path.join(DATA, "holdout_initial_latent_states.npy"))
    hm = np.load(os.path.join(DATA, "holdout_transition_momenta.npy"))
    hu = np.load(os.path.join(DATA, "holdout_transition_uniforms.npy"))
    assert hm.shape[1] == SCH["holdout_transitions"] and hm.shape[0] == SCH["holdout_chains"]
    hqf, hacc_lat, hprop_lat, hdh, hap, hacc = replay(hq, hm, hu, SCH["holdout_step_size"],
                                                      SCH["holdout_integration_steps"], prm)
    nh = SCH["holdout_audit_transitions"]
    np.savez(os.path.join(OUT, "holdout_transition_audit.npz"),
             accepted_latent=hacc_lat[:, :nh], proposal_latent=hprop_lat[:, :nh],
             delta_h=hdh[:, :nh], accept_prob=hap[:, :nh], accepted=hacc[:, :nh])
    np.save(os.path.join(OUT, "holdout_terminal_states.npy"), hacc_lat[:, -1])

    # ---------------- energy diagnostics (all replayed production transitions)
    with open(os.path.join(OUT, "energy_diagnostics.csv"), "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["chain_id", "acceptance_rate", "mean_abs_delta_h", "p95_abs_delta_h",
                     "max_abs_delta_h"])
        for c in range(nc):
            a = np.abs(dh[c])
            wr.writerow([c, float(acc[c].mean()), float(a.mean()), float(np.percentile(a, 95)),
                         float(a.max())])

    # ---------------- sample diagnostics
    v = cen[..., 0]
    r2 = np.sum(cen[..., 1:] ** 2, axis=-1)
    z = residual_z(cen).reshape(-1, D)
    adh = np.abs(dh)
    diag = dict(
        mean_v=float(v.mean()), var_v=float(v.reshape(-1).var(ddof=1)),
        mean_radius2=float(r2.mean()),
        split_rhat_v=split_rhat(v), ess_v=ess_ips(v),
        split_rhat_radius2=split_rhat(r2), ess_radius2=ess_ips(r2),
        overall_acceptance_rate=float(acc.mean()),
        chain_acceptance_rates=[float(x) for x in acc.mean(axis=1)],
        mean_abs_delta_h=float(adh.mean()), p95_abs_delta_h=float(np.percentile(adh, 95)),
        max_abs_delta_h=float(adh.max()),
        latent_mean_abs_max=float(np.max(np.abs(z.mean(axis=0)))),
        latent_var_abs_max=float(np.max(np.abs(z.var(axis=0, ddof=1) - 1.0))),
        left_tail_prob_v_lt_minus5=float(np.mean(v < -5.0)),
        right_tail_prob_v_gt_5=float(np.mean(v > 5.0)),
        # extras (not required): conventions and kept-only acceptance
        latent_var_max=float(np.max(z.var(axis=0, ddof=1))),
        kept_acceptance_rate=float(acc[:, w:].mean()),
        expected_radius2_global=float((D - 1) * np.mean(np.exp(v))),
    )
    json.dump(diag, open(os.path.join(OUT, "diagnostics.json"), "w"), indent=2)

    # ---------------- funnel profile
    bins = list(csv.DictReader(open(os.path.join(DATA, "profile_bins.csv"))))
    vf, rf = v.reshape(-1), r2.reshape(-1)
    prof = []
    for i, r in enumerate(bins):
        lo, hi = float(r["v_left"]), float(r["v_right"])
        last = i == len(bins) - 1
        m = (vf >= lo) & ((vf <= hi) if last else (vf < hi))
        k = int(m.sum())
        prof.append(dict(bin_id=int(r["bin_id"]), v_left=lo, v_right=hi, count=k,
                         fraction=k / vf.size,
                         mean_v=float(vf[m].mean()) if k else float("nan"),
                         mean_radius2=float(rf[m].mean()) if k else float("nan"),
                         expected_radius2=float((D - 1) * np.mean(np.exp(vf[m]))) if k else float("nan")))
    pc = ["bin_id", "v_left", "v_right", "count", "fraction", "mean_v", "mean_radius2",
          "expected_radius2"]
    with open(os.path.join(OUT, "funnel_profile.csv"), "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(pc)
        for r in prof:
            wr.writerow([r[c] for c in pc])

    make_figure(rows, assign, v, prof, dh, acc, hacc)
    print(json.dumps(diag, indent=1))
    print(f"done in {time.time() - t0:.0f}s")


def make_figure(rows, assign, v, prof, dh, acc, hacc):
    fig, ax = plt.subplots(2, 2, figsize=(11, 8), constrained_layout=True)
    cols = ["#0072B2", "#E69F00", "#009E73", "#CC79A7"]
    a = ax[0, 0]
    for c in range(v.shape[0]):
        a.plot(v[c], lw=0.6, color=cols[c % 4], alpha=0.8, label=f"chain {c}")
    a.set_xlabel("kept transition")
    a.set_ylabel("v")
    a.set_title("trace of v")
    a.legend(frameon=False, fontsize=8, ncol=2)
    a = ax[0, 1]
    a.hist(v.reshape(-1), bins=60, density=True, color="#0072B2", alpha=0.7, label="samples")
    xs = np.linspace(-9, 9, 400)
    a.plot(xs, np.exp(-0.5 * (xs / SV) ** 2) / (SV * np.sqrt(2 * np.pi)), color="#D55E00",
           label=f"N(0, {SV:g}^2)")
    a.set_xlabel("v")
    a.set_ylabel("density")
    a.set_title("marginal of v")
    a.legend(frameon=False, fontsize=8)
    a = ax[1, 0]
    ok = [r for r in prof if r["count"] > 0]
    xs = np.arange(len(ok))
    a.bar(xs - 0.18, [r["mean_radius2"] for r in ok], 0.36, color="#0072B2", label="mean radius2")
    a.bar(xs + 0.18, [r["expected_radius2"] for r in ok], 0.36, color="#E69F00",
          label="(d-1) mean(exp v)")
    a.set_xticks(xs)
    a.set_xticklabels([f"[{r['v_left']:g},{r['v_right']:g})" for r in ok], fontsize=8)
    a.set_yscale("log")
    a.set_xlabel("v bin")
    a.set_title("funnel profile")
    a.legend(frameon=False, fontsize=8)
    a = ax[1, 1]
    vs = [r["validity_score"] for r in rows]
    colr = ["#009E73" if assign[r["candidate_id"]] == "valid_transition" else "#999999" for r in rows]
    a.barh(range(len(rows)), vs, color=colr)
    a.set_yticks(range(len(rows)))
    a.set_yticklabels([f"{r['candidate_id']}\n{assign[r['candidate_id']]}" for r in rows], fontsize=7)
    a.set_xlabel("validity score")
    a.set_xlim(0, 1)
    a.set_title(f"candidate audit; production acc={acc.mean():.3f}, holdout acc={hacc.mean():.3f}")
    fig.savefig(os.path.join(OUT, "overview.png"), dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
