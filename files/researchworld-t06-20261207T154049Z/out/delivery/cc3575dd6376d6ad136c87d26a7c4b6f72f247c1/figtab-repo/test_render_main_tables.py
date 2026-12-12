"""Contract fixtures for the main tables; all values are synthetic."""
import unittest

from render_main_tables import COVERAGE_COLS, SETUP_COLS, aggregate_coverage, table1_rows, table2_rows
from table_body import render
from test_render_primary import fixture


def target(key, cap=10, **changes):
    arms = dict(direct="unresolved", clean="unresolved", tied="unresolved", global_="unresolved",
                local="unresolved", directional="unresolved")
    arms.update(changes)
    arms["global"] = arms.pop("global_")
    return {"target": key, "cap": cap, "source_key": f"fixture/target/{key}", "arms": arms}


def complete_fixture():
    bundle = fixture()
    setup, coverage = {}, {}
    for key, board in bundle["boards"].items():
        valid = board["targeted"] != "baseline_ambiguous"
        matched = key.startswith("mt_")
        setup[key] = dict(source_key=f"fixture/board/{key}", source_version="fixture-v0", unit_short="Fixture record",
                          roster=4, ties=0, gpt_conflicted=13 if matched else None,
                          clean_leader=(bundle["matched"]["entrants"][key]["leader"] if matched else "Team-A") if valid else None,
                          clean_runner_up="Test model" if valid else None, clean_gap=.007 if valid else None,
                          clean_reason="not a guarded unique leader")
        cap = board["cap"]
        coverage[key] = dict(source_key=f"fixture/coverage/{key}", cap=cap, status="measured" if valid else "not_applicable",
                             challengers=["a", "b", "c"] if valid else [], targets=[target(t, cap=cap) for t in "abc"] if valid else [])
    bundle["tables"] = dict(setup=setup, coverage=coverage)
    return bundle


class CoverageTests(unittest.TestCase):
    def test_standalone_increment_and_union_not_sums(self):
        expected = ["a", "b", "c", "d", "e"]
        rows = [
            target("c", global_="strict_preserved", local="strict_preserved", directional="strict_preserved"),
            target("a", direct="no_overtake", clean="overtake", tied="overtake"),
            target("d", local="no_overtake", directional="strict_preserved"),
            target("e", direct="not_run", clean="failed"),
            target("b", directional="no_overtake"),
        ]
        grouped = aggregate_coverage({"challengers": expected, "targets": rows}, 10, 6)
        self.assertEqual(grouped["totals"], dict(targets=5, direct=0, clean=1, tied=1, witness_union=1,
                                                local=(2, 1), directional=(3, 1), certificate_union=3,
                                                resolved=4, **{"global": 1}))
        self.assertEqual(grouped["extra"]["outside_pair_necessary_among_witnessed"], 1)
        self.assertEqual(grouped["extra"]["statuses_by_arm"]["clean"]["failed"], 1)

    def test_contradicting_claims_invalid(self):
        rows = [target("a", tied="overtake", directional="no_overtake")]
        with self.assertRaisesRegex(ValueError, "contradicting guarded claims"):
            aggregate_coverage({"challengers": ["a"], "targets": rows}, 10, 2)

    def test_absences_must_retain_target_and_cap(self):
        with self.assertRaisesRegex(ValueError, "target grid missing"):
            aggregate_coverage({"challengers": ["a"], "targets": []}, 10, 2)
        with self.assertRaisesRegex(ValueError, "wrong cap"):
            aggregate_coverage({"challengers": ["a"], "targets": [target("a", cap=11)]}, 10, 2)

    def test_main_tables_compose(self):
        bundle = complete_fixture()
        boards = bundle["boards"]
        details = {}
        tex1, cells1 = render(SETUP_COLS, boards, table1_rows(bundle))
        tex2, cells2 = render(COVERAGE_COLS, boards, table2_rows(bundle, details))
        self.assertIn(r"\shortstack[l]{{Team-A}\\{Test model}}", tex1)
        self.assertIn("GPT conf.", tex1)
        self.assertIn("Certified: standalone (+added)", tex2)
        self.assertIn("N/A", tex2)
        self.assertEqual(len(cells1), len(SETUP_COLS)*5)
        self.assertEqual(len(cells2), len(COVERAGE_COLS)*5)
        self.assertEqual(details["nba_2014"]["fixed_arms_top1"], "Unresolved")


if __name__ == "__main__":
    unittest.main()
