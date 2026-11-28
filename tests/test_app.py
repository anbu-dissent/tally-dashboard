"""Point-of-failure tests for the desktop app shell (not the accounting)."""
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tallydash import app as A, parse as PR, pipeline as P  # noqa: E402

SAMPLE = os.path.join(ROOT, "sample")


class AppShell(unittest.TestCase):
    def test_sniff_reads_in_chunks(self):
        i = A._sniff(os.path.join(SAMPLE, "Transactions.xml"))
        self.assertEqual((i["first_date"], i["last_date"], i["vouchers"]), ("20260401", "20261215", 249))

    def test_locked_output_gets_a_new_name(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "x_data_pack.xlsx")
            open(f, "w").close()
            real, logs = open, []

            def locked(p, *a, **k):
                if p == f and a and a[0] == "ab":
                    raise PermissionError(13, "locked", p)
                return real(p, *a, **k)
            with mock.patch("builtins.open", locked):
                alt = P._free_name(f, logs.append)
            self.assertNotEqual(alt, f)
            self.assertTrue(alt.endswith(".xlsx") and logs)

    def test_parse_survives_killed_worker_processes(self):
        class Boom:
            def __init__(self, *a, **k): pass
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def submit(self, *a): raise PR.BrokenProcessPool("killed")
        logs = []
        with tempfile.TemporaryDirectory() as d, mock.patch.object(PR.cf, "ProcessPoolExecutor", Boom):
            T, M, MC, co = PR.parse_files(os.path.join(SAMPLE, "Transactions.xml"), os.path.join(SAMPLE, "Masters_Opening.xml"),
                                          d, 4, log=logs.append)
        self.assertEqual(len(T["VOUCHER"]["rows"]), 249)
        self.assertTrue(any("one part at a time" in x for x in logs))

    def test_watchdog_ignores_slow_heartbeat_but_honours_goodbye(self):
        import threading
        import time

        class H:
            stopped = False
            def shutdown(self): self.stopped = True
        h, real_sleep = H(), time.sleep
        A.LAST_PING.update(t=time.time() - 300, bye=None)      # five silent minutes: window minimised
        with mock.patch.object(A.time, "sleep", lambda s: real_sleep(0.01)):
            th = threading.Thread(target=A._watchdog, args=(h, 0.05, 1800), daemon=True)
            th.start()
            real_sleep(0.2)
            self.assertFalse(h.stopped)
            A.LAST_PING["bye"] = time.time()                     # window closed
            th.join(2)
        self.assertTrue(h.stopped)


if __name__ == "__main__":
    unittest.main()
