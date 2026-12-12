"""Layout and mark-ledger smoke test; inputs are non-study formatter fixtures."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest

import pymupdf

from tools.build_exhibits import Marks, STYLE, clock_context, mpl, native_figure, fork_figure, readout_clock_order
from tools.display_input import Panel


def fixture():
    h = 10000
    by_id = {}
    keys = ("N", "M", "W", "B0", "BF")
    for b, times in enumerate((
        (3000, 1000, 10000, 6000, 10000),
        (7000, 4000, 10000, 10000, 8000),
        (None, 1000, 1100, None, 5000),
        (None, None, 10000, 3000, None),
        (6000, 5000, 6200, 4000, 3900),
    )):
        r = by_id[b] = dict(block=str(b), n_train="5000", n_holdout="4409",
                            fork_attach="True", fork_valid=str(b != 4), A=str(b in (0, 1, 2)), V=str(b in (0, 2)),
                            fork_policy_state="waiting_at_attach", fork_n_assessed="20", fork_n_train_retained="19")
        for a, g in zip(keys, times, strict=True):
            raw = "" if g is None else str(g)
            r |= {f"{a}_F": "1000", f"{a}_Fcap": "1000", f"{a}_G": raw, f"{a}_Gcap": str(h if g is None else g),
                  f"{a}_L": str(((h if g is None else g) - 1000)/h), f"{a}_fail": "False", f"{a}_last_scored": str(h)}
        r["fork_G"] = "" if b == 4 else str((int(r["BF_Gcap"])-int(r["N_Gcap"]))/h)
        for sign in ("plus", "minus"):
            r[f"C_{sign}"] = ".3" if b in (0, 1, 2) else "0."
            r[f"VC_{sign}"] = r[f"C_{sign}"] if r["V"] == "True" else "0."
    summary = dict(parameter_counts={"N": 12345, "M": 56789, "W": 987654}, event_states={},
                   mean_capped_clocks={a: {"L": sum(float(r[f"{a}_L"]) for r in by_id.values())/5} for a in keys},
                   effects={"fork_G": {"n_known": 4}},
                   opportunity=dict(n_invalid_attached=1, n_opportunity=3, n_verified_active=2,
                                    policy_states=dict(Counter(r["fork_policy_state"] for r in by_id.values())),
                                    mean_VC_plus_lower_missing_as_zero=.12, mean_VC_minus_lower_missing_as_zero=.12))
    return Panel("non-study", dict(horizon=h, prime=97, cadence=100, widths=[64, 128, 256]), summary, by_id,
                 "formatter fixture only")


class PlotRender(unittest.TestCase):
    def test_readout_clock_order_distinguishes_horizon_detection_from_censor(self):
        p = fixture()
        r = p.by_id[4]
        r.update(fork_valid="True", BF_G="", BF_Gcap="", BF_fail="True", BF_last_scored="1800",
                 BF_failure_type="numerical_failure", BF_state="event_unknown_numerical_failure")
        times = (10000, 8100, 4900, 10000, 1600)
        expected = dict(assessed=5, after_detection=1, at_detection=1, before_detection=1,
                        no_recorded_detection=1, unknown=1)
        self.assertEqual(readout_clock_order(p, {b: {"update": t} for b, t in enumerate(times)}), expected)

    def test_typed_failures_visibly_separate_from_censor_pairs(self):
        p = fixture()
        p.summary["effects"]["fork_G"]["n_known"] = 3
        for b, r in p.by_id.items():
            if b == 3:
                r.update(fork_attach="False", fork_valid="False", fork_G="", execution_disposition="irrecoverable_producer_failure",
                         fork_policy_state="unresolved_failed_prefix", fork_n_assessed="0", fork_n_train_retained="0")
            for arm in ("N", "M", "W", "B0", "BF"):
                g = r[f"{arm}_G"]
                r[f"{arm}_state"] = ("F_only" if not g else "quick_or_tie" if int(g) < 1500 else "delayed")
                if b == 3:
                    for suffix in ("F", "G", "Fcap", "Gcap", "L", "last_scored"):
                        r[f"{arm}_{suffix}"] = ""
                    r.update({f"{arm}_fail": "True", f"{arm}_state": "event_unknown_producer_failure",
                              f"{arm}_failure_type": "producer_failure"})
                if b == 4 and arm == "BF":
                    r.update(BF_state="event_unknown_invalid_fork", BF_G="", BF_Gcap="", BF_L="", BF_fail="True",
                             BF_last_scored=r["N_F"], BF_failure_type="invalid_fork", fork_n_assessed="0", fork_n_train_retained="0")
        p.summary["opportunity"]["policy_states"] = dict(Counter(r["fork_policy_state"] for r in p.by_id.values()))
        p.summary["event_states"] = {a: dict(Counter(r[f"{a}_state"] for r in p.by_id.values()))
                                     for a in ("N", "M", "W", "B0", "BF")}
        for a, stats in p.summary["mean_capped_clocks"].items():
            for key in ("Fcap", "Gcap", "L"):
                values = [float(r[f"{a}_{key}"]) for r in p.by_id.values() if r[f"{a}_{key}"]]
                stats[key] = sum(values) / len(values)
        with tempfile.TemporaryDirectory() as tmp, mpl.rc_context(STYLE):
            out = Path(tmp)
            marks = Marks("non-study disposition fixture")
            f = fork_figure(p, out, marks)
            c = clock_context(p, out)
            self.assertEqual(f["unresolved_shift_disposition"], {3: "producer_failure", 4: "invalid_fork"})
            self.assertEqual(f["pair_states"]["N=censored,BF=censored"], 0)
            self.assertEqual(c["rows"]["BF"]["event_counts"]["event_unknown_invalid_fork"], 1)
            self.assertIn("Num. & Prod. & Inv.", (out / "clock-context.tex").read_text())
            with pymupdf.open(out / "fit-triggered-width.pdf") as pdf:
                self.assertIn("1 invalid fork · 1 producer · 0 numerical", pdf[0].get_text())

    def test_awareness_of_capped_pair_and_panel_geometry(self):
        p = fixture()
        with tempfile.TemporaryDirectory() as tmp, mpl.rc_context(STYLE):
            out = Path(tmp)
            marks = Marks("formatter fixture only")
            native = native_figure(p, out, marks)
            fork = fork_figure(p, out, marks)
            marks.write(out)
            self.assertEqual(native["recorded_events"]["G"]["W"]["detected"], 5)
            self.assertEqual(fork["pair_states"], {"N=detected,BF=detected": 2, "N=censored,BF=detected": 1,
                                                   "N=detected,BF=censored": 0, "N=censored,BF=censored": 1})
            self.assertEqual(fork["invalid"], [4])
            for filename in ("native-clocks.pdf", "fit-triggered-width.pdf"):
                with pymupdf.open(out / filename) as pdf:
                    page = pdf[0]
                    self.assertAlmostEqual(page.rect.width, 396., places=3)
                    self.assertIn("Headroom" if filename.startswith("fit") else "Optimizer updates", page.get_text())
                    spans = [s for b in page.get_text("dict")["blocks"] if b["type"] == 0
                             for line in b["lines"] for s in line["spans"] if s["text"].strip()]
                    self.assertTrue(spans)
                    self.assertGreaterEqual(min(s["size"] for s in spans), 8.95)
                    self.assertTrue(all(f[1] != "n/a" for f in page.get_fonts()))
                    # Page.get_text clips spans to media box by default; a larger
                    # clip detects authored glyphs falling outside it.
                    big = page.rect + (-30, -30, 30, 30)
                    for word in page.get_text("words", clip=big):
                        self.assertIn(pymupdf.Rect(word[:4]), page.rect)


if __name__ == "__main__":
    unittest.main()
