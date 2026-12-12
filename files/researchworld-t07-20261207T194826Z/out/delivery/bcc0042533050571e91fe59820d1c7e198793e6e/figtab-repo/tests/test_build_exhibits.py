"""Key/coupling checks against synthetic CSV exports, never result data."""

import copy
import csv
import json
from pathlib import Path
import tempfile
import unittest

from build_exhibits import AIPW, HONEST, PUBLISHER, Export, Results, mark, primary_ci
from render_table import render


def dump_csv(path, entries):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(entries[0]))
        writer.writeheader()
        writer.writerows(entries)


class TestExport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_duplicate_and_missing_keys(self):
        rows = [{"panel": "fixture", "k": 50, "level": "0.95"}]
        path = self.root / "tiny.csv"
        dump_csv(path, rows)
        e = Export(self.root, path.name, ("panel", "k", "level"))
        self.assertEqual(e.lookup("fixture", 50, 0.95)["k"], "50")
        with self.assertRaisesRegex(ValueError, "expected result missing"):
            e.lookup("fixture", 50, 0.975)
        dump_csv(path, rows * 2)
        with self.assertRaisesRegex(ValueError, "empty or duplicate key"):
            Export(self.root, path.name, ("panel", "k", "level"))

    def bundle(self, change=None):
        base = {"panel": PUBLISHER, "benchmark": "macro", "k": 50, "level": 0.95}
        loss = {"mae": {AIPW: 5.7, HONEST: 5.1}, "pair_loss": {AIPW: 7, HONEST: 9}}
        dump_csv(self.root / "metrics.csv", [dict(base, endpoint=endpoint, arm=arm, estimate=v)
                                             for endpoint, arms in loss.items() for arm, v in arms.items()])
        entries = []
        for endpoint, arms in loss.items():
            delta = arms[AIPW] - arms[HONEST]
            for level, rad in ((0.95, 0.15), (0.975, 0.20)):
                entries.append(dict(base, endpoint=endpoint, level=level, contrast="primary", estimate=delta,
                                    lo=delta - rad, hi=delta + rad, first_arm=HONEST, second_arm=AIPW,
                                    sign_multiplier=-1, n_replays=4, n_rows=130, n_folds=5))
        if change:
            entries[0].update(change)
        dump_csv(self.root / "contrasts.csv", entries)
        dump_csv(self.root / "bias_variance.csv", [{k: v for k, v in dict(base, arm=HONEST, mse_pp2=4).items()
                                                   if k != "level"}])
        lock = {"primary": {"panel": PUBLISHER, "budget": 50, "candidate": HONEST, "reference": AIPW,
                            "mae_margin_pp": 0.5, "rank_margin_pair_loss_pp": 1},
                "replays": {PUBLISHER: {"50": 4}}}
        (self.root / "lock.json").write_text(json.dumps(lock))
        return Results(self.root, self.root / "lock.json", "fixture-analysis-revision")

    def test_order_replay_count_and_native_sign(self):
        res = self.bundle()
        tbl = primary_ci(res)
        tex, ledger = render(tbl)
        self.assertIn(r"$+0.600\;[0.450,\,0.750]$", tex)
        self.assertIn(r"$-2.000\;[-2.150,\,-1.850]$", tex)
        self.assertIn("level=0.975", ledger["cells"][3]["source_key"])
        self.assertEqual(ledger["cells"][1]["support"]["n_replays"], 4)
        row = res.contrast(PUBLISHER, "macro", 50, "primary", "pair_loss", 0.95, AIPW, HONEST)
        point = mark(res, row, "pair_loss", "primary", "macro_50")
        self.assertEqual((point["estimate"], point["n_eligible"], point["n_independent"]), (-2, 5, 4))
        missing = copy.deepcopy(row)
        missing.update(estimate="", n_folds="0")
        self.assertEqual(mark(res, missing, "pair_loss", "primary", "macro_50")["status"], "no_support")
        for change, msg in (({"estimate": -0.6}, "same-support level check"), ({"n_replays": 3}, "incomplete replay"),
                            ({"sign_multiplier": 1}, "incorrect ordered contrast")):
            r = self.bundle(change)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, msg):
                primary_ci(r)


if __name__ == "__main__":
    unittest.main()
