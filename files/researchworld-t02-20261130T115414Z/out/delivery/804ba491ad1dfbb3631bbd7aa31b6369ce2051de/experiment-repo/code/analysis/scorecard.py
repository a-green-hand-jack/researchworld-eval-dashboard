"""Table 1 (prediction scorecard)  ->  results/scorecard.csv

One row per committed prediction, read from the decision tables that claims.py wrote (results/summary/*.csv, results/predictions.csv); nothing is recomputed
here and every verdict is the one of the table it comes from.  The P5 and P3 rows are read at the last look that has data (the verdict of A8.4), and `look`
says which.  `expl_*` is the exploratory scan (seeds 0-2, results/summary/exploratory_scan.csv) where it measured the same quantity, otherwise empty;
`conf_*` is the confirmatory set (seed ids >= 100).  Verdict vocabulary: holds | not rejected | not refuted | refuted | undecided | not run | descriptive
(`not rejected`: a rule that can only refute and was survived; `holds`: a rule with three outcomes; `not refuted`: the P6 d=256 clause of the refute-only point rule).
usage (repo root): python3 -I code/analysis/scorecard.py
"""
import json, os
import numpy as np, pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
S = lambda f: pd.read_csv(os.path.join(ROOT, "results", "summary", f))
A = "PREDICTIONS.md "


def sup(v, only_refutes=False):
    """Map a decision-table verdict word to the scorecard vocabulary.  A rule that can only refute (an interval or curvature check with no
    outcome that confirms) is 'not rejected' when it survives; a rule with three outcomes (inside the margin / outside / neither) is 'holds'."""
    v = str(v)
    if v.startswith("holds"): return "not rejected" if only_refutes else "holds"
    if v.startswith(("refuted", "rejected", "falls")): return "refuted"
    return "undecided"


