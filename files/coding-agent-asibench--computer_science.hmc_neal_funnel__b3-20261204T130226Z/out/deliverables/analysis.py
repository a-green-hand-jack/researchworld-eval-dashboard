#!/usr/bin/env python3
"""Audit the observed kernels, identify a reversible splitting, and replay the supplied streams."""
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"


class Funnel:
    def __init__(self, manifest):
        self.dim = manifest["dimension"]
        self.sigma = manifest["sigma_v"]
        chart = manifest["sampler_chart"]
        self.matrix = np.asarray(chart["matrix"])
        self.shift = np.asarray(chart["shift"])
        self.warp = chart["warp_strength"]
        self.phase = np.asarray(chart["warp_phase"])
        self.inv_mass = np.asarray(manifest["kinetic_metric"]["inverse_mass_matrix"])

    def centered(self, q):
        u = (q - self.shift) @ self.matrix.T
        u[..., 1:] += self.warp * np.sin(u[..., :1] + self.phase)
        return u

    def grad(self, q):
        c = self.centered(q)
        v, x = c[..., 0], c[..., 1:]
        gx = np.exp(-v)[..., None] * x
        gv = v / self.sigma**2 + 0.5 * (self.dim - 1 - np.sum(x * gx, axis=-1))
        gv += self.warp * np.sum(gx * np.cos(v[..., None] + self.phase), axis=-1)
        return np.concatenate((gv[..., None], gx), axis=-1) @ self.matrix

    def energy(self, q, p):
        c = self.centered(q)
        v, x = c[..., 0], c[..., 1:]
        return (0.5 * (v / self.sigma)**2 + 0.5 * (self.dim - 1) * v
                + 0.5 * np.exp(-v) * np.sum(x * x, axis=-1)
                + 0.5 * np.sum((p @ self.inv_mass.T) * p, axis=-1))


def integrate(target, q, p, h, steps, stages):
    """Apply the same kick/drift splitting at each integration step."""
    for _ in range(steps):
        for operation, coefficient in stages:
            if coefficient == 0:
                continue
            if operation == "kick":
                p = p - (coefficient * h) * target.grad(q)
            else:
                q = q + (coefficient * h) * (p @ target.inv_mass.T)
    return q, p


def split_rhat(chains):
    n = chains.shape[1] // 2
    split = np.concatenate((chains[:, :n], chains[:, -n:]), axis=0)
    within = np.mean(np.var(split, axis=1, ddof=1))
    between = n * np.var(np.mean(split, axis=1), ddof=1)
    if within == 0:
        return 1.0 if between == 0 else float("inf")
    return float(np.sqrt(((n - 1) * within + between) / (n * within)))


