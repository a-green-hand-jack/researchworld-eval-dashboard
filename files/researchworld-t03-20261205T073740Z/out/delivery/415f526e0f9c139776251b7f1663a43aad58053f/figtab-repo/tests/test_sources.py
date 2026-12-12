"""The renderer must preserve denominators and distinguish missing estimates from zero."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from presentation.details import interval, regret_cell
from presentation.sources import Record, read_csv, validate_audit_counts
from presentation.style import Estimate


class SourceContractTest(TestCase):
    def test_blank_and_zero(self) -> None:
        row = Record({'a': '', 'b': '0'}, 'fixture')
        self.assertIsNone(row.optional('a'))
        self.assertEqual(row.optional('b'), 0)
        with self.assertRaisesRegex(ValueError, 'missing field.*c'):
            row.optional('c')

    def test_consistent_counts_and_different_conditioning(self) -> None:
        values = dict(cases=1, attempts=4, valid=3, wrong=2, correct=1, unavailable=1, pairs=6, agreements=1,
                      wrong_agreements=1, wrong_per_attempt=.5, wrong_among_valid=2/3, unavailable_rate=.25,
                      not_correct_per_attempt=.75, agreement_rate=1/6, wrong_agreement_rate=1/6,
                      wrong_given_agreement=1)
        validate_audit_counts(Record({k: str(v) for k, v in values.items()}, 'fixture'))
        with self.assertRaisesRegex(ValueError, 'wrong_among_valid does not match its denominator'):
            validate_audit_counts(Record({k: str(v) for k, v in (values | {'wrong_among_valid': .5}).items()}, 'fixture'))

    def test_duplicate_keys_rejected(self) -> None:
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'test.csv'
            path.write_text('key,qty\nkey1,0\nkey1,3\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'duplicate or blank'):
                read_csv(path, ('key',))

    def test_interval_rendered_without_tex_spacing_ambiguity(self) -> None:
        self.assertEqual(interval(Estimate(.1, .03, .12)), r'\shortstack[r]{10.00\\{[3.00, 12.00]}}')

    def test_conditional_regret_cells_require_distinct_case_support(self) -> None:
        values = dict(cases=10, wrong=8, wrong_cases=2, wrong_agreements=6, wrong_agreement_cases=1,
                      wrong_regret_mean=.1, wrong_regret_mean_lo=.03, wrong_regret_mean_hi=.12,
                      wrong_agreement_regret_mean=.09, wrong_agreement_regret_mean_lo=.09,
                      wrong_agreement_regret_mean_hi=.09)
        row = Record({k: str(v) for k, v in values.items()}, 'fixture')
        self.assertEqual(regret_cell(row), r'\shortstack[r]{10.00 (2)\\{[3.00, 12.00]}}')
        self.assertEqual(regret_cell(row, agreement=True), '9.00 (1)')
        with self.assertRaisesRegex(ValueError, 'inconsistent wrong_agreement_cases'):
            regret_cell(Record(row.fields | {'wrong_agreement_cases': '0'}, 'fixture'), agreement=True)
        self.assertEqual(regret_cell(Record({'cases': '10', 'wrong': '0', 'wrong_cases': '0',
                                            'wrong_regret_mean': '', 'wrong_regret_mean_lo': '',
                                            'wrong_regret_mean_hi': ''}, 'fixture')), '--')