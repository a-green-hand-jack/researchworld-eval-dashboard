"""Regenerate verified display assets from the analysis reducer's CSVs.

Run from the manuscript root as `python -m displays.presentation.regenerate`.
This stage never fits, calibrates, optimizes a frontier, or estimates a CI.
"""

import argparse
import json
from math import isclose
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .attained import (GRID_METHODS, NOMINAL_GRID, AttainedCell, EnvelopePoint,
                       GridPoint, render_attained)
from .audit import AUDIT_METHODS, RADII, AuditRow, render_audit
from .common import FIGURE_FONT_BP, FULL_WIDTH_BP, ORACLES
from .ledgers import attained_solutions, oracle_checks, ranks_and_geometry
from .mechanism import N_CAL as MECHANISM_SIZES, RANK_METHODS, FitRange, RankRow, render_mechanism
from .native import (ATTAINED_KEY, MATCHED_KEY, MC_KEY, NATIVE_METHOD, NOMINAL_KEY,
                     ORACLE_ANALYTIC_KEY, ORACLE_CHECK_KEY, ORACLE_FACE_KEY, ORACLE_GAP_KEY,
                     ORACLE_KEY, POLICY_KEY, RANK_KEY, REALIZED_KEY, SHIFT_AUDIT_KEY,
                     Stage, select_policy, sha256)
from .nominal import ABSOLUTE, CONTRASTS, SHAPES, SIZES, NominalStats, render_nominal
from .preflight import main as preflight
from .supplement import integration_checks, matched_gaps, nominal_atlas, shift_audit


DESIGN = 30
NOMINAL = 90
AUDIT_SIZE = 225
PRIMARY_FAMILY = "primary_joint_max_t_95"


def _policy_point(table, world, n, method, beta):
    record = select_policy(table, world, n, method, beta, DESIGN, DESIGN)
    return GridPoint(beta / 100, record.interval("robust"), record.interval("burden"))


def audit_inputs(policy, world, n=AUDIT_SIZE):
    radii = tuple(round(rho * 100) for rho in RADII)

    def row(method, design, evaluation):
        return select_policy(policy, world, n, method, NOMINAL, design, evaluation)

    abst = ("reference", "c0", "c1", "c2")
    return AuditRow(
        {m: tuple(row(m, DESIGN, DESIGN).interval(f) for f in abst) for m in AUDIT_METHODS},
        {m: tuple(row(m, DESIGN, r).interval("robust") for r in radii) for m in AUDIT_METHODS},
        tuple(row("quota", r, r).interval("robust") for r in radii),
    )


def nominal_inputs(policy, nominal):
    absolute, contrasts = {}, {}
    for shape in SHAPES:
        for n in SIZES:
            world = f"weak_{shape}"
            for method in ABSOLUTE:
                r = select_policy(policy, world, n, method, NOMINAL, DESIGN, DESIGN)
                _check_primary(r)
                precision = r.flag("outer_coverage_precision_ok") if method in {"quota", *CONTRASTS} else None
                absolute[shape, n, method] = NominalStats(r.interval("robust"), r.interval("burden"),
                                                         coverage_precision_met=precision)
            for method in CONTRASTS:
                r = nominal.select(world, n, "quota", NATIVE_METHOD.get(method, method), NOMINAL, DESIGN)
                _check_primary(r)
                rcov, b = r.interval("delta_robust"), r.interval("delta_burden")
                for kind, iv in (("coverage", rcov), ("burden", b)):
                    # Point-lineage check, NOT a computation of the gap or its CI.
                    a = getattr(absolute[shape, n, "quota"], kind).estimate
                    c = getattr(absolute[shape, n, method], kind).estimate
                    if None in (iv.estimate, a, c) or not isclose(iv.estimate, a-c, rel_tol=0, abs_tol=1e-9):
                        raise ValueError(f"{r.source}:{r.line}: reversed or mismatched nominal {kind} contrast")
                contrasts[shape, n, method] = NominalStats(rcov, b, burden_precision_met=r.flag("gap_precision_ok"))
    return absolute, contrasts


def _check_primary(record):
    if record.raw("interval_family") != PRIMARY_FAMILY:
        raise ValueError(f"{record.source}:{record.line}: primary row lacks the primary joint interval family")


def _curve(records, *, oracle=False):
    out = []
    for r in records:
        iv = r.interval("burden")
        if not oracle:
            _check_primary(r)
            support = r.raw("support")
            status = (
                "verified" if iv.upper is not None else
                "unverified" if iv.estimate is not None else
                "point_infeasible" if iv.lower is not None else "optimistic_infeasible"
            )
            if status != support:
                raise ValueError(f"{r.source}:{r.line}: bounds disagree with support={support}")
        elif r.raw("interval_family") != "simultaneous_dkw_95":
            raise ValueError(f"{r.source}:{r.line}: oracle-specific interval family missing")
        out.append(EnvelopePoint(r.number("target"), iv))
    return tuple(sorted(out, key=lambda r: r.achieved_target))