def ips_ess(chains):
    """Pooled within-chain autocorrelations; stop at the first nonpositive lag pair."""
    m, n = chains.shape
    x = chains - chains.mean(axis=1, keepdims=True)
    if not np.any(x):
        return float(m * n)
    fft_length = 1 << (2 * n - 1).bit_length()
    spec = np.fft.rfft(x, n=fft_length, axis=1)
    acov = np.fft.irfft(spec * spec.conj(), n=fft_length, axis=1)[:, :n].mean(axis=0)
    rho = acov / acov[0]
    pairs = rho[1:2 * ((n - 1) // 2) + 1].reshape(-1, 2).sum(axis=1)
    stop = np.flatnonzero(pairs <= 0)
    tau = 1 + 2 * pairs[:stop[0] if stop.size else len(pairs)].sum()
    return float(min(m * n, m * n / tau))


def audit_candidates(target, manifest, schedule, bundle, panel):
    q, p = bundle["probe_states"], bundle["probe_momenta"]
    ladder = bundle["step_size_ladder"]
    base = np.argmin(np.abs(ladder - schedule["step_size"]))
    proposals_q, proposals_p = bundle["proposal_states"], bundle["proposal_momenta"]
    energy_error = target.energy(proposals_q, proposals_p) - target.energy(q, p)
    rmse = np.sqrt(np.mean(energy_error**2, axis=-1))
    reverse_error = (np.linalg.norm(bundle["reverse_states"][:, base] - q, axis=-1)
                     + np.linalg.norm(bundle["reverse_momenta"][:, base] + p, axis=-1))
    vcloud = bundle["volume_input"]
    cloud_design = vcloud - vcloud.mean(axis=0)
    panel_indices = {k: i for i, k in enumerate(panel["candidate_ids"])}

    def linear(error, full, zero):
        return np.clip((zero - error) / (zero - full), 0, 1)

    rows = []
    for i, k in enumerate(bundle["candidate_ids"]):
        j = panel_indices[k]
        v = panel["panel_centered_samples"][j, :, :, 0]
        rate = panel["panel_accepted"][j].mean()
        image = bundle["volume_output"][i]
        local = np.linalg.lstsq(cloud_design, image - image.mean(axis=0), rcond=None)[0]
        logdet = abs(np.linalg.slogdet(local)[1])
        energy = rmse[i, base]
        reverse = np.percentile(reverse_error[i], 95)
        var_v = v.var(ddof=1)
        score = (0.24 * linear(energy, 0.01, 0.18)
                 + 0.24 * linear(reverse, 1e-8, 5e-3)
                 + 0.20 * linear(logdet, 1e-5, 0.08)
                 + 0.16 * linear(abs(var_v - target.sigma**2) / target.sigma**2, 0.08, 0.55)
                 + 0.16 * linear(abs(0.82 - rate), 0.25, 0.80))
        rows.append(dict(candidate_id=str(k), energy_rmse=energy,
                         energy_slope=np.polyfit(np.log(ladder), np.log(rmse[i]), 1)[0],
                         reverse_p95=reverse, volume_logdet_abs=logdet, acceptance_rate=rate,
                         panel_mean_v=v.mean(), panel_var_v=var_v, panel_ess_v=ips_ess(v),
                         panel_rhat_v=split_rhat(v), validity_score=score))
    if set(manifest["public_candidate_ids"]) != {r["candidate_id"] for r in rows}:
        raise ValueError("Unexpected public candidate IDs in the evidence")
    selected = int(np.argmax([r["validity_score"] for r in rows]))
    # A state-only final drift and a momentum-only contraction can be separated
    # directly using the proposals. The tolerances are above the probe noise floor.
    q0, p0 = proposals_q[selected], proposals_p[selected]
    drift = ladder[:, None, None] * (p0 @ target.inv_mass.T)
    rms = lambda a: np.sqrt(np.mean(np.square(a)))
    modes = {}
    for i, row in enumerate(rows):
        dq, dp = proposals_q[i] - q0, proposals_p[i] - p0
        pi = proposals_p[i]
        scale = np.sum(pi * p0, axis=(1, 2)) / np.sum(p0**2, axis=(1, 2))
        dt = np.sum(dq * drift) / np.sum(drift**2)
        if i == selected:
            mode = "valid_transition"
        elif rms(dq) < 1e-4 and np.all(scale < 1) and rms(pi - scale[:, None, None] * p0) < 1e-4:
            mode = "volume_loss"
        elif rms(dp) < 1e-4 and rms(dq - dt * drift) < 1e-4:
            mode = "terminal_imbalance"
        elif row["reverse_p95"] < 5e-3 and row["energy_rmse"] > 0.18:
            mode = "coordinate_mismatch"
        elif row["volume_logdet_abs"] > 0.08 and row["energy_rmse"] > 0.18:
            mode = "energy_drift"
        else:
            mode = "delayed_response"
        modes[row["candidate_id"]] = mode
    return rows, modes, selected


def infer_transition(target, manifest, schedule, bundle, modes, selected):
    """Fit a normalized palindromic splitting, then refine on the local cloud.

    A drift or kick is a shear in phase space. Palindromic sequences of these
    shears have the required reversibility under momentum flip and unit volume.
    The observations can discriminate between such sequences without requiring
    zero probe residual. The small, separately supplied volume cloud resolves
    parameter differences that are hidden by perturbations in the broad probes.
    """
    family = manifest["transition_family"]
    if family["inference_policy"] != "infer_from_candidate_transition_evidence":
        raise ValueError(f"Unsupported transition family specification: {family}")
    steps, base_h = schedule["integration_steps"], schedule["step_size"]
    q, p = bundle["probe_states"], bundle["probe_momenta"]
    h = bundle["step_size_ladder"][:, None, None]
    obs_q, obs_p = bundle["proposal_states"][selected], bundle["proposal_momenta"][selected]
    reverse_noise = np.concatenate(((bundle["reverse_states"][selected] - q).ravel(),
                                    (bundle["reverse_momenta"][selected] + p).ravel()))
    rms = lambda a: np.sqrt(np.mean(a**2))
    noise = rms(reverse_noise)
    q_cloud, p_cloud = np.split(bundle["volume_input"], 2, axis=1)
    observed_cloud = bundle["volume_output"][selected]
    end = next(i for i, k in enumerate(bundle["candidate_ids"])
               if modes[k] == "terminal_imbalance")
    qb, pb = np.split(observed_cloud, 2, axis=1)
    qe, pe = np.split(bundle["volume_output"][end], 2, axis=1)
    dv = base_h * (pb @ target.inv_mass.T)
    tail_drift = np.sum((qb - qe) * dv) / np.sum(dv**2)
    removed_drift = max(rms(qb - qe - tail_drift * dv), rms(pb - pe)) < noise

    def splitting(n, first, free):
        # The n-1 outer coefficients are free. The central stages are
        # determined by unit total kick and unit total drift per step.
        c = np.zeros(2 * n + 1)
        c[:n-1], c[n+2:] = free, free[::-1]
        c[n] = 1 - c[n % 2::2].sum()
        c[n-1] = c[n+1] = (1 - c[(n-1) % 2::2].sum()) / 2
        other = "drift" if first == "kick" else "kick"
        return list(zip(([first, other] * n) + [first], c))

    def residual(stages, cloud):
        with np.errstate(over="ignore", invalid="ignore", under="ignore"):
            if cloud:
                qp, pp = integrate(target, q_cloud, p_cloud, base_h, steps, stages)
                diff = np.concatenate((qp, pp), axis=-1) - observed_cloud
            else:
                qp, pp = integrate(target, q, p, h, steps, stages)
                diff = np.concatenate((qp - obs_q, pp - obs_p), axis=-1)
        return np.clip(np.nan_to_num(diff.ravel(), nan=1e12), -1e12, 1e12)

    def fit(fun, seed):
        # Finite-difference Gauss-Newton with backtracking, using only NumPy.
        x = np.array(seed, dtype=float)
        r = fun(x)
        if not x.size:
            return x, float(rms(r))
        increments = 1e-5 * np.eye(x.size)
        for _ in range(28):
            jac = np.column_stack([(fun(x + dx) - fun(x - dx)) / 2e-5 for dx in increments])
            dx = np.linalg.lstsq(jac, r, rcond=1e-11)[0]
            current = rms(r)
            for halve in range(14):
                step = (0.5 ** halve) * dx
                trial = x - step
                if np.max(np.abs(trial)) > 3:
                    continue
                updated = fun(trial)
                if rms(updated) < current:
                    x, r = trial, updated
                    break
            else:
                break
            if np.linalg.norm(step) < 1e-11:
                break
        return x, float(rms(r))

    # Include both common leapfrog orderings and larger symmetric splittings.
    # The rough starts span different branches (including negative substeps).
    seeds = [(1, "kick", (), False), (1, "drift", (), False),
             (2, "kick", (-0.10,), False), (2, "drift", (0.60,), False),
             (3, "kick", (-0.02, 0.60), False), (3, "drift", (0.46, -0.54), False),
             (4, "kick", (-0.02, 0.60, 0.35), False),
             (4, "drift", (0.45, -0.43, 0.055), False),
             (4, "drift", (0.22, -0.05, 0.35), False)]
    if removed_drift:
        # Test whether the imbalance is explained by omitting the final drift.
        # Reversibility would imply the same coefficient for the initial drift.
        seeds.append((4, "drift", (-0.05, 0.35), True))

    trials = []
    for n, first, seed, anchored in seeds:
        def stages_of(x):
            return splitting(n, first, np.r_[tail_drift, x] if anchored else x)

        x, probe_rmse = fit(lambda xx: residual(stages_of(xx), cloud=False), seed)
        if probe_rmse > 2 * noise:
            continue
        x, cloud_rmse = fit(lambda xx: residual(stages_of(xx), cloud=True), x)
        stages = stages_of(x)
        probe_rmse = float(rms(residual(stages, cloud=False)))
        if probe_rmse <= 2 * noise:
            trials.append((cloud_rmse, len(seed), n, first, anchored, probe_rmse, stages))
    if not trials:
        raise RuntimeError("No reversible splitting matches the observed proposal noise scale")
    best_cloud = min(t[0] for t in trials)
    # If two calibrations agree to well below the observational scale, prefer
    # the one corroborated by the terminal-imbalance pair / fewer parameters.
    cloud_ties = [t for t in trials if t[0] <= best_cloud + 1e-5 * noise]
    cloud_rmse, _, n, first, anchored, probe_rmse, stages = min(
        cloud_ties, key=lambda t: (t[1], t[0]))
    details = dict(transition_family=family["name"], replay_family="palindromic_kick_drift_splitting",
                   stages_per_step=[dict(operation=op, coefficient=float(c)) for op, c in stages],
                   kick_drift_pairs=n, first_operation=first, terminal_drift_corroborated=anchored,
                   observed_reverse_coordinate_rmse=float(noise),
                   observed_forward_coordinate_rmse=probe_rmse, volume_cloud_rmse=cloud_rmse)
    return stages, details


def replay(target, stages, *, prefix, chains, count, audit_count, h, steps, warmup=0):
    q = np.load(DATA / f"{prefix}initial_latent_states.npy")
    momenta = np.load(DATA / f"{prefix}transition_momenta.npy")
    uniforms = np.load(DATA / f"{prefix}transition_uniforms.npy")
    assert q.shape == (chains, target.dim)
    assert momenta.shape == (chains, count, target.dim)
    assert uniforms.shape == (chains, count)
    assert 0 <= audit_count <= count and 0 <= warmup < count
    trace = dict(accepted_latent=np.empty((chains, audit_count, target.dim)),
                 proposal_latent=np.empty((chains, audit_count, target.dim)),
                 delta_h=np.empty((chains, audit_count)),
                 accept_prob=np.empty((chains, audit_count)),
                 accepted=np.empty((chains, audit_count), dtype=bool))
    kept = np.empty((chains, count - warmup, target.dim))
    errors, decisions = np.empty((chains, count)), np.empty((chains, count), dtype=bool)
    for t in range(count):
        p = momenta[:, t, :]
        e_initial = target.energy(q, p)
        # Keep pathological trajectories local to their own chain. Treat a
        # nonfinite proposal energy as an infinite error and reject it.
        with np.errstate(over="ignore", invalid="ignore", under="ignore"):
            proposed_q, proposed_p = integrate(target, q, p, h, steps, stages)
            error = target.energy(proposed_q, proposed_p) - e_initial
            error = np.where(np.isfinite(error), error, np.inf)
            prob = np.exp(-np.maximum(error, 0))
        accepted = uniforms[:, t] < prob
        q = np.where(accepted[:, None], proposed_q, q)
        errors[:, t] = error
        decisions[:, t] = accepted
        if t < audit_count:
            for field, value in zip(trace, (q, proposed_q, error, prob, accepted)):
                trace[field][:, t] = value
        if t >= warmup:
            kept[:, t - warmup] = q
    return kept, trace, q, errors, decisions


def write_csv(filename, columns, rows):
    with (RESULTS / filename).open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def write_json(filename, data):
    (RESULTS / filename).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def chain_summaries(target, samples, errors, decisions):
    v = samples[..., 0]
    radius2 = np.sum(samples[..., 1:]**2, axis=-1)
    z = np.concatenate((v[..., None] / target.sigma,
                        np.exp(-0.5 * v[..., None]) * samples[..., 1:]), axis=-1)
    z = z.reshape(-1, target.dim)
    abs_error = abs(errors)
    chain_rates = decisions.mean(axis=1)
    diagnostics = dict(mean_v=float(v.mean()), var_v=float(v.var(ddof=1)),
                       mean_radius2=float(radius2.mean()), split_rhat_v=split_rhat(v),
                       ess_v=ips_ess(v), split_rhat_radius2=split_rhat(radius2),
                       ess_radius2=ips_ess(radius2), overall_acceptance_rate=float(decisions.mean()),
                       chain_acceptance_rates=chain_rates.tolist(),
                       mean_abs_delta_h=float(abs_error.mean()),
                       p95_abs_delta_h=float(np.percentile(abs_error, 95)),
                       max_abs_delta_h=float(abs_error.max()),
                       latent_mean_abs_max=float(np.max(abs(z.mean(axis=0)))),
                       latent_var_abs_max=float(np.max(abs(z.var(axis=0, ddof=1) - 1))),
                       left_tail_prob_v_lt_minus5=float(np.mean(v < -5)),
                       right_tail_prob_v_gt_5=float(np.mean(v > 5)))
    energy = [dict(chain_id=i, acceptance_rate=chain_rates[i],
                   mean_abs_delta_h=row.mean(), p95_abs_delta_h=np.percentile(row, 95),
                   max_abs_delta_h=row.max()) for i, row in enumerate(abs_error)]
    with (DATA / "profile_bins.csv").open(newline="") as source:
        bins = list(csv.DictReader(source))
    profile = []
    for i, bin_row in enumerate(bins):
        left, right = float(bin_row["v_left"]), float(bin_row["v_right"])
        in_bin = (v >= left) & ((v <= right) if i == len(bins) - 1 else (v < right))
        count = int(np.count_nonzero(in_bin))
        inner_v = v[in_bin]
        profile.append(dict(bin_row, count=count, fraction=count / v.size,
                            mean_v=inner_v.mean() if count else float("nan"),
                            mean_radius2=radius2[in_bin].mean() if count else float("nan"),
                            expected_radius2=(target.dim - 1) * np.exp(inner_v).mean()
                            if count else float("nan")))
    return diagnostics, energy, profile


def plot_overview(target, samples, errors, profile):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    v = samples[..., 0]
    for i, trace in enumerate(v):
        axes[0, 0].plot(trace, label=f"Chain {i}", lw=0.7, alpha=0.8)
    axes[0, 0].set(xlabel="Kept transition", ylabel="$v$", title="Production traces")
    axes[0, 0].legend(ncol=2, frameon=False)
    axes[0, 1].hist(v.ravel(), bins=35, density=True, alpha=0.75, label="Kept draws")
    xs = np.linspace(min(v.min(), -3 * target.sigma), max(v.max(), 3 * target.sigma), 401)
    axes[0, 1].plot(xs, np.exp(-0.5 * (xs / target.sigma)**2) / (target.sigma * np.sqrt(2*np.pi)),
                    color="black", label="Target")
    axes[0, 1].set(xlabel="$v$", ylabel="Density", title="Funnel marginal")
    axes[0, 1].legend(frameon=False)
    populated = [row for row in profile if row["count"]]
    xs = [row["mean_v"] for row in populated]
    for key, label in [("mean_radius2", "Observed"), ("expected_radius2", "Conditional target")]:
        axes[1, 0].semilogy(xs, [row[key] for row in populated], "o-", label=label)
    axes[1, 0].set(xlabel="Bin mean of $v$", ylabel="Mean squared radius", title="Funnel profile")
    axes[1, 0].legend(frameon=False)
    for i, row in enumerate(errors):
        ordered = np.sort(np.abs(row[np.isfinite(row)]))
        tail = np.arange(len(ordered), 0, -1) / len(row)
        take = ordered > 0
        axes[1, 1].loglog(ordered[take], tail[take], label=f"Chain {i}")
    axes[1, 1].set(xlabel=r"$|\Delta H|$", ylabel="Fraction at or above", title="Production energy errors")
    axes[1, 1].legend(frameon=False)
    fig.savefig(RESULTS / "overview.png", dpi=150)
    plt.close(fig)


def main():
    manifest = json.loads((DATA / "target_manifest.json").read_text(encoding="utf-8"))
    schedule = json.loads((DATA / "transition_schedule.json").read_text(encoding="utf-8"))
    target = Funnel(manifest)
    assert schedule["dimension"] == target.dim
    assert schedule["total_transitions"] == schedule["warmup_transitions"] + schedule["kept_transitions"]
    # Load each NPZ array once; np.load lazily decodes NPZ members on indexing.
    with np.load(DATA / "candidate_transition_bundle.npz") as source:
        bundle = dict(source)
    with np.load(DATA / "candidate_chain_panel.npz") as source:
        panel = dict(source)
    rows, modes, selected = audit_candidates(target, manifest, schedule, bundle, panel)
    stages, inference = infer_transition(target, manifest, schedule, bundle, modes, selected)
    chosen = rows[selected]

    latent, audit, _, errors, decisions = replay(
        target, stages, prefix="", chains=schedule["n_chains"],
        count=schedule["total_transitions"], audit_count=schedule["audit_transitions"],
        h=schedule["step_size"], steps=schedule["integration_steps"],
        warmup=schedule["warmup_transitions"])
    _, holdout_audit, holdout_final, _, _ = replay(
        target, stages, prefix="holdout_", chains=schedule["holdout_chains"],
        count=schedule["holdout_transitions"], audit_count=schedule["holdout_audit_transitions"],
        h=schedule["holdout_step_size"], steps=schedule["holdout_integration_steps"])
    samples = target.centered(latent)
    diagnostics, energy, profile = chain_summaries(target, samples, errors, decisions)

    RESULTS.mkdir(exist_ok=True)
    write_csv("kernel_audit.csv", manifest["audit_columns"], rows)
    write_json("failure_modes.json", modes)
    write_json("selected_kernel.json", dict(candidate_id=chosen["candidate_id"],
                                           validity_score=chosen["validity_score"], **inference))
    np.save(RESULTS / "latent_samples.npy", latent)
    np.save(RESULTS / "samples.npy", samples)
    np.savez(RESULTS / "transition_audit.npz", **audit)
    np.savez(RESULTS / "holdout_transition_audit.npz", **holdout_audit)
    np.save(RESULTS / "holdout_terminal_states.npy", holdout_final)
    write_csv("energy_diagnostics.csv", tuple(energy[0]), energy)
    write_csv("funnel_profile.csv", ("bin_id", "v_left", "v_right", "count", "fraction", "mean_v",
                                    "mean_radius2", "expected_radius2"), profile)
    write_json("diagnostics.json", diagnostics)
    plot_overview(target, samples, errors, profile)
    print(f"Selected {chosen['candidate_id']}; wrote replay and diagnostics to {RESULTS}")


if __name__ == "__main__":
    main()
