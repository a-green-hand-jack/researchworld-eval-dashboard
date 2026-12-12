"""Evidence adapter engineering tests (not results of the leaderboard study)."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scipy.stats import beta

from project_results import Snapshot, check_bootstrap, check_nominal, check_uniform, coverage_record, normalize_radius, normalize_uniform, sha
from render_supplement import nominal_label, target_cell, uniform_cells


class ProjectionTests(unittest.TestCase):
    def snapshot(self, path, stage):
        files = {
            "planned.json": {"experiment": {"stage": stage}},
            "headline.json": {"geometry_fixture": True},
        }
        for name, value in files.items():
            (path/name).write_text(json.dumps(value), encoding="utf-8")
        (path/"inventory.json").write_text(json.dumps({"verified_files": {f: sha((path/f).read_bytes()) for f in files},
                                                      "exact_science_paths": list(files)}), encoding="utf-8")

    def test_refuses_dev_and_modified_source(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.snapshot(folder, "development")
            with self.assertRaisesRegex(ValueError, "development outputs"):
                Snapshot(folder)
            self.snapshot(folder, "production")
            snap = Snapshot(folder)
            self.assertTrue(snap.json("headline.json")["geometry_fixture"])
            (folder/"headline.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                snap.json("headline.json")

    def test_radius_distinguishes_open_and_undefined(self):
        row = normalize_radius(dict(L=4, U=None, U_unbounded=True, status="open"), "fixture/radius")
        self.assertEqual((row["lower"], row["upper"], row["status"]), (4, None, "defined"))
        row = normalize_radius(dict(L=None, U=None, U_unbounded=False, status="baseline_ambiguous"), "fixture/radius")
        self.assertEqual(row["status"], "baseline_ambiguous")
        with self.assertRaisesRegex(ValueError, "undefined radius must not be marked unbounded"):
            normalize_radius(dict(L=None, U=None, U_unbounded=True, status="baseline_ambiguous"), "fixture/radius")

    def test_nominal_count_collisions_and_target_scope(self):
        labels = ["one_edit", "1/1000"]
        check_nominal(labels, 1481, 1, "fixture/cap")
        self.assertEqual([nominal_label(k) for k in labels], ["1 edit", "0.1%"])
        with self.assertRaisesRegex(ValueError, "nominal settings"):
            check_nominal(labels, 1481, 2, "fixture/cap")
        s = dict(status="unresolved", strict_lead=False, exact_tie=True, source_key="fixture/target")
        self.assertEqual(target_cell(s).value, "Open; exact tie")

    def test_uniform_checks_counts_and_both_cp_tails(self):
        n, d, u = 5, 1, 2
        rows = [dict(draw=i, seed=f"fixture{i}", spent=3, clean_leader_eligible=True, status=status)
                for i, status in enumerate(["overtake", "non_overtake_exact_tie", "unknown", "non_overtake"])]
        def fixture_cp(alpha):
            return [beta.ppf(alpha, d, n-d+1), beta.ppf(1-alpha, d+u+1, n-d-u)]
        summary = dict(cap=3, n=n, D=d, U=u, non_overtakes=2, missing=1, risk_identification=[d/n, (d+u)/n],
                       pointwise_cp=fixture_cp(.025), separate_family_cp=fixture_cp(.01))
        check_uniform(summary, rows, "fixture", 3, n, True, .05, True)
        source = "fixture/noise"
        self.assertEqual(normalize_uniform(summary, source, True, len(rows))["drawn"], 4)
        self.assertEqual(uniform_cells(dict(**summary, source_key=source))["observed"].value, (20., 60.))
        summary["separate_family_cp"] = summary["pointwise_cp"]
        with self.assertRaisesRegex(ValueError, "binomial tail"):
            check_uniform(summary, rows, "fixture", 3, n, True, .05, True)

    def test_bootstrap_declares_descriptive_quantiles(self):
        rows = [dict(draw=i, seed=f"fixture{i}", board="fixture", ridge=1, bootstrap_unit="row", groups=14,
                     min_gap=value, status=s) for i, (value,s) in enumerate([(-2, "overtake"), (2, "non_overtake")])]
        man = dict(bootstrap_unit="row", bootstrap_groups=14)
        summary = dict(n=2, usable=2, unknown=0, overtakes=1, non_overtake_exact_ties=0, min_gap_percentiles=[-1.9,0,1.9])
        check_bootstrap(summary, rows, "fixture", 1, man, 2)
        summary["min_gap_percentiles"] = [-2, 0, 2]
        with self.assertRaisesRegex(ValueError, "descriptive bootstrap percentiles"):
            check_bootstrap(summary, rows, "fixture", 1, man, 2)

    def test_coverage_adapter_keeps_optional_witness_out_of_fixed_arms(self):
        row = dict(target=["a", "b"], phase="default_grid", cap=1, direct_rich=False,
                   certified_non_overtake=False, bounds={"global": 1, "local_norm": None, "local_directional": None},
                   arms={"clean": {"status": "strict_lead"}, "profile": {"status": "candidate_unavailable"},
                         "direct": {"status": "strict_lead", "direct_non_overtake": True}},
                   adaptive=[{"status": "strict_overtake", "refits": 1}])
        manifest = dict(clean_unique=True, roster=["a", "b"], leader="a")
        decision = dict(by_direct_support={}, arms={a + "_crossings": 0 for a in ("clean", "profile", "direct")},
                        coverage=dict(challengers=1, global_=0, norm=0, directional=0, added_norm_after_global=0,
                                      added_directional_after_global_and_norm=0, direct_only_cannot_overtake=1, certifiers_only_resolved=0))
        decision["coverage"]["global"] = decision["coverage"].pop("global_")
        out = coverage_record([row], manifest, "fixture/budget", 1, decision)
        self.assertNotIn("overtake", out["targets"][0]["arms"].values())
        self.assertTrue(out["targets"][0]["optional_witness"])
        self.assertEqual(out["optional"]["refits"], 1)


if __name__ == "__main__":
    unittest.main()
