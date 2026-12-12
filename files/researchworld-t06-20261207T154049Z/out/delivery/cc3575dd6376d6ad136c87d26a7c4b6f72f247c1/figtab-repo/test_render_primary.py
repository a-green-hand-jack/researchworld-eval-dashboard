"""Synthetic geometry and contract tests only; nothing here is study evidence."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from render_primary import derive_difference, validate


def fixture():
    def board(key, n, lo, hi, verdict, d, u, adjusted_lo, adjusted_hi):
        return dict(eligible=n, cap=n // 100, source_key=f"fixture/boards/{key}", unit="synthetic records",
                    targeted=verdict,
                    radius=dict(source_key=f"fixture/radius/{key}", lower=lo, upper=hi,
                                status="defined" if lo is not None else "baseline_ambiguous",
                                reason="fixture only"),
                    uniform=dict(source_key=f"fixture/uniform/{key}", status="measured", planned=1200, drawn=1199 if u else 1200,
                                 confirmed=d, unknown=u, adjusted_lower=adjusted_lo,
                                 adjusted_upper=adjusted_hi, reason="fixture only"))

    undef = board("nba_2015", 1200, None, None, "baseline_ambiguous", 0, 0, None, None)
    undef["uniform"].update(status="not_applicable", confirmed=None, unknown=None, drawn=0)
    return dict(schema=1, snapshot="geometry-fixture-not-results", boards={
        "arena": board("arena", 51100, 1, 12, "exposed", 0, 1, 0., .005),
        "mt_expert": board("mt_expert", 1200, 9, None, "unresolved", 600, 93, .46, .62),
        "mt_gpt4": board("mt_gpt4", 1200, 2, 4, "exposed", 26, 8, .013, .044),
        "nba_2014": board("nba_2014", 1000, 16, 16, "strict", 0, 0, 0., .004),
        "nba_2015": undef,
    }, uniform_method=dict(one_sided_level=.99, method="Fixture one-sided bound metadata", decision_threshold=.05),
        matched=dict(source_key="fixture/matched", eligible=1200, margin=6, lower=5, upper=None,
                     decision="unresolved", entrants={
                     "mt_expert": dict(leader="Expert_board model", best_witnessed=None, least_certified="Model A"),
                     "mt_gpt4": dict(leader="GPT-4-board model", best_witnessed="Model A", least_certified="Model B"),
                     }))


class DisplayTests(unittest.TestCase):
    def test_fixture_passes_contract(self):
        validate(fixture())

    def test_target_status_requires_same_cap_evidence(self):
        bundle = fixture()
        bundle["boards"]["mt_expert"]["targeted"] = "exposed"
        with self.assertRaisesRegex(ValueError, "verdict inconsistent with verified radius endpoints"):
            validate(bundle)

    def test_adjusted_limits_cannot_treat_unknown_as_non_events(self):
        bundle = fixture()
        bundle["boards"]["mt_expert"]["uniform"]["adjusted_upper"] = .50
        with self.assertRaisesRegex(ValueError, "invalid upper random-risk limit"):
            validate(bundle)

    def test_planned_slots_not_drawn_are_unknown(self):
        bundle = fixture()
        bundle["boards"]["mt_expert"]["uniform"]["drawn"] = 1000
        with self.assertRaisesRegex(ValueError, "undrawn slots counted as unknown"):
            validate(bundle)

    def test_missing_endpoint_not_replaced_by_search_cap(self):
        bundle = fixture()
        bundle["matched"]["upper"] = bundle["boards"]["mt_expert"]["cap"]
        with self.assertRaisesRegex(ValueError, "integer endpoint arithmetic"):
            validate(bundle)

    def test_difference_signed_and_inclusive(self):
        def r(lo, hi):
            return dict(status="defined", lower=lo, upper=hi)

        self.assertEqual(derive_difference(r(4, None), r(1, 2), 1), (2, None, "expert_larger"))
        self.assertEqual(derive_difference(r(1, 2), r(4, None), 1), (None, -2, "gpt4_larger"))
        self.assertEqual(derive_difference(r(1, 2), r(1, 2), 1), (-1, 1, "small"))
        self.assertEqual(derive_difference(r(2, None), r(1, 1), 1), (1, None, "unresolved"))
        self.assertEqual(derive_difference(r(2, None), r(1, None), 1), (None, None, "unresolved"))
        self.assertEqual(derive_difference(dict(status="baseline_ambiguous"), r(1, None), 1),
                         (None, None, "undefined"))

    def test_render_smoke(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            f = folder / "fixture.json"
            bundle = deepcopy(fixture())
            f.write_text(json.dumps(bundle), encoding="utf-8")
            out = folder / "out"
            script = Path(__file__).with_name("render_primary.py")
            subprocess.run([sys.executable, str(script), str(f), str(out)], check=True)
            for name in ("radius-noise", "matched-mt"):
                self.assertTrue((out / f"{name}.pdf").read_bytes().startswith(b"%PDF"))
            self.assertEqual(json.loads((out / "primary-receipt.json").read_text())["snapshot"], bundle["snapshot"])


if __name__ == "__main__":
    unittest.main()
