"""Tamper and inventory checks on non-study file bytes."""
import json
from pathlib import Path
import tempfile
import unittest

from tools.display_input import sha
from tools.verify_exhibits import INPUTS, LABEL_ASSET, RECEIPT, REQUIRED, expected_path, verify


class VerifyExhibits(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root, self.fresh = (Path(temp.name) / x for x in ("release", "fresh"))
        self.fresh.mkdir()
        inputs = {}
        for name in sorted(INPUTS):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"fixture: {name}\n")
            inputs[name] = sha(path)
        outputs = {}
        for name in sorted(REQUIRED):
            path = self.root / expected_path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            data = f"fixture output: {name}\n"
            path.write_text(data)
            (self.fresh / name).write_text(data)
            outputs[name] = sha(path)
        self.receipt = dict(snapshot=inputs["analysis/results/summary.json"], native_width_bp=396,
                            plan_sha256=inputs["analysis/plans/confirmation.json"], inputs=inputs,
                            output_sha256=outputs,
                            exhibit_assets={k: str(expected_path(n)) for k, n in LABEL_ASSET.items() if n in outputs})
        payload = json.dumps(self.receipt)
        (self.root / RECEIPT).write_text(payload)
        (self.fresh / RECEIPT.name).write_text(payload)

    def test_clean_fixture(self):
        self.assertEqual(verify(self.root, self.fresh)["findings"], [])

    def test_find_stale_sources_assets_and_untracked_assets(self):
        (self.root / "analysis/results/primary_blocks.csv").write_text("changed")
        (self.fresh / "native-clocks.pdf").write_text("changed")
        (self.root / "figures/readout-scope.pdf").write_text("unexpected old art")
        self.assertEqual(verify(self.root, self.fresh)["findings"], [
            "hash mismatch: analysis/results/primary_blocks.csv",
            "hash mismatch: fresh/native-clocks.pdf",
            "top-level exhibit files not in receipt: ['readout-scope.pdf']",
        ])


if __name__ == "__main__":
    unittest.main()
