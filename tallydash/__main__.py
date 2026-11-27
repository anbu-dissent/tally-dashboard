"""Entry point.

  python -m tallydash                 start the app in your browser (same as run.bat)
  python -m tallydash build ...       command line, no browser

Command line example:
  python -m tallydash build --opening data/Masters_Opening.xml --closing data/Masters_Closing.xml \\
                            --txn data/Transactions.xml --as-at 2027-03-31
"""
import argparse
import glob
import multiprocessing
import os
import sys
import time


def newest(patterns):
    hits = []
    for p in patterns:
        hits += glob.glob(p)
    return max(hits, key=os.path.getmtime) if hits else None


def build_cli(argv):
    from .pipeline import run
    ap = argparse.ArgumentParser(prog="tallydash build", description="Tally XML exports to data checks, Excel data pack and dashboard")
    ap.add_argument("--opening", "--masters", dest="opening", help="Opening masters XML (closing balance as opening, as on the day before FY start)")
    ap.add_argument("--closing", help="Closing masters XML (closing balance as on the as-at date). Recommended")
    ap.add_argument("--txn", help="Transactions XML for the FY up to the as-at date")
    ap.add_argument("--as-at", help="YYYY-MM-DD: the 'closing balance as on' date of the closing masters (default: last voucher date)")
    ap.add_argument("--config", default="tallydash.json")
    ap.add_argument("--out", default="out")
    ap.add_argument("--shards", type=int, default=max(2, min(8, os.cpu_count() or 2)))
    ap.add_argument("--reuse", action="store_true", help="Reuse parsed files from the last run (after changing settings only)")
    ap.add_argument("--no-excel", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    t0 = time.time()
    opening = a.opening or newest(["data/Masters_Opening*.xml", "data/Opening*.xml", "data/Master*.xml"])
    closing = a.closing or newest(["data/Masters_Closing*.xml", "data/Closing*.xml"])
    txn = a.txn or newest(["data/Transactions*.xml", "data/DayBook*.xml", "data/Vouchers*.xml"])
    if not a.reuse and (not opening or not txn):
        sys.exit("Need at least the opening masters and transactions exports. See docs/01_export_from_tally.md")
    if closing and opening and os.path.abspath(closing) == os.path.abspath(opening):
        closing = None
    for k, v in [("Opening masters", opening), ("Closing masters", closing or "(not given: closing check skipped)"), ("Transactions", txn)]:
        print(f"{k:16}: {v}")
    res = run(txn, opening, a.out, closing=closing, config_path=a.config, as_at=a.as_at, shards=a.shards,
              reuse=a.reuse, excel=not a.no_excel, write_json=a.json)
    B = res["books"]
    print()
    for k, v in res["files"].items():
        print(f"{k:10}: {v}")
    print(f"\n{B['company']}: {B['fy_start']} to {B['as_at']}")
    print(f"VERDICT: {B['verdict']['label']}. {B['verdict']['text']}\n")
    mark = {"pass": "PASS", "fail": "FAIL", "info": "info", "skipped": "skip"}
    for c in B["checks"]:
        print(f"  [{mark[c['status']]:4}] {c['severity'][:4]:4}  {c['title']}: {c['value']}")
    k = B["kpi"]
    print(f"\nRevenue {k['revenue']:,.2f} | Gross profit {k['gross_profit']:,.2f} | Net profit {k['net_profit']:,.2f}")
    print(f"Done in {time.time() - t0:.1f}s")
    return 0 if B["verdict"]["level"] != "fail" else 2


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "build":
        return build_cli(argv[1:])
    if argv and argv[0].startswith("--") and argv[0] not in ("--port", "--no-browser"):
        return build_cli(argv)            # old style: python -m tallydash --txn ... --masters ...
    from .app import serve
    ap = argparse.ArgumentParser(prog="tallydash")
    ap.add_argument("cmd", nargs="?", default="app")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    return serve(port=a.port, open_browser=not a.no_browser)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
