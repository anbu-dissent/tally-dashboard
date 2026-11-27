"""Run with:  python -m unittest discover tests

Builds the sample company end to end. The sample generator works out Tally's
closing balances on its own, so these tests check the tool against an
independent answer, and check that every planted data problem is caught.
"""
import collections
import datetime as dt
import os
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tallydash.pipeline import run  # noqa: E402
from tallydash.parse import read_clean  # noqa: E402

S = os.path.join(ROOT, "sample")
OPEN, CLOSE, TXN = (os.path.join(S, f) for f in ("Masters_Opening.xml", "Masters_Closing.xml", "Transactions.xml"))
AS_AT = "2026-11-30"
PLANTED = {"dup_numbers", "receivables_billwise_gap", "receivables_not_billwise", "orphan_refs", "negative_cash"}


def quiet(*_a, **_k):
    pass


class SampleCompany(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.B = run(TXN, OPEN, cls.tmp, closing=CLOSE, config_path="", as_at=AS_AT, shards=3, log=quiet)["books"]
        cls.status = {c["id"]: c["status"] for c in cls.B["checks"]}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_closing_reconciles(self):
        self.assertEqual(self.status["closing_ledgers"], "pass")
        self.assertEqual(self.status["closing_profit"], "pass")
        self.assertEqual(self.status["opening_balanced"], "pass")

    def test_planted_problems_found_and_nothing_else(self):
        failed = {k for k, v in self.status.items() if v == "fail"}
        self.assertEqual(failed, PLANTED)
        self.assertEqual(self.B["verdict"]["level"], "warn")

    def test_left_out(self):
        reasons = collections.Counter(e[4] for e in self.B["_excluded"])
        self.assertEqual(reasons["cancelled"], 1)
        self.assertEqual(reasons["non-accounting voucher type"], 1)
        self.assertEqual(reasons["after as-at date (post-dated)"], 1)

    def test_sales_match_raw_xml(self):
        txn = ET.fromstring(read_clean(TXN))
        mas = ET.fromstring(read_clean(OPEN))
        parent = {l.get("NAME"): (l.findtext("PARENT") or "").strip() for l in mas.iter("LEDGER")}
        sales = 0.0
        for v in txn.iter("VOUCHER"):
            if v.findtext("ISCANCELLED") == "Yes" or v.findtext("VOUCHERTYPENAME") == "Sales Order" or v.findtext("DATE") > "20261130":
                continue
            for e in v.iter():
                if e.tag in ("ALLLEDGERENTRIES.LIST", "LEDGERENTRIES.LIST", "ACCOUNTINGALLOCATIONS.LIST"):
                    if parent.get(e.findtext("LEDGERNAME")) == "Sales Accounts":
                        sales += float(e.findtext("AMOUNT"))
        self.assertAlmostEqual(sum(self.B["pl"]["sales"]), sales, places=2)

    def test_ageing_ties_to_ledgers(self):
        self.assertAlmostEqual(sum(self.B["ar"]["buckets"].values()), self.B["wc"]["receivables"][-1], places=2)
        self.assertAlmostEqual(sum(self.B["ap"]["buckets"].values()), self.B["wc"]["payables"][-1], places=2)

    def test_wrong_date_is_caught(self):
        B = run(TXN, OPEN, os.path.join(self.tmp, "b"), closing=CLOSE, config_path="", as_at="2026-11-25", shards=2, log=quiet)["books"]
        st = {c["id"]: c["status"] for c in B["checks"]}
        self.assertEqual(st["closing_ledgers"], "fail")
        self.assertEqual(B["verdict"]["level"], "fail")

    def test_without_closing_masters(self):
        B = run(TXN, OPEN, os.path.join(self.tmp, "c"), config_path="", as_at=AS_AT, shards=2, log=quiet)["books"]
        st = {c["id"]: c["status"] for c in B["checks"]}
        self.assertEqual(st["closing_ledgers"], "skipped")
        self.assertEqual(st["closing_loaded"], "fail")


if __name__ == "__main__":
    unittest.main()


class CustomisedTally(unittest.TestCase):
    """Regressions from real-company testing and the customisation stress test."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _rw(self, name, fn):
        with open(os.path.join(S, name), "rb") as f:
            t = fn(f.read().decode("utf-16"))
        p = os.path.join(self.tmp, name)
        with open(p, "wb") as f:
            f.write(b"\xff\xfe" + t.encode("utf-16-le"))
        return p

    def test_custom_voucher_type_with_blank_parent_is_counted(self):
        import re
        txn = self._rw("Transactions.xml", lambda t: t.replace("GST Sales", "GST Service"))
        vt = lambda t: re.sub(r'<VOUCHERTYPE NAME="GST Sales" RESERVEDNAME="">(<GUID>[^<]*</GUID>)<PARENT>Sales</PARENT>',
                              r'<VOUCHERTYPE NAME="GST Service" RESERVEDNAME="">\1<PARENT></PARENT>', t)
        op, cl = self._rw("Masters_Opening.xml", vt), self._rw("Masters_Closing.xml", vt)
        B = run(txn, op, os.path.join(self.tmp, "o"), closing=cl, config_path="", as_at=AS_AT, shards=2, log=quiet, excel=False)["books"]
        st = {c["id"]: c["status"] for c in B["checks"]}
        self.assertEqual(st["closing_ledgers"], "pass")
        self.assertEqual(st["closing_profit"], "pass")

    def test_html_export_is_rejected_plainly(self):
        p = os.path.join(self.tmp, "DayBook.html")
        with open(p, "w", encoding="utf-8") as f:
            f.write('<HTML charset="utf-16"><BODY><TABLE><TR><TD>Day Book</TD></TR></TABLE></BODY></HTML>')
        with self.assertRaises(SystemExit) as cm:
            run(p, OPEN, os.path.join(self.tmp, "o"), config_path="", log=quiet, excel=False)
        self.assertIn("HTML", str(cm.exception))

    def test_amount_formats(self):
        from tallydash.model import inr
        self.assertEqual(inr("Rs. 8200.00"), 8200.0)
        self.assertEqual(inr("-$100 @ ₹82/$ = ₹ 8200"), -8200.0)
        self.assertEqual(inr("1,234.50 Dr"), -1234.5)
        self.assertEqual(inr("$0.00 @ I₹ /$ = -I₹ 202378.00"), -202378.0)