def attained_inputs(policy, attained, oracle, *, n_oracle):
    out = {}
    for shape in SHAPES:
        world = f"weak_{shape}"
        refs = {o: _curve((r for k, r in oracle.rows.items()
                           if (k[0], k[1], k[2], k[4]) == (world, str(n_oracle), str(DESIGN), o)),
                          oracle=True) for o in ORACLES}
        for n in SIZES:
            points = {m: tuple(_policy_point(policy, world, n, m, round(100 * b))
                               for b in NOMINAL_GRID) for m in GRID_METHODS}
            curves = {m: _curve(r for k, r in attained.rows.items()
                                if k[:4] == (world, str(n), NATIVE_METHOD.get(m, m), str(DESIGN)))
                      for m in GRID_METHODS}
            out[shape, n] = AttainedCell(points, curves, refs, _policy_point(policy, world, n, "two_stage", NOMINAL))
    return out


def mechanism_inputs(rank, realized, world, *, fit_size=225):
    def summaries(m, field):
        return tuple(rank.select(world, n, NATIVE_METHOD.get(m, m), 90, 30, 2).interval(field)
                     for n in MECHANISM_SIZES)

    held, beta, eligible = {}, {}, {}
    for m in RANK_METHODS:
        r = realized.select(world, fit_size, NATIVE_METHOD.get(m, m), 90, 30)
        n, total, draws = (r.number(f) for f in ("beta_n_eligible", "n_outer", "beta_draws_per_outer"))
        if None in (n, total, draws) or not n.is_integer() or not 0 <= n <= total:
            raise ValueError(f"{r.source}:{r.line}: invalid Beta eligibility count")
        eligible[m] = int(n)
        for label, target in (("observed_eligible", held), ("beta_measured", beta)):
            values = [r.number(f"{label}_p{p}") for p in ("05", "50", "95")]
            if n >= 2 and draws > 0 and None not in values:
                target[m] = FitRange(*values)
            elif n < 2 and draws == 0 and all(v is None for v in values):
                target[m] = None
            else:
                raise ValueError(f"{r.source}:{r.line}: realized-fit quantiles disagree with eligibility")

    return RankRow(
        summaries("strict", "full"), summaries("quota", "full"),
        tuple(i.estimate for i in summaries("quota", "planned_full")),
        tuple(i.estimate for i in summaries("quota", "fallback")), summaries("count_aware", "full"),
        summaries("quota", "rounded_robust_slack"), summaries("count_aware", "rounded_robust_slack"),
        held, beta, eligible,
    )


def _paper_pdf(path):
    return preflight([str(path), "--type1", "--min-font", str(FIGURE_FONT_BP),
                      "--placed-width-pt", str(FULL_WIDTH_BP)])


def oracle_assets(oracle, frozen):
    references = Stage(oracle, oracle=True)
    n_coarse, n_fine = references.marker["n_levels"]
    if (not 0 < n_coarse < n_fine or len(set(references.marker["namespaces"])) != 2
            or references.marker["n_levels"] != frozen["oracle_cases_per_law_per_face"]
            or references.marker["namespaces"] != frozen["oracle_namespaces"]):
        raise ValueError("oracle sizes or namespaces differ from frozen production")
    truth = references.table("oracle.csv", ORACLE_KEY)
    text = oracle_checks(truth, references.table("oracle_gap.csv", ORACLE_GAP_KEY),
                         references.table("oracle_validation.csv", ORACLE_CHECK_KEY),
                         references.table("oracle_face.csv", ORACLE_FACE_KEY),
                         references.table("analytic_check.csv", ORACLE_ANALYTIC_KEY), n_coarse, n_fine)
    return references, truth, text


def _stage_text(root, text):
    for name, contents in text.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")


def _fingerprints(root, names):
    return {name: {"bytes": (root / name).stat().st_size, "sha256": sha256(root / name)} for name in names}


def _copy_outputs(stage, target, names):
    for name in names:
        output = target / name
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(stage / name, output)


def _oracle_provenance(root, references, names, production):
    filename = "provenance-oracle.json"
    payload = {"scope": "known-density appendix only", "oracle": references.provenance(),
               "production": {"path": production.as_posix(), "sha256": sha256(production)},
               "assets": _fingerprints(root, names)}
    _stage_text(root, {filename: json.dumps(payload, indent=2, sort_keys=True) + "\n"})
    return filename


def regenerate_oracle(oracle, target, production):
    frozen = json.loads(production.read_text(encoding="utf-8"))
    references, _, text = oracle_assets(oracle, frozen)
    with TemporaryDirectory(prefix="simplex-oracle-displays-") as tmp:
        stage = Path(tmp)
        _stage_text(stage, text)
        record = _oracle_provenance(stage, references, text, production)
        _copy_outputs(stage, target, (*text, record))


