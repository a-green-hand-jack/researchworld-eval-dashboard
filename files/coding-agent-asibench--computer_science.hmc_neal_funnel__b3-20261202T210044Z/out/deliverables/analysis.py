#!/usr/bin/env python
"""Transition-kernel forensic analysis (deterministic; numpy + matplotlib only).

Pipeline
  1. kernel audit of the six anonymous candidates (energy / reversibility / volume / panel chains)
  2. mechanism-based labelling: the selected candidate's transition map is *fitted* (palindromic
     kick/drift splitting, L = integration_steps), then every other candidate is matched against
     failure mechanisms constructed from it
  3. replay of the production and held-out streams with the inferred map
  4. diagnostics, funnel profile, figure
"""
import csv
import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "results")
os.makedirs(OUT, exist_ok=True)

MAN = json.load(open(os.path.join(DATA, "target_manifest.json")))
SCH = json.load(open(os.path.join(DATA, "transition_schedule.json")))
CH = MAN["sampler_chart"]
MAT = np.array(CH["matrix"])
SHIFT = np.array(CH["shift"])
WS = CH["warp_strength"]
PH = np.array(CH["warp_phase"])
G = np.array(MAN["kinetic_metric"]["inverse_mass_matrix"])
SV = MAN["sigma_v"]
D = MAN["dimension"]
IDS = list(MAN["public_candidate_ids"])
LABELS = ["valid_transition", "energy_drift", "terminal_imbalance", "delayed_response",
          "coordinate_mismatch", "volume_loss"]


# ----------------------------------------------------------------------------- target
def to_centered(q):
    u = (q - SHIFT) @ MAT.T
    c = u.copy()
    c[..., 1:] = u[..., 1:] + WS * np.sin(u[..., :1] + PH)
    return c


def potential(q):
    c = to_centered(q)
    v = c[..., 0]
    x = c[..., 1:]
    return 0.5 * (v / SV) ** 2 + 0.5 * (D - 1) * v + 0.5 * np.exp(-v) * (x ** 2).sum(-1)


def grad_potential(q):
    u = (q - SHIFT) @ MAT.T
    c = u.copy()
    c[..., 1:] = u[..., 1:] + WS * np.sin(u[..., :1] + PH)
    v = c[..., 0]
    x = c[..., 1:]
    gc = np.empty_like(c)
    gc[..., 0] = v / SV ** 2 + 0.5 * (D - 1) - 0.5 * np.exp(-v) * (x ** 2).sum(-1)
    gc[..., 1:] = np.exp(-v)[..., None] * x
    gu = gc.copy()
    gu[..., 0] = gc[..., 0] + WS * (gc[..., 1:] * np.cos(u[..., :1] + PH)).sum(-1)
    return gu @ MAT


def kinetic(p):
    return 0.5 * np.einsum("...i,ij,...j->...", p, G, p)


def hamiltonian(q, p):
    return potential(q) + kinetic(p)


def residuals_z(c):
    z = np.empty_like(c)
    z[..., 0] = c[..., 0] / SV
    z[..., 1:] = np.exp(-c[..., :1] / 2) * c[..., 1:]
    return z


# ----------------------------------------------------------------------------- diagnostics
def split_rhat(x):
    """x: [chains, n]. Textbook split-Rhat."""
    x = np.asarray(x, float)
    n = x.shape[1] // 2
    s = np.concatenate([x[:, :n], x[:, x.shape[1] - n:]], 0)
    W = s.var(1, ddof=1).mean()
    B = n * s.mean(1).var(ddof=1)
    var_plus = (n - 1) / n * W + B / n
    return float(np.sqrt(var_plus / W))


def ess_ips(x):
    """Initial-positive-sequence (Geyer) ESS, multi-chain variance estimator. x: [chains, n]."""
    x = np.asarray(x, float)
    m, n = x.shape
    xc = x - x.mean(1, keepdims=True)
    f = np.fft.rfft(xc, 2 * n, axis=1)
    acov = np.fft.irfft(f * np.conj(f), axis=1)[:, :n] / n
    W = x.var(1, ddof=1).mean()
    B = n * x.mean(1).var(ddof=1) if m > 1 else 0.0
    var_plus = (n - 1) / n * W + B / n
    rho = 1.0 - (W - acov.mean(0)) / var_plus
    rho[0] = 1.0
    tau = -1.0
    for k in range(0, n - 1, 2):
        pair = rho[k] + rho[k + 1]
        if pair < 0:
            break
        tau += 2 * pair
    tau = max(tau, 1e-12)
    return float(m * n / tau)


