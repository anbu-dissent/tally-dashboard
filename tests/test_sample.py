"""Run with:  python -m unittest discover tests

Builds the sample company end to end and checks the books balance and the
figures match an independent calculation from the raw XML (stdlib parser only).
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

from tallydash.dashboard import build_dashboard          # noqa: E402
from tallydash.excel import build_workbook               # noqa: E402
from tallydash.model import DEFAULT_CONFIG, build_books  # noqa: E402
from tallydash.parse import parse_files, read_clean      # noqa: E402

TXN = os.path.join(ROOT, "sample", "Transactions.xml")
MAS = os.path.join(ROOT, "sample", "Masters.xml")
AS_AT = dt.date(2026, 11, 27)


class SampleCompany(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        T, M, company = parse_files(TXN, MAS, os.path.join(cls.tmp, "work"), shards=3, log=lambda *_: None)
        cls.B = build_books(T, M, company, dict(DEFAULT_CONFIG), AS_AT)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_checks_pass(self):
        bad = [c for c in self.B["checks"] if not c["ok"]]
        self.assertEqual(bad, [])

    def test_left_out(self):
        reasons = collections.Counter(e[4] for e in self.B["_excluded"])
        self.assertEqual(reasons["cancelled"], 1)
        self.assertEqual(reasons["non-accounting voucher type"], 1)

    def test_matches_independent_parse(self):
        txn = ET.fromstring(read_clean(TXN))
        mas = ET.fromstring(read_clean(MAS))
        parent = {l.get("NAME"): (l.findtext("PARENT") or "").strip() for l in mas.iter("LEDGER")}
        tot = collections.Counter()
        for v in txn.iter("VOUCHER"):
            if v.findtext("ISCANCELLED") == "Yes" or v.findtext("VOUCHERTYPENAME") == "Sales Order" \
                    or v.findtext("DATE") > AS_AT.strftime("%Y%m%d"):
                continue
            for e in v.iter():
                if e.tag in ("ALLLEDGERENTRIES.LIST", "LEDGERENTRIES.LIST", "ACCOUNTINGALLOCATIONS.LIST"):
                    tot[parent.get(e.findtext("LEDGERNAME"))] += -float(e.findtext("AMOUNT"))
        sales = -tot["Sales Accounts"]
        indirect = tot["Employee Costs"] + tot["Office & Admin"] + tot["Finance Costs"]
        net = sales - tot["Purchase Accounts"] - tot["Direct Expenses"] - indirect - tot["Indirect Incomes"]
        self.assertAlmostEqual(sum(self.B["pl"]["sales"]), sales, places=2)
        self.assertAlmostEqual(self.B["profit_ytd"], net, places=2)

    def test_ageing_ties_to_ledgers(self):
        self.assertAlmostEqual(sum(self.B["ar"]["buckets"].values()), self.B["wc"]["receivables"][-1], places=2)
        self.assertAlmostEqual(sum(self.B["ap"]["buckets"].values()), self.B["wc"]["payables"][-1], places=2)

    def test_outputs_written(self):
        html = build_dashboard(self.B, os.path.join(self.tmp, "d.html"))
        xl = build_workbook(self.B, os.path.join(self.tmp, "d.xlsx"))
        self.assertGreater(os.path.getsize(html), 10000)
        self.assertGreater(os.path.getsize(xl), 10000)


if __name__ == "__main__":
    unittest.main()
