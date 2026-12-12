"""Native appendix fragments for attained solutions, oracle checks, and ranks."""

from .common import Interval, format_interval, format_pct
from .native import NATIVE_METHOD, WORLDS
from .nominal import SHAPES, SIZES
from .supplement import FULL_METHODS, _fmt, fragment


WORLDS_LABEL = dict(zip(WORLDS, ("Weak, diffuse", "Weak, concentrated",
                                "Strong, diffuse", "Strong, concentrated",
                                "Mixture, diffuse", "Mixture, concentrated"), strict=True))
ORACLE_LABEL = {"free_face": "Free-face", "shared_threshold": "Shared cutoff"}
REQUIREMENTS = (0.90, 0.92)
METHODS_RANKED = ("strict", "quota", "count_aware")


def _slack(record, field):
    iv = record.interval(field)
    # Align marked floating-point slack at zero with the reducer's 1e-9
    # feasibility/equality tolerance. No inference or flags change here.
    clean = lambda v: 0 if v is not None and abs(v) <= 1e-9 else v
    return format_interval(Interval(*(clean(v) for v in (iv.estimate, iv.lower, iv.upper))),
                           signed=True, tex=True)


def attained_solutions(attained):
    out = {}
    for shape in SHAPES:
        world = "weak_" + shape
        for requirement in REQUIREMENTS:
            groups = []
            for n in SIZES:
                rows = []
                for m in ("quota", "strict", "raw_union", "offset_union"):
                    r = attained.select(world, n, NATIVE_METHOD.get(m, m), 30, requirement)
                    cells = []
                    for phase in ("point", "pessimistic"):
                        cells.extend((*_fmt(r, f"{phase}_robust"), _slack(r, f"{phase}_slack")))
                    rows.append((FULL_METHODS[m], *cells))
                groups.append((f"{n} calibration cases", rows))
            out[f"tables/app_solutions_{world}_{round(100*requirement)}.tex"] = fragment(
                ("Policy", "Point coverage (\\%)", "Slack (pp)", "Conservative cov. (\\%)", "Slack (pp)"), groups)
    return out


def _yn(record, flag):
    value = record.flag(flag)
    if value is None:
        return r"\textemdash{}"
    return "Yes" if value else "No"


def oracle_checks(best, gap, check, face, analytic, n_coarse, n_fine):
    out = {}
    groups = []
    for r in REQUIREMENTS:
        rows = []
        for world, label in WORLDS_LABEL.items():
            a = gap.select(world, n_coarse, 30, r)
            b = gap.select(world, n_fine, 30, r)
            rows.append((label, *_fmt(a, "gap", digits=2), *_fmt(b, "gap", digits=2),
                         format_pct(b.number("width"), tex=True, digits=2),
                         _yn(b, "sign_resolved"), "Yes" if b.number("gap_lo") > .02 else "No",
                         _yn(b, "width_goal_met")))
        groups.append((f"{r:.0%} requirement".replace("%", r"\%"), rows))
    out["tables/app_oracle_gap.tex"] = fragment(("World", "Coarse gap (pp)", "Fine gap (pp)",
                                                  "Fine width (pp)", "Sign resolved", "Lower $>$ 2 pp", "Width goal"), groups)

    for world in WORLDS:
        groups = []
        for r in REQUIREMENTS:
            rows = []
            for kind, label in ORACLE_LABEL.items():
                s = best.select(world, n_fine, 30, r, kind)
                for code, alias in (("point", "coarse point"), ("pessimistic", "coarse conservative")):
                    v = check.select(world, 30, r, kind, code)
                    rows.append((f"{label}, {alias}", *_fmt(v, "fine_check_robust"),
                                 _slack(v, "fine_check_slack"), *_fmt(v, "fine_check_burden"),
                                 _yn(v, "fine_check_feasible")))
                rows.append((f"{label}, fine conservative", *_fmt(s, "pessimistic_robust"),
                             _slack(s, "pessimistic_slack"), format_pct(s.number("pessimistic_burden"), tex=True),
                             "Yes" if s.number("pessimistic_robust_lo") >= r - 1e-10 else "No"))
            groups.append((f"{r:.0%} requirement".replace("%", r"\%"), rows))
        out[f"tables/app_oracle_validation_{world}.tex"] = fragment(
            ("Geometry and rule", "Coverage (\\%)", "Slack (pp)", "Burden (\\%)", "Band feasible"), groups)

    groups = []
    for r in REQUIREMENTS:
        rows = [(label, *(format_pct(check.select(world, 30, r, o, "point").number("fine_minus_coarse_optimum"),
                                     signed=True, tex=True, digits=2) for o in ORACLE_LABEL))
                for world, label in WORLDS_LABEL.items()]
        groups.append((f"{r:.0%} requirement".replace("%", r"\%"), rows))
    out["tables/app_oracle_refinement.tex"] = fragment(("World", "Free-face gap (pp)", "Shared cutoff gap (pp)"), groups)

    groups = []
    for r in REQUIREMENTS:
        rows = [(label, *(_fmt(face.select(world, n_fine, g, r), "fraction", digits=2)[0]
                          for g in range(3))) for world, label in WORLDS_LABEL.items()]
        groups.append((f"{r:.0%} single-face coverage".replace("%", r"\%"), rows))
    out["tables/app_oracle_faces.tex"] = fragment(("World", "Face 1 (\\%)", "Face 2 (\\%)", "Rare (\\%)"), groups)

    rows = []
    for rho in (0, 10, 30, 60, 100):
        s = analytic.select(rho, .9)
        rows.append((str(rho), *(format_pct(s.number(k), tex=True, digits=3)
                                for k in ("analytic_a0", "analytic_a1", "analytic_burden", "lp_burden"))))
    out["tables/app_oracle_analytic.tex"] = fragment(
        ("Radius (\\%)", "Face 1 quota (\\%)", "Face 2 quota (\\%)", "Exact burden (\\%)", "LP burden (\\%)"),
        [("", rows)])
    return out