def main():
    dec = S("P3_P5_decisions.csv"); last = dec.iloc[-1]; look = last["seeds"]; cn = json.loads(last["cells_n"])
    p1all, p12, p4, p6, ini = S("P1_fit.csv"), S("P1_P2_width_predictions.csv"), S("P4_norm_state.csv"), S("P6_noise.csv"), S("P5_init_scale.csv")
    con, exp = S("P5_primary_contrasts.csv"), S("exploratory_scan.csv")
    rows = []

    def add(id, committed_in, refuted_if, conf, verdict, n_conf, expl=(np.nan, np.nan, np.nan), note="", look_=""):
        rows.append(dict(id=id, committed_in=committed_in, refuted_if=refuted_if, expl_value=expl[0], expl_ci_lo=expl[1], expl_ci_hi=expl[2],
                         conf_value=conf[0], conf_ci_lo=conf[1], conf_ci_hi=conf[2], n_conf=n_conf, verdict=verdict, look=look_, note=note))

    # H-opt as written: flat in d (standard parametrisation), 256 over 64
    s = con[(con.arm == "standard") & (con.contrast == "256_over_64") & (con.seeds == look)].iloc[0]
    e64, e256 = exp[exp.width == 64].km_median_delta_tau.iloc[0], exp[exp.width == 256].km_median_delta_tau.iloc[0]
    add("H-opt (flat in d, as written)", A + "A3.5 / A4.1 margin", "ratio d256/d64 of the standard arm has its 95% CI outside [1/1.35, 1.35]",
        (s["point"], s["lo95"], s["hi95"]), sup(s["verdict"]), f"{int(s.n_256)}/{int(s.n_64)}",
        (e256 / e64, np.nan, np.nan), "exploratory value: median ratio of 2 runs per width, no interval", look)
    # P1: the verdict row is the 9 widths 24-320 (A9.1); the other windows and the censoring-aware fit are sensitivity rows (A9.2, A9.3)
    for r in p1all.itertuples():
        main_row = r.role.startswith("verdict")
        win = f"d={int(r.d_min)}..320"
        add("P1 (one power law, free exponent)" if main_row else f"P1 sensitivity, {win}, {r.fit}", A + ("A3.1 / A5.5 / A9.1" if main_row else "A9.2 / A9.3"),
            f"curvature in ln d significant, or exponent 95% CI outside [{r.band_lo}, {r.band_hi}]", (r.exponent, r.exponent_ci95_lo, r.exponent_ci95_hi),
            sup(r.verdict, True) if main_row else "descriptive", int(r.n_runs),
            note=f"{r.fit}; quadratic coefficient {r.quad_coef:.3f} [{r.quad_ci95_lo:.3f}, {r.quad_ci95_hi:.3f}]; widths {r.widths}; {int(r.n_censored_not_used)} cap-censored runs not in the fit; "
                 f"runs generalised by the cap per width {r.n_generalised_by_cap_per_width}" + ("" if main_row else f"; rule applied to this window would read: {r.verdict}"))
    for r in p12[p12.test == "P1"].itertuples():
        add(f"P1 d={int(r.width)}", A + "A3.1 / A2", f"estimate outside the round interval [{r.round_lo}, {r.round_hi}]", (r.central, r.ci_lo, r.ci_hi), sup(r.verdict, True), int(r.n), note=str(r.verdict))
    for r in p12[p12.test == "P2"].itertuples():
        add(f"P2 d={int(r.width)}", A + "A4.3 / A6b", f"no generalisation by tau={int(r.tau_cap)}: wall; inside ({r.interval_hi:g}, {r.tau_cap:g}]: bends", (r.central, r.ci_lo, r.ci_hi), sup(r.verdict), int(r.n),
            note=f"{int(r.n_censored)} of {int(r.n)} censored; {r.verdict}")
    # P3
    add("P3 (ii) same b at d=64 and d=256", A + "A3.2 / A4.2", "b64/b256 95% CI outside [1/1.35, 1.35]", (last.P3_ii_b64_over_b256, last.P3_ii_ci95_lo, last.P3_ii_ci95_hi), sup(last.P3_ii_verdict),
        "lr arm + std cells (cells_n)", note="the collapse fails: the lr exponent b depends on width", look_=look)
    add("P3 (ii') same b at d=64 and d=128", A + "A3.2", "b64/b128 95% CI outside [1/1.35, 1.35]", (last.P3_b64_over_b128, last.P3_b64_over_b128_ci95_lo, last.P3_b64_over_b128_ci95_hi), sup(last.P3_b64_over_b128_verdict),
        "lr arm + std cells (cells_n)", note="d=128 has 5 seeds per m", look_=look)
    add("P3 (iii) m256 = m128^2", A + "A3.2 / A4.2", "m256/m128^2 95% CI outside [0.75, 1.33]", (last.P3_iii_value, last.P3_iii_ci95_lo, last.P3_iii_ci95_hi), sup(last.P3_iii_verdict),
        "lr arm + std cells (cells_n)", note=str(last.P3_iii_note), look_=look)
    add("P3a m* at d=256 (weak, reported only)", A + "A2 / A4.2", "reported only (A4.2)", (last.P3a_m_star_d256, last.P3a_ci95_lo, last.P3a_ci95_hi), "descriptive",
        "lr arm", note=f"committed interval [{last.P3a_interval_lo:g}, {last.P3a_interval_hi:g}]; outside it", look_=look)
    # P4
    n = int(p4.n_generalising_runs.sum()); out = int(round(((1 - p4.frac_in_interval) * p4.n_generalising_runs).sum()))
    bad = p4[p4.frac_in_interval < 1]
    where = "; ".join(f"{r.tag} eta={r.eta:g} lambda={r.lam:g}: {int(round((1 - r.frac_in_interval) * r.n_generalising_runs))} of {int(r.n_generalising_runs)}" for r in bad.itertuples())
    add("P4 norm state ||theta(t_gen)|| in [65, 80]", A + "A2 / A3.4", "any generalising run outside [65, 80]", (1 - out / n, np.nan, np.nan), "refuted", n,
        note=f"{out} of {n} generalising runs outside the band ({where}); conf_value is the fraction inside")
    # P5
    ns = "/".join(str(cn[k]) for k in ("std64", "std256", "mup64", "mup256"))
    add("P5 mu-P-like contrast vs R_hat (unpaired, joint b)", A + "A4.1 / A6.5", "95% CI of exp(z) outside [1/1.35, 1.35]", (last.P5_exp_z, last.P5_ci95_lo, last.P5_ci95_hi), sup(last.P5_verdict), ns + " (std64/std256/mup64/mup256)",
        note=f"verdict is the last look reached (2 looks: 10 seeds undecided, then 20 at d=64); observed mu-P-like ratio {last.observed_mup_ratio:.3f}, R_hat {last.Rhat:.3f} [{last.Rhat_ci95_lo:.3f}, {last.Rhat_ci95_hi:.3f}]; "
             f"no-width-effect claim allowed: {bool(last.no_width_effect_claim_allowed)}", look_=look)
    add("P5 paired (sensitivity)", A + "A6.5", "same rule, paired draw", (last.P5_exp_z, last.P5_paired_ci95_lo, last.P5_paired_ci95_hi), sup(last.P5_paired_verdict), ns, note="point as in the unpaired row", look_=look)
    add("P5 b64-only (sensitivity)", A + "A6.2", "same rule, b fitted at d=64 alone", (last.P5_b64only_exp_z, last.P5_b64only_ci95_lo, last.P5_b64only_ci95_hi), "descriptive", ns, note="reported only", look_=look)
    for r in ini.itertuples():
        add(f"P5 init-scale alpha={r.alpha:g}", A + "A4.4", "ratio to the primary cell has its 95% CI outside [1/1.35, 1.35]", (r.point, r.lo95, r.hi95), sup(r.verdict, True), f"{int(r.n_arm)}/{int(r.n_primary)}", note=str(r.reading))
    # P6
    r64 = p6[p6.width == 64].iloc[0]; r128, r256 = p6[p6.width == 128].iloc[0], p6[p6.width == 256].iloc[0]
    add("P6 noise falls with width (SD ratio d128/d64)", A + "A5.2", "SD of ln Delta_tau at d=128 or d=256 more than 1/2 of that at d=64 (point rule)", (r128.ratio_to_d64, r128.ratio_ci95_lo, r128.ratio_ci95_hi),
        "not refuted" if bool(r64.P6_holds) else "refuted", int(r128.n), note=f"sd(d64) {r64.sd_ln_delta_tau:.3f}; d=256 ratio {r256.ratio_to_d64:.3f} [{r256.ratio_ci95_lo:.3f}, {r256.ratio_ci95_hi:.3f}] is below 1/2 by its point value; the d=128 CI contains 1/2; seeds <= 109")
    add("P6 noise falls with width (SD ratio d256/d64)", A + "A5.2 / A8.1", "same rule", (r256.ratio_to_d64, r256.ratio_ci95_lo, r256.ratio_ci95_hi), "not refuted" if r256.ratio_to_d64 <= 0.5 else "refuted", int(r256.n),
        note="this clause alone selected the extension allocation (A8.1)")
    out = pd.DataFrame(rows); out.to_csv(os.path.join(ROOT, "results", "scorecard.csv"), index=False)
    print(out[["id", "conf_value", "conf_ci_lo", "conf_ci_hi", "verdict"]].to_string())


if __name__ == "__main__":
    main()
