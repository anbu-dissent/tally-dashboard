"""Command line.

  python -m tallydash --txn data/Transactions.xml --masters data/Masters.xml
  python -m tallydash --txn ... --masters ... --config tallydash.json --as-at 2026-10-31 --out out

Run with no arguments to pick up data/Transactions.xml and data/Masters.xml.
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys
import time

from .dashboard import build_dashboard, public_data
from .excel import build_workbook, write_raw_csv_zip
from .model import build_books, load_config
from .parse import load_work, parse_files


def newest(pattern_list):
    hits = []
    for p in pattern_list:
        hits += glob.glob(p)
    return max(hits, key=os.path.getmtime) if hits else None


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tallydash", description="Tally XML exports to Excel data pack + offline dashboard")
    ap.add_argument("--txn", help="Transactions (vouchers) XML export. Default: newest data/Transactions*.xml or data/DayBook*.xml")
    ap.add_argument("--masters", help="Masters XML export (All Masters). Default: newest data/Master*.xml")
    ap.add_argument("--config", default="tallydash.json", help="Optional settings file (see config.example.json)")
    ap.add_argument("--as-at", help="YYYY-MM-DD. Default: today (or as_at in the config)")
    ap.add_argument("--out", default="out", help="Output folder (default: out)")
    ap.add_argument("--work", default=os.path.join("out", "_work"), help="Folder for parsed intermediate files")
    ap.add_argument("--shards", type=int, default=max(2, min(8, os.cpu_count() or 2)), help="Parallel parser processes")
    ap.add_argument("--reuse", action="store_true", help="Skip parsing and reuse the last parsed files (faster when only changing settings)")
    ap.add_argument("--no-excel", action="store_true", help="Only build the dashboard")
    ap.add_argument("--json", action="store_true", help="Also write dashboard_data.json")
    ap.add_argument("--open", action="store_true", help="Open the dashboard in the browser when done")
    a = ap.parse_args(argv)

    t0 = time.time()
    cfg = load_config(a.config)
    if a.reuse and os.path.exists(os.path.join(a.work, "txn.pkl")):
        T, M, company = load_work(a.work)
        print("Reusing parsed data from", a.work)
    else:
        txn = a.txn or newest(["data/Transactions*.xml", "data/DayBook*.xml", "data/Vouchers*.xml"])
        mas = a.masters or newest(["data/Master*.xml"])
        if not txn or not mas:
            sys.exit("Need both exports. Put Transactions.xml and Masters.xml in the data folder, or pass --txn and --masters.\n"
                     "How to export them from Tally: docs/01_export_from_tally.md")
        print("Transactions:", txn)
        print("Masters:     ", mas)
        T, M, company = parse_files(txn, mas, a.work, a.shards)

    as_at = dt.date.fromisoformat(a.as_at) if a.as_at else None
    B = build_books(T, M, company, cfg, as_at)
    os.makedirs(a.out, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", B["company"]).strip("_")[:40] or "Company"
    stem = f"{slug}_FY{B['fy_start'][:4]}-{B['fy_end'][2:4]}"

    html = build_dashboard(B, os.path.join(a.out, stem + "_dashboard.html"))
    print("Dashboard:   ", html)
    if not a.no_excel:
        xl = build_workbook(B, os.path.join(a.out, stem + "_data_pack.xlsx"))
        zp = write_raw_csv_zip(T, M, os.path.join(a.out, stem + "_raw_tables_csv.zip"))
        print("Workbook:    ", xl)
        print("Raw tables:  ", zp)
    if a.json:
        with open(os.path.join(a.out, stem + "_dashboard_data.json"), "w", encoding="utf-8") as f:
            json.dump(public_data(B), f, ensure_ascii=False, indent=1, default=str)

    print()
    print(f"{B['company']}: {B['fy_start']} to {B['as_at']}")
    for c in B["checks"]:
        print(f"  [{'OK' if c['ok'] else 'CHECK'}] {c['check']}: {c['value']:,}" if isinstance(c["value"], (int, float)) else c)
    k = B["kpi"]
    print(f"  Revenue {k['revenue']:,.2f} | Gross profit {k['gross_profit']:,.2f} | Net profit {k['net_profit']:,.2f}")
    for w in B["warnings"]:
        print("  WARNING:", w)
    print(f"Done in {time.time() - t0:.1f}s")
    if a.open:
        import webbrowser
        webbrowser.open("file://" + os.path.abspath(html))
    return 0


if __name__ == "__main__":
    sys.exit(main())