def ranks_and_geometry(rank, realized, nominal, rank_pairs):
    out = {}
    for world in WORLDS:
        groups = []
        eligible_distributions = []
        full_distributions = []
        contrasts = []
        decompositions = []
        pair_rows = []
        for n in (100, 225, 800):
            rows, fit_rows, paired_rows, full_rows = [], [], [], []
            for m in METHODS_RANKED:
                stem = NATIVE_METHOD.get(m, m)
                d = rank.select(world, n, stem, 90, 30, 2)
                counts = "{0:g} [{1:g}, {2:g}]".format(*(d.number(f"n_matches_{p}")
                                                        for p in ("median", "p10", "p90")))
                rows.append((FULL_METHODS[m], counts, *_fmt(d, "full", "face_burden", "rounded_robust_slack")))
                full_rows.append((FULL_METHODS[m], *_fmt(d, "full", "planned_full", "fallback")))
                q = realized.select(world, n, stem, 90, 30)
                count = f"{q.number('beta_n_eligible'):,.0f}/{q.number('n_outer'):,.0f}"
                fit_rows.append((FULL_METHODS[m], count, *_fmt(q, "realized_eligible_mean", "beta_measured_mean"),
                                 *_fmt(q, "observed_minus_beta_measured_mean", signed=True, digits=2)))
            for m, c in (("weighted_offset", "weighted_raw"), ("rank_lattice", "quota"),
                         ("rank_lattice", "weighted_offset")):
                d = nominal.select(world, n, m, c, 90, 30)
                words = {"weighted_offset": "Offset union", "weighted_raw": "Raw union",
                         "rank_lattice": "Lattice", "quota": "Quota"}
                paired_rows.append((f"{words[m]} $-$ {words[c]}",
                                    *_fmt(d, "delta_burden", "delta_robust", signed=True)))
            all_fits = []
            for m, label in FULL_METHODS.items():
                q = realized.select(world, n, NATIVE_METHOD.get(m, m), 90, 30)
                all_fits.append((label, f"{q.number('n_outer'):,.0f}", *_fmt(q, "realized_mean"),
                                 *(format_pct(q.number(f"observed_p{p}"), tex=True) for p in ("05", "50", "95"))))
            q = rank_pairs.select(world, n, "rank_lattice", "quota", 90, 30)
            discordance = f"{q.number('full_gained2'):,.0f}/{q.number('full_removed2'):,.0f}"
            pair_rows.append((str(n), *_fmt(q, "delta_v2", "delta_rounded_robust_slack", "delta_full2", signed=True),
                              discordance))
            group = f"{n} calibration cases"
            groups.append((group, rows))
            eligible_distributions.append((group, fit_rows))
            full_distributions.append((group, all_fits))
            contrasts.append((group, paired_rows))
            decompositions.append((group, full_rows))
        out[f"tables/app_rank_full_{world}.tex"] = fragment(("Policy", "Rare full (\\%)", "Planned (\\%)",
                                                              "Fallback (\\%)"), decompositions)
        out[f"tables/app_rank_{world}.tex"] = fragment(("Policy", "Rare matches", "Rare full (\\%)",
                                                         "Rare volume (\\%)", "Rounded slack (pp)"), groups)
        out[f"tables/app_realized_{world}.tex"] = fragment(("Policy", "Eligible/total", "Held-out (\\%)",
                                                             "Beta + noise (\\%)", "Gap (pp)"), eligible_distributions)
        out[f"tables/app_realized_full_{world}.tex"] = fragment(("Policy", "All fits", "Mean (\\%)", "P05 (\\%)",
                                                                  "Median (\\%)", "P95 (\\%)"), full_distributions)
        out[f"tables/app_rank_pairs_{world}.tex"] = fragment(("Calibration cases", "Rare volume (pp)",
                                                               "Rounded slack (pp)", "Rare full (pp)", "Gain/loss"),
                                                              [("Count-aware minus quota", pair_rows)])
        out[f"tables/app_ablation_{world}.tex"] = fragment(("Comparison", "Burden gap (pp)",
                                                             "Coverage gap (pp)"), contrasts)
    return out
