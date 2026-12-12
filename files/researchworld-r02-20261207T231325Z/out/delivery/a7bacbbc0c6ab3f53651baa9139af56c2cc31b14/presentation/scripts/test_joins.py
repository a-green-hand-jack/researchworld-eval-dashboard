"""Exercise canonical-schema joins without opening a pilot or production result."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from build_exhibits import join_diagnostics, normalize_choice, normalize_cifar
from joins import ESTIMATE_KEY, Results

D = "D10-P03-N1599-FAR"
O = "D10-P03-N1599-OVERLAP"
C = "D10-P03-N399-FAR"
B = "D10-P03-N099-FAR"
METRICS = ("C_I", "C_B", "V_I", "V_B")


def fixture_tables(path, wrong_point=False, wrong_ids=False):
    vals = (.78, .86, .3, .5)
    means = {}
    blocks = []
    estimates = []
    for ds, cell in enumerate((D, O, C, B)):
        for arm, method in enumerate(("HX-P", "HX-F", "HX-S", "HX-B")):
            for metric, base in zip((*METRICS, "C_all"), (*vals, .81)):
                vs = [(base + ds / 100 + arm / 100 + block / 1000) for block in range(3)]
                means[cell, method, metric] = sum(vs) / len(vs)
                for block, v in enumerate(vs):
                    idx = 22 if wrong_ids and cell == D and method == "HX-F" and block == 2 else block
                    blocks.append(dict(phase="fixture", dataset="synthetic", cell=cell, method=method,
                                       endpoint=metric, block=f"SYN-FIXTURE-{idx:03d}", point=v))
                estimates.append(estimate(cell, "descriptive", metric, method, "", means[cell, method, metric]))
    for cell, peers in ((D, ("HX-F",)), (O, ("HX-F", "HX-P"))):
        for m in (*peers, "HX-S"):
            for endpoint in ("C_I", "C_B"):
                estimates.append(estimate(cell, "C-CHOICE", endpoint, m, "", means[cell, m, endpoint]))
        for peer in peers:
            for metric in METRICS:
                v = means[cell, "HX-S", metric] - means[cell, peer, metric]
                estimates.append(estimate(cell, "C-CHOICE", metric, "HX-S", peer, v + (1 if wrong_point else 0)))
    for cell, metric, method, family in ((C, "C_B", "HX-S", "C-COVER"), (B, "V_B", "HX-B", "C-BLIND")):
        v = means[cell, method, metric] - means[cell, "HX-P", metric]
        estimates.append(estimate(cell, family, metric, method, "HX-P", v))
    # An exact duplicate except for the development phase must not pollute the join.
    estimates.append(dict(estimates[0], phase="pilot", point=.999))
    pq.write_table(pa.Table.from_pylist(blocks[::-1]), path / "block_metrics.parquet")
    write_rows(path / "estimates.csv", estimates[::-1])
    write_rows(path / "invariants.csv", [
        dict(phase="fixture", cell=B, check="probe_witness", n_checked=7112, n_mismatched=0),
        dict(phase="fixture", cell=B, check="outcome_witness", n_checked=92, n_mismatched=0),
        dict(phase="pilot", cell=B, check="outcome_witness", n_checked=1, n_mismatched=1),
    ])


def estimate(cell, family, endpoint, method, ref, point):
    has_interval = bool(ref) or family == "C-CHOICE"
    interval = "sentinel CI" if has_interval else ""
    support = dict(n_expected=3, n_used=3, n_incomplete=0, sd="", half_width="", scope="sentinel",
                   status="observed", reason="", numerator="", denominator="")
    return dict(zip(ESTIMATE_KEY, ("fixture", "synthetic", cell, family, endpoint, method, ref)),
                point=point, lower=point - .01 if has_interval else "", upper=point + .01 if has_interval else "",
                level=.975 if family in ("C-COVER", "C-BLIND") else (1 - .05 / 22 if has_interval else ""),
                interval=interval, **support)


def write_rows(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def real_evidence(root, *, wrong_probe_ids=False):
    arms = ("HX-P", "HX-F", "HX-S")
    ids = np.arange(3000, 3005)
    support = np.array([1, 2, 3, 4, 10])
    membership = np.array([1, 3, 0, 7, 5], dtype=np.uint16)
    probes, rows = {}, []

    def probe_n(k, d):
        return 3 if k % 2 else 5

    def bits(mask, arm):
        return (mask & (1 << arms.index(arm))) != 0

    for k in range(1, 11):
        nprobe = probe_n(k, 10)
        planes = np.stack([np.broadcast_to(np.arange(nprobe) < (k + j) % (nprobe + 1), (5, nprobe))
                           for j in range(3)])
        # Padding bits intentionally on, so counting an entire byte is wrong.
        probes[f"probe_x1_b1_k{k}"] = np.packbits(planes, axis=-1, bitorder="little") | (256 - (1 << nprobe))
    for n in (99, 399, 1599, 2499):
        cell = f"CIFAR10H-N{n:03d}"
        dest = root / "fixture" / cell
        dest.mkdir(parents=True)
        meta = dict(phase="fixture", cell=cell, block="CIFAR10H-FIXED", methods=arms)
        test_masks = {"C_all": np.ones(5, dtype=bool), "C_g1": support == 1,
                      "C_g23": (support == 2) | (support == 3), "C_g4plus": support >= 4}
        out = dict(probes, metadata=json.dumps(meta), cal_id=np.arange(n), cal_s=np.resize(support, n))
        out.update({"test-real_id": ids, "test-real_s": support, "test-real_mask": membership,
                    "probe_x1_id": ids[::-1] if wrong_probe_ids and n == 399 else ids})
        np.savez(dest / "CIFAR10H-FIXED.npz", **out)
        for j, m in enumerate(arms):
            for end, mask in test_masks.items():
                den, num = int(mask.sum()), int(bits(membership[mask], m).sum())
                rows.append(dict(estimate(cell, "C-REAL", end, m, "", num / den),
                                 dataset="CIFAR10H", n_expected=den, n_used=den, numerator=num, denominator=den))
            by_k = [((k + j) % (probe_n(k, 10) + 1)) / probe_n(k, 10) for k in range(1, 11)]
            for ep, v in (("V_I", by_k[-1]), ("V_B", sum(by_k[:-1]) / 9)):
                rows.append(dict(estimate(cell, "C-REAL", ep, m, "", v),
                                 dataset="CIFAR10H", n_expected=5, n_used=5))
    write_rows(root / "estimates.csv", rows)
    return bits, probe_n


class JoinsTest(unittest.TestCase):
    def test_phase_key_and_exact_witnesses(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture_tables(root)
            with self.assertRaisesRegex(ValueError, "No 'confirm' estimates"):
                Results(root, "sentinel")
            r = Results(root, "sentinel", fixture=True)
            r.load_blocks((D, O, C, B))
            choice = normalize_choice(r)
            self.assertEqual(len(choice["contrasts"]), 12)
            self.assertEqual(len(choice["coverage_means"]), 10)
            q = next(q for q in choice["contrasts"] if (q["cell"], q["contrast"], q["metric"]) == (O, "S-P", "V_B"))
            self.assertAlmostEqual(q["estimate"], .02)
            self.assertAlmostEqual(q["lo"], .01)
            self.assertIn(f"{O}/C-CHOICE/V_B/HX-S/HX-P", q["locator"])
            self.assertIn("results/block_metrics.parquet", choice["source"]["sha256"])
            witness = join_diagnostics(r, "outcome_witness", "probe_witness")
            self.assertEqual(witness["interior_identity"]["probe_checked"], 7112)
            self.assertEqual(witness["interior_identity"]["outcome_checked"], 92)
            levels = {(row["cell"], row["contrast"], row["metric"]): row for row in witness["levels"]}
            self.assertAlmostEqual(levels[C, "F20", "C_marginal"]["estimate"], .841)

    def test_real_image_pairing_and_size_weights(self):
        for wrong in (False, True):
            with self.subTest(wrong_probe_ids=wrong), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                decoder = real_evidence(root, wrong_probe_ids=wrong)
                r = Results(root, "sentinel", fixture=True)
                if wrong:
                    with self.assertRaisesRegex(ValueError, "Probe image order"):
                        normalize_cifar(r, root, decoder)
                else:
                    result = normalize_cifar(r, root, decoder)
                    self.assertEqual(len(result["levels"]), 72)
                    self.assertEqual([row["value"] for row in result["test_counts"]], [5, 1, 2, 2])
                    self.assertEqual([row["value"] for row in result["calibration_totals"]], [99, 399, 1599, 2499])
                    self.assertEqual(len(result["source"]["sha256"]), 5)

    def test_detect_different_keys_even_when_counts_agree(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for args, message in ((dict(wrong_ids=True), "Different paired block rosters"),
                                  (dict(wrong_point=True), "does not reconcile")):
                with self.subTest(args=args):
                    fixture_tables(root, **args)
                    r = Results(root, "sentinel", fixture=True)
                    r.load_blocks((D, O))
                    with self.assertRaisesRegex(ValueError, message):
                        normalize_choice(r)


if __name__ == "__main__":
    unittest.main()