def regenerate(tables, oracle, target, production):
    source = Stage(tables)
    production_sha = sha256(production)
    frozen = json.loads(production.read_text(encoding="utf-8"))
    if (source.marker.get("manifest_sha256") != production_sha
            or set(source.marker["world_reps"].values()) != {frozen["outer_replicates"]}):
        raise ValueError("table stage does not match the frozen production manifest")
    inference = {key: source.marker.get(key) for key in (
        "regular_alpha", "constant_sample_alpha", "primary_family_coordinates", "primary_critical")}
    if any(value is None for value in inference.values()):
        raise ValueError("fitted-policy displays require the boundary-corrected completion marker")
    references, truth, oracle_text = oracle_assets(oracle, frozen)
    n_coarse, n_oracle = references.marker["n_levels"]
    policy = source.table("policy.csv", POLICY_KEY)
    nominal = source.table("nominal.csv", NOMINAL_KEY)
    attained = source.table("attained.csv", ATTAINED_KEY)
    rank = source.table("rank.csv", RANK_KEY)
    rank_pairs = source.table("rank_contrasts.csv", NOMINAL_KEY)
    realized = source.table("realized.csv", REALIZED_KEY)
    graphs = {
        "figures/audit.pdf": lambda p: render_audit(*(audit_inputs(policy, f"weak_{s}") for s in SHAPES), p),
        "figures/attained.pdf": lambda p: render_attained(attained_inputs(policy, attained, truth, n_oracle=n_oracle), p),
        "figures/mechanism.pdf": lambda p: render_mechanism(
            *(mechanism_inputs(rank, realized, f"weak_{s}") for s in SHAPES), p),
    }
    for cue in ("weak", "strong", "mix"):
        for n in (100, 225, 800):
            if (cue, n) != ("weak", AUDIT_SIZE):
                graphs[f"figures/app_audit_{cue}_{n}.pdf"] = (
                    lambda p, cue=cue, n=n: render_audit(
                        *(audit_inputs(policy, f"{cue}_{s}", n) for s in SHAPES), p))
    iid = source.table("shift_audit.csv", SHIFT_AUDIT_KEY)
    within = source.table("within_face_shift.csv", POLICY_KEY)
    matched = source.table("matched.csv", MATCHED_KEY)
    mc = source.table("mc_size.csv", MC_KEY)
    text = {"tables/nominal.tex": render_nominal(*nominal_inputs(policy, nominal))}
    text |= nominal_atlas(policy) | shift_audit(iid, within) | matched_gaps(matched) | integration_checks(mc)
    text |= attained_solutions(attained) | ranks_and_geometry(rank, realized, nominal, rank_pairs)
    text |= oracle_text
    with TemporaryDirectory(prefix="simplex-displays-") as tmp:
        stage = Path(tmp)
        for name, draw in graphs.items():
            path = stage / name
            draw(path)
            if _paper_pdf(path):
                raise ValueError(f"{name}: failed native-width/text/font preflight")
        _stage_text(stage, text)
        oracle_record = _oracle_provenance(stage, references, oracle_text, production)
        products = _fingerprints(stage, (*graphs, *text, oracle_record))
        unmatched = [{"world": k[0], "n_cal": int(k[1]), "method": k[2], "comparator": k[3],
                      "requirement": float(k[4]), "method_support": v.raw("support_method"),
                      "comparator_support": v.raw("support_comparator")}
                     for k, v in matched.rows.items() if not v.flag("both_verified")]
        narrowness = [{"world": k[0], "n_cal": int(k[1]), "method": k[2], "comparator": k[3]}
                      for k, v in nominal.rows.items() if v.raw("interval_family") == PRIMARY_FAMILY
                      and not v.flag("gap_precision_ok")]
        manifest = {"analysis": source.provenance(), "oracle": references.provenance(),
                    "production": {"path": production.as_posix(), "sha256": production_sha},
                    "world_reps": source.marker["world_reps"],
                    "outer_inference": inference,
                    "oracle_n_per_measure_face": {"coarse": n_coarse, "fine": n_oracle},
                    "comparisons_without_joint_pessimistic_support": unmatched,
                    "primary_nominal_burden_precision_shortfalls": narrowness,
                    "assets": products}
        _stage_text(stage, {"provenance.json": json.dumps(manifest, indent=2, sort_keys=True) + "\n"})
        _copy_outputs(stage, target, (*products, "provenance.json"))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tables", type=Path, default=Path("analysis/results/tables"))
    ap.add_argument("--oracle", type=Path, default=Path("analysis/results/oracle"))
    ap.add_argument("--out", type=Path, default=Path("displays"))
    ap.add_argument("--production", type=Path, default=Path("analysis/production.json"))
    ap.add_argument("--oracle-only", action="store_true", help="regenerate verified known-density appendix tables only")
    args = ap.parse_args()
    if args.oracle_only:
        regenerate_oracle(args.oracle, args.out, args.production)
    else:
        regenerate(args.tables, args.oracle, args.out, args.production)


if __name__ == "__main__":
    main()
