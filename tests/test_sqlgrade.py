"""The SQL grader's comparison: exact rows, one cent of rounding tolerance, and nothing more."""
import unittest

from tests import helpers  # noqa: F401  (sets DATASHIFT_ROOT first)
from datashift.checks import sqlgrade
from datashift.checks.base import Report


class CloseTest(unittest.TestCase):
    def test_a_cent_of_rounding_is_fine(self):
        want = [("2026-11-01", 10.0, 3.35), ("2026-11-02", 4.0, 1.0)]
        have = [("2026-11-02", 4.0, 1.0), ("2026-11-01", 10.0, 3.34)]
        self.assertTrue(sqlgrade._close(want, have))
        self.assertFalse(sqlgrade._close(want, have, ordered=True))  # order matters when asked
        self.assertFalse(sqlgrade._close(want, [("2026-11-01", 10.0, 3.30), ("2026-11-02", 4.0, 1.0)]))  # 5 cents is a real error
        self.assertFalse(sqlgrade._close(want, have[:1]))

    def test_compare_reports_rows_and_order(self):
        rep = Report()
        ref = (["day", "ggr"], [("a", 1.0), ("b", 2.0)])
        sqlgrade._compare(rep, ref, (["ggr", "day"], [(2.0, "b"), (1.0, "a")]), ["day", "ggr"], True, "day")
        failed = [c["label"] for c in rep.items if not c["ok"]]
        self.assertEqual(failed, ["Rows are in the right order"])


if __name__ == "__main__":
    unittest.main()
