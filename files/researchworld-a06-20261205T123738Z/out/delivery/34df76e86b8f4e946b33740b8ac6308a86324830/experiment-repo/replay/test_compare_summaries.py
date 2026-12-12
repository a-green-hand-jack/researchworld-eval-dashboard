from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from compare_summaries import BOOT_COLUMNS, compare


class TestSummaryComparison(unittest.TestCase):
    def test_narrow_numeric_allowance(self):
        name = 'reports.csv'
        keys = sorted(BOOT_COLUMNS[name])
        with TemporaryDirectory() as d:
            a, b = Path(d)/'a', Path(d)/'b'
            a.mkdir(); b.mkdir()
            def write(root, n, endpoint):
                (root/name).write_text('n,'+','.join(keys)+'\n'+str(n)+','+','.join([str(endpoint)]*len(keys))+'\n')
            write(a,128,-.05); write(b,128,-.05)
            self.assertEqual(compare(a,b),{})
            write(b,128,-.050000007)
            self.assertEqual(compare(a,b)[name][0],len(keys))
            write(b,129,-.050000007)
            with self.assertRaisesRegex(ValueError,'outside the rounding allowance'):
                compare(a,b)
            for bad in [-.050000011,'NaN','Inf']:
                write(b,128,bad)
                with self.assertRaisesRegex(ValueError,'exceeds the rounding allowance'):
                    compare(a,b)
            (b/'decisions.csv').write_text('garbage\n')
            with self.assertRaisesRegex(ValueError,'CSV sets differ'):
                compare(a,b)


if __name__ == '__main__':
    unittest.main()