def linear(err, full, zero):
    if err <= full:
        return 1.0
    if err >= zero:
        return 0.0
    return float((zero - err) / (zero - full))


# ----------------------------------------------------------------------------- integrators
def run_scheme(stages, q, p, eps, n_steps, hook=None):
    """stages: list of (kind, coef); kind 'k' (momentum kick) or 'd' (drift with G)."""
    for _ in range(n_steps):
        for kind, c in stages:
            if kind == "k":
                p = p - c * eps * grad_potential(q)
            else:
                q = q + c * eps * (p @ G)
    return q, p


def palindrome_scheme(x):
    """Nine-stage palindromic splitting d a1, k b1, d a2, k b2, d a3, k b2, d a2, k b1, d a1."""
    a1, a2, b1 = x
    a3 = 1 - 2 * a1 - 2 * a2
    b2 = 0.5 - b1
    return [("d", a1), ("k", b1), ("d", a2), ("k", b2), ("d", a3), ("k", b2), ("d", a2), ("k", b1), ("d", a1)]


LEAPFROG = [("k", 0.5), ("d", 1.0), ("k", 0.5)]


def nelder_mead(f, x0, step=0.05, iters=300, tol=1e-13):
    n = len(x0)
    P = [np.array(x0, float)]
    for i in range(n):
        x = np.array(x0, float)
        x[i] += step
        P.append(x)
    F = [f(x) for x in P]
    for _ in range(iters):
        o = np.argsort(F)
        P = [P[i] for i in o]
        F = [F[i] for i in o]
        if abs(F[-1] - F[0]) < tol:
            break
        c = np.mean(P[:-1], 0)
        xr = c + (c - P[-1])
        fr = f(xr)
        if fr < F[0]:
            xe = c + 2 * (c - P[-1])
            fe = f(xe)
            P[-1], F[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < F[-2]:
            P[-1], F[-1] = xr, fr
        else:
            xc = c + 0.5 * (P[-1] - c)
            fc = f(xc)
            if fc < F[-1]:
                P[-1], F[-1] = xc, fc
            else:
                for i in range(1, n + 1):
                    P[i] = P[0] + 0.5 * (P[i] - P[0])
                    F[i] = f(P[i])
    i = int(np.argmin(F))
    return P[i], F[i]


# ----------------------------------------------------------------------------- load
B = np.load(os.path.join(DATA, "candidate_transition_bundle.npz"))
PAN = np.load(os.path.join(DATA, "candidate_chain_panel.npz"))
cand_ids = [str(s) for s in B["candidate_ids"]]
assert cand_ids == IDS
LADDER = B["step_size_ladder"]
Q0, P0 = B["probe_states"], B["probe_momenta"]
PROP_Q, PROP_P = B["proposal_states"], B["proposal_momenta"]
REV_Q, REV_P = B["reverse_states"], B["reverse_momenta"]
VIN, VOUT = B["volume_input"], B["volume_output"]
BASE_J = int(np.argmin(np.abs(LADDER - SCH["step_size"])))
L_STEPS = SCH["integration_steps"]

# ----------------------------------------------------------------------------- 1. kernel audit
rows = []
with np.errstate(all="ignore"):
    h0 = hamiltonian(Q0, P0)
    for i, cid in enumerate(cand_ids):
        dH = hamiltonian(PROP_Q[i], PROP_P[i]) - h0                      # [ladder, probes]
        rmse_by_h = np.sqrt(np.mean(dH ** 2, axis=1))
        slope = float(np.polyfit(np.log(LADDER), np.log(rmse_by_h), 1)[0])
        rev = (np.linalg.norm(REV_Q[i, BASE_J] - Q0, axis=-1)
               + np.linalg.norm(REV_P[i, BASE_J] + P0, axis=-1))
        Xa = np.c_[VIN, np.ones(len(VIN))]
        coef = np.linalg.lstsq(Xa, VOUT[i], rcond=None)[0]
        logdet = float(abs(np.linalg.slogdet(coef[:-1].T)[1]))
        acc = float(PAN["panel_accepted"][i].mean())
        v = PAN["panel_centered_samples"][i][..., 0]                     # [chains, kept]
        pvar = float(v.var(ddof=1))
        e_base = float(rmse_by_h[BASE_J])
        r95 = float(np.percentile(rev, 95))
        score = (0.24 * linear(e_base, 0.01, 0.18) + 0.24 * linear(r95, 1e-8, 5e-3)
                 + 0.20 * linear(logdet, 1e-5, 0.08)
                 + 0.16 * linear(abs(pvar - SV ** 2) / SV ** 2, 0.08, 0.55)
                 + 0.16 * linear(abs(0.82 - acc), 0.25, 0.80))
        rows.append(dict(candidate_id=cid, energy_rmse=e_base, energy_slope=slope, reverse_p95=r95,
                         volume_logdet_abs=logdet, acceptance_rate=acc, panel_mean_v=float(v.mean()),
                         panel_var_v=pvar, panel_ess_v=ess_ips(v), panel_rhat_v=split_rhat(v),
                         validity_score=float(score)))
AUDIT_COLS = ["candidate_id", "energy_rmse", "energy_slope", "reverse_p95", "volume_logdet_abs",
              "acceptance_rate", "panel_mean_v", "panel_var_v", "panel_ess_v", "panel_rhat_v", "validity_score"]
with open(os.path.join(OUT, "kernel_audit.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(AUDIT_COLS)
    for r in rows:
        w.writerow([r[c] if c == "candidate_id" else f"{r[c]:.10g}" for c in AUDIT_COLS])
print("kernel audit:")
for r in rows:
    print("  ", r["candidate_id"], " ".join(f"{r[c]:.4g}" for c in AUDIT_COLS[1:]))

sel_i = int(np.argmax([r["validity_score"] for r in rows]))
sel_id = cand_ids[sel_i]
print("selected by validity score:", sel_id)


# ----------------------------------------------------------------------------- 2. infer the transition map
def probe_err(stages, i, j, steps=L_STEPS, post=None):
    q, p = run_scheme(stages, Q0, P0, LADDER[j], steps)
    if post is not None:
        q, p = post(q, p, LADDER[j])
    e = np.maximum(np.abs(q - PROP_Q[i, j]).max(1), np.abs(p - PROP_P[i, j]).max(1))
    return np.nan_to_num(e, nan=1e9, posinf=1e9)


def fit_loss(x, i, stat):
    with np.errstate(all="ignore"):
        s = palindrome_scheme(x)
        return float(sum(stat(probe_err(s, i, j)) for j in range(len(LADDER))))


# (a) steps: the integration-step count is inferred, not assumed
with np.errstate(all="ignore"):
    step_scan = {n: float(np.median(probe_err(LEAPFROG, sel_i, 0, steps=n))) for n in range(1, 61)}
n_inf = min(step_scan, key=step_scan.get)
print("inferred integration steps per transition:", n_inf, "(schedule:", L_STEPS, ")")
assert n_inf == L_STEPS

# (b) coefficients of the palindromic splitting, multi-start least-log-error fit on all ladder steps
fits = []
starts = [(0.219, 0.351, -0.046), (0.6, 0.1, 0.45), (0.3, 0.1, 0.2), (0.1, 0.3, 0.1), (0.42, 0.10, -0.22),
          (0.5, 0.0, 0.0)]
mean_log = lambda e: float(np.mean(np.log(e + 2e-5)))
for x0 in starts:
    x, f = nelder_mead(lambda x: fit_loss(x, sel_i, mean_log), x0, 0.05, 400)
    fits.append((f, x))
fits.sort(key=lambda t: t[0])
x_fit = fits[0][1]
print("splitting fit (a1,a2,b1):", x_fit, " loss", fits[0][0])

# ----------------------------------------------------------------------------- mechanism library
V_STAGES = palindrome_scheme(x_fit)


def mech_valid(q, p, e):
    return run_scheme(V_STAGES, q, p, e, L_STEPS)


def mech_no_terminal_drift(q, p, e):
    q, p = run_scheme(V_STAGES, q, p, e, L_STEPS - 1)
    return run_scheme(V_STAGES[:-1], q, p, e, 1)


def mech_kick_drift(q, p, e):          # first-order (no half kicks): drift, kick repeated
    return run_scheme([("d", 1.0), ("k", 1.0)], q, p, e, L_STEPS)


def mech_frozen_gradient(q, p, e):     # gradient never refreshed after the first evaluation
    g = grad_potential(q)
    T = e * L_STEPS
    return q + T * (p @ G) - 0.5 * T * T * (g @ G), p - T * g


def mech_damped(gam):
    def f(q, p, e):
        q, p = run_scheme(V_STAGES, q, p, e, L_STEPS)
        return q, p * np.exp(-gam * e * L_STEPS)
    return f


def mech_err(fn, i, js=range(len(LADDER))):
    out = []
    with np.errstate(all="ignore"):
        for j in js:
            q, p = fn(Q0, P0, LADDER[j])
            e = np.maximum(np.abs(q - PROP_Q[i, j]).max(1), np.abs(p - PROP_P[i, j]).max(1))
            out.append(np.nanmedian(np.nan_to_num(e, nan=1e9, posinf=1e9)))
    return float(np.mean(out))


def affine_residual(i):
    X = np.c_[Q0, P0, np.ones(len(Q0))]
    Y = np.c_[PROP_Q[i, 2], PROP_P[i, 2]]
    C = np.linalg.lstsq(X, Y, rcond=None)[0]
    return float(np.abs(X @ C - Y).max() / Y.std())


# damping rate for the volume-loss mechanism: 1-D grid refinement on the least-damped-matching candidate
def fit_gamma(i):
    grid = np.linspace(0.0, 1.0, 101)
    errs = [mech_err(mech_damped(g), i, (0, 2)) for g in grid]
    g0 = grid[int(np.argmin(errs))]
    grid = np.linspace(g0 - 0.01, g0 + 0.01, 41)
    errs = [mech_err(mech_damped(g), i, (0, 2)) for g in grid]
    return float(grid[int(np.argmin(errs))])


MECH_TOL = 1e-3          # per-component replay error that counts as "reproduces the candidate"
evidence = {}
label_of = {}
for i, cid in enumerate(cand_ids):
    ev = {"valid_transition": mech_err(mech_valid, i),
          "terminal_imbalance": mech_err(mech_no_terminal_drift, i),
          "energy_drift": mech_err(mech_kick_drift, i),
          "delayed_response": mech_err(mech_frozen_gradient, i),
          "volume_loss": min(mech_err(mech_damped(g), i, (0, 2)) for g in (0.1, 0.2, 0.35, 0.5)),
          "coordinate_mismatch": affine_residual(i)}
    evidence[cid] = ev
    # coordinate_mismatch is judged on affine-ness of the proposal map (a linear map cannot be funnel dynamics)
    cm = ev["coordinate_mismatch"] < 1e-3
    cands = {k: v for k, v in ev.items() if k not in ("coordinate_mismatch", "volume_loss")}
    best = min(cands, key=cands.get)
    if cm:
        label_of[cid] = "coordinate_mismatch"
    elif cands[best] < MECH_TOL:
        label_of[cid] = best
    else:
        label_of[cid] = None
for cid in cand_ids:        # volume loss: refine the damping rate on still-unlabelled candidates
    if label_of[cid] is None:
        i = cand_ids.index(cid)
        g = fit_gamma(i)
        e = mech_err(mech_damped(g), i, (0, 2))
        evidence[cid]["volume_loss_fit_gamma"] = g
        evidence[cid]["volume_loss_fit_err"] = e
        if e < MECH_TOL:
            label_of[cid] = "volume_loss"
assert all(v is not None for v in label_of.values()), label_of
assert sorted(label_of.values()) == sorted(LABELS), label_of
assert label_of[sel_id] == "valid_transition"

# sharpen a1 using the terminal-imbalance candidate (it omits exactly the final drift stage a1*eps)
ti = [c for c in cand_ids if label_of[c] == "terminal_imbalance"][0]
ti_i = cand_ids.index(ti)
num = den = 0.0
for j in range(len(LADDER)):
    qd = PROP_Q[sel_i, j] - PROP_Q[ti_i, j]
    gp = LADDER[j] * PROP_P[sel_i, j] @ G
    num += float((qd * gp).sum())
    den += float((gp * gp).sum())
a1_hat = num / den
x_ref, f_ref = nelder_mead(lambda y: fit_loss([a1_hat, y[0], y[1]], sel_i, lambda e: float(np.log(e.max()))),
                           (x_fit[1], x_fit[2]), 0.01, 300)
X_FINAL = (a1_hat, float(x_ref[0]), float(x_ref[1]))
V_STAGES = palindrome_scheme(X_FINAL)
resid_final = [float(probe_err(V_STAGES, sel_i, j).max()) for j in range(len(LADDER))]
print("a1 from terminal-imbalance candidate:", a1_hat)
print("final splitting (a1,a2,b1):", X_FINAL, " max probe err by ladder step:", resid_final)
print("labels:", label_of)
for cid in cand_ids:
    print("  evidence", cid, {k: round(v, 6) for k, v in evidence[cid].items()})

failure_modes = {cid: label_of[cid] for cid in cand_ids}
json.dump(failure_modes, open(os.path.join(OUT, "failure_modes.json"), "w"), indent=2)
a1, a2, b1 = X_FINAL
json.dump({
    "selected_candidate_id": sel_id,
    "candidate_id": sel_id,
    "failure_mode": "valid_transition",
    "validity_score": rows[sel_i]["validity_score"],
    "transition_map": {
        "family": "palindromic kick/drift splitting (fourth-order-style, 9 stages), momentum-flip reversible",
        "stages": [{"kind": "drift" if k == "d" else "kick", "coefficient": float(c)} for k, c in V_STAGES],
        "drift_uses": "q <- q + c*eps * p @ inverse_mass_matrix",
        "kick_uses": "p <- p - c*eps * grad_U(q)",
        "coefficients": {"a1": a1, "a2": a2, "a3": 1 - 2 * a1 - 2 * a2, "b1": b1, "b2": 0.5 - b1},
        "integration_steps": L_STEPS,
        "production_step_size": SCH["step_size"],
        "holdout_step_size": SCH["holdout_step_size"],
        "holdout_integration_steps": SCH["holdout_integration_steps"],
        "max_probe_error_by_ladder_step": resid_final,
        "acceptance": "accept if u < min(1, exp(-(H(proposal)-H(current)))); momentum supplied by the stream",
    },
    "evidence": evidence,
}, open(os.path.join(OUT, "selected_kernel.json"), "w"), indent=2)


# ----------------------------------------------------------------------------- 3. replay
def replay(q_init, momenta, uniforms, eps, n_steps, n_audit):
    n_ch, n_tr, _ = momenta.shape
    q = q_init.copy()
    acc_state = np.empty((n_ch, n_tr, D))
    prop_state = np.empty((n_ch, n_tr, D))
    dh = np.empty((n_ch, n_tr))
    ap = np.empty((n_ch, n_tr))
    acc = np.zeros((n_ch, n_tr), bool)
    with np.errstate(all="ignore"):
        for t in range(n_tr):
            p = momenta[:, t]
            qn, pn = run_scheme(V_STAGES, q, p, eps, n_steps)
            d = hamiltonian(qn, pn) - hamiltonian(q, p)
            d = np.where(np.isfinite(d), d, np.inf)
            a = np.minimum(1.0, np.exp(-d))
            ok = uniforms[:, t] < a
            q = np.where(ok[:, None], qn, q)
            acc_state[:, t], prop_state[:, t], dh[:, t], ap[:, t], acc[:, t] = q, qn, d, a, ok
    return acc_state, prop_state, dh, ap, acc


q_init = np.load(os.path.join(DATA, "initial_latent_states.npy"))
mom = np.load(os.path.join(DATA, "transition_momenta.npy"))
uni = np.load(os.path.join(DATA, "transition_uniforms.npy"))
WARM, KEPT, NAUD = SCH["warmup_transitions"], SCH["kept_transitions"], SCH["audit_transitions"]
assert mom.shape[1] == WARM + KEPT == SCH["total_transitions"]
st, pst, dh, ap, ac = replay(q_init, mom, uni, SCH["step_size"], L_STEPS, NAUD)
latent = st[:, WARM:]
samples = to_centered(latent)
np.save(os.path.join(OUT, "latent_samples.npy"), latent)
np.save(os.path.join(OUT, "samples.npy"), samples)
np.savez(os.path.join(OUT, "transition_audit.npz"), accepted_latent=st[:, :NAUD], proposal_latent=pst[:, :NAUD],
         delta_h=dh[:, :NAUD], accept_prob=ap[:, :NAUD], accepted=ac[:, :NAUD])

hq0 = np.load(os.path.join(DATA, "holdout_initial_latent_states.npy"))
hmom = np.load(os.path.join(DATA, "holdout_transition_momenta.npy"))
huni = np.load(os.path.join(DATA, "holdout_transition_uniforms.npy"))
assert hmom.shape[:2] == (SCH["holdout_chains"], SCH["holdout_transitions"])
hst, hpst, hdh, hap, hac = replay(hq0, hmom, huni, SCH["holdout_step_size"], SCH["holdout_integration_steps"],
                                  SCH["holdout_audit_transitions"])
HA = SCH["holdout_audit_transitions"]
np.savez(os.path.join(OUT, "holdout_transition_audit.npz"), accepted_latent=hst[:, :HA], proposal_latent=hpst[:, :HA],
         delta_h=hdh[:, :HA], accept_prob=hap[:, :HA], accepted=hac[:, :HA])
np.save(os.path.join(OUT, "holdout_terminal_states.npy"), hst[:, -1])
print("production acceptance (kept):", ac[:, WARM:].mean(), " holdout acceptance:", hac.mean())

# ----------------------------------------------------------------------------- 4. diagnostics
dhk = np.abs(dh[:, WARM:])
dhk = np.where(np.isfinite(dhk), dhk, np.nan)
chain_acc = ac[:, WARM:].mean(1)
with open(os.path.join(OUT, "energy_diagnostics.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["chain_id", "acceptance_rate", "mean_abs_delta_h", "p95_abs_delta_h", "max_abs_delta_h"])
    for c in range(dhk.shape[0]):
        w.writerow([c, f"{chain_acc[c]:.10g}", f"{np.nanmean(dhk[c]):.10g}",
                    f"{np.nanpercentile(dhk[c], 95):.10g}", f"{np.nanmax(dhk[c]):.10g}"])

v = samples[..., 0]
rad2 = (samples[..., 1:] ** 2).sum(-1)
z = residuals_z(samples).reshape(-1, D)
diag = {
    "mean_v": float(v.mean()),
    "var_v": float(v.var(ddof=1)),
    "mean_radius2": float(rad2.mean()),
    "split_rhat_v": split_rhat(v),
    "ess_v": ess_ips(v),
    "split_rhat_radius2": split_rhat(rad2),
    "ess_radius2": ess_ips(rad2),
    "overall_acceptance_rate": float(ac[:, WARM:].mean()),
    "chain_acceptance_rates": [float(a) for a in chain_acc],
    "mean_abs_delta_h": float(np.nanmean(dhk)),
    "p95_abs_delta_h": float(np.nanpercentile(dhk, 95)),
    "max_abs_delta_h": float(np.nanmax(dhk)),
    "latent_mean_abs_max": float(np.abs(z.mean(0)).max()),
    "latent_var_abs_max": float(np.abs(z.var(0, ddof=1)).max()),
    "left_tail_prob_v_lt_minus5": float((v < -5).mean()),
    "right_tail_prob_v_gt_5": float((v > 5).mean()),
    "latent_var_dev_from_1_max": float(np.abs(z.var(0, ddof=1) - 1).max()),
    "acceptance_rate_all_transitions_incl_warmup": float(ac.mean()),
    "convention_note": "acceptance / |delta_h| diagnostics use the kept (post-warmup) transitions; ESS is the "
                       "Geyer initial-positive-sequence estimate on the unsplit chains",
}
json.dump(diag, open(os.path.join(OUT, "diagnostics.json"), "w"), indent=2)

# funnel profile on the exact bin grid
edges = []
with open(os.path.join(DATA, "profile_bins.csv")) as f:
    for r in csv.DictReader(f):
        edges.append((int(r["bin_id"]), float(r["v_left"]), float(r["v_right"])))
vf, rf = v.ravel(), rad2.ravel()
prof = []
with open(os.path.join(OUT, "funnel_profile.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["bin_id", "v_left", "v_right", "count", "fraction", "mean_v", "mean_radius2", "expected_radius2"])
    for k, (bid, lo, hi) in enumerate(edges):
        m = (vf >= lo) & ((vf < hi) if k < len(edges) - 1 else (vf <= hi))
        n = int(m.sum())
        if n:
            mv, mr, er = vf[m].mean(), rf[m].mean(), (D - 1) * np.exp(vf[m]).mean()
        else:
            mv = mr = er = float("nan")
        prof.append((bid, lo, hi, n, n / vf.size, mv, mr, er))
        w.writerow([bid, lo, hi, n, f"{n / vf.size:.10g}", f"{mv:.10g}", f"{mr:.10g}", f"{er:.10g}"])

# estimator self-check on a chain with a known answer (AR(1), rho=0.7: ESS = N (1-rho)/(1+rho))
rng = np.random.default_rng(0)
rho, N, M = 0.7, 4000, 4
ar = np.zeros((M, N))
for t in range(1, N):
    ar[:, t] = rho * ar[:, t - 1] + np.sqrt(1 - rho ** 2) * rng.standard_normal(M)
selfcheck = {"ar1_ess_estimate": ess_ips(ar), "ar1_ess_truth": M * N * (1 - rho) / (1 + rho),
             "iid_split_rhat": split_rhat(rng.standard_normal((4, 1000))),
             "iid_ess": ess_ips(rng.standard_normal((4, 1000)))}
json.dump(selfcheck, open(os.path.join(OUT, "estimator_selfcheck.json"), "w"), indent=2)
print("self-check:", selfcheck)

# ----------------------------------------------------------------------------- figure
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, ax = plt.subplots(2, 2, figsize=(11, 8), constrained_layout=True)
cols = ["#3b6ea5", "#d9822b", "#4c9a6a", "#9b59b6"]
for c in range(v.shape[0]):
    ax[0, 0].plot(v[c], lw=0.6, color=cols[c % 4], label=f"chain {c}")
ax[0, 0].set(title="Trace of v (kept transitions)", xlabel="kept transition", ylabel="v")
ax[0, 0].legend(frameon=False, fontsize=8, ncol=2)
ax[0, 1].hist(vf, bins=50, density=True, color="#3b6ea5", alpha=0.8, label="kept samples")
g = np.linspace(vf.min() - 1, vf.max() + 1, 300)
ax[0, 1].plot(g, np.exp(-0.5 * (g / SV) ** 2) / (SV * np.sqrt(2 * np.pi)), color="#c0392b", label=r"N(0, $\sigma_v^2$)")
ax[0, 1].set(title="Marginal of v", xlabel="v", ylabel="density")
ax[0, 1].legend(frameon=False, fontsize=8)
ax[1, 0].scatter(vf[::3], np.log(rf[::3]), s=3, alpha=0.35, color="#3b6ea5")
gv = np.linspace(vf.min(), vf.max(), 100)
ax[1, 0].plot(gv, np.log((D - 1) * np.exp(gv)), color="#c0392b", label=r"log E[r$^2$|v]=log((d-1)e$^v$)")
ax[1, 0].set(title="Funnel: log radius² vs v", xlabel="v", ylabel=r"log $\sum x_i^2$")
ax[1, 0].legend(frameon=False, fontsize=8)
pp = [r for r in prof if r[3] > 0]
ax[1, 1].plot([r[5] for r in pp], [r[6] for r in pp], "o-", color="#3b6ea5", label="mean radius²")
ax[1, 1].plot([r[5] for r in pp], [r[7] for r in pp], "s--", color="#c0392b", label="expected (d-1)·mean(e^v)")
ax[1, 1].set_yscale("log")
ax[1, 1].set(title="Funnel profile by v bin", xlabel="bin mean v", ylabel="radius²")
ax[1, 1].legend(frameon=False, fontsize=8)
fig.suptitle(f"Replay of {sel_id} ({label_of[sel_id]}); acceptance {diag['overall_acceptance_rate']:.3f}")
fig.savefig(os.path.join(OUT, "overview.png"), dpi=130)
print("done")
