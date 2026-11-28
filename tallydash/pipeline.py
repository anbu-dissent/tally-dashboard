"""One function that does the whole job. Used by the app and the command line."""
import datetime as dt
import json
import os
import re

from .dashboard import build_dashboard, public_data
from .excel import build_workbook, write_raw_csv_zip
from .model import build_books, load_config
from .parse import load_work, parse_files


def _free_name(path, log):
    """The path itself, or a time-stamped sibling when the existing file is open in another program."""
    if not os.path.exists(path):
        return path
    try:
        with open(path, "ab"):
            return path
    except OSError:
        root, ext = os.path.splitext(path)
        alt = f"{root}_{dt.datetime.now():%H%M%S}{ext}"
        log(f"{os.path.basename(path)} is open in another program; writing {os.path.basename(alt)} instead.")
        return alt


def run(txn, masters, out, closing=None, config_path="tallydash.json", as_at=None, work=None, shards=4,
        reuse=False, excel=True, write_json=False, log=print, progress=None):
    """Returns {'books': B, 'files': {...}}. progress(stage_text, pct) is optional."""
    p = progress or (lambda *_: None)
    work = work or os.path.join(out, "_work")
    cfg = load_config(config_path)
    if reuse and os.path.exists(os.path.join(work, "txn.pkl")):
        p("Reusing parsed files", 10)
        T, M, MC, companies = load_work(work)
    else:
        stages = iter(range(5, 60, 9))
        T, M, MC, companies = parse_files(txn, masters, work, shards, log=log, closing_path=closing,
                                          progress=lambda s: p(s, next(stages, 55)))
    if isinstance(as_at, str) and as_at:
        as_at = dt.date.fromisoformat(as_at)
    p("Building books and running data checks", 65)
    company = next((v for v in companies.values() if v), "")
    B = build_books(T, M, company, cfg, as_at or None, MC=MC, companies=companies)
    os.makedirs(out, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", B["company"]).strip("_")[:40] or "Company"
    stem = f"{slug}_FY{B['fy_start'][:4]}-{B['fy_end'][2:4]}"
    files = {}
    p("Writing dashboard", 75)
    files["dashboard"] = build_dashboard(B, _free_name(os.path.join(out, stem + "_dashboard.html"), log))
    if excel:
        p("Writing Excel data pack", 82)
        files["workbook"] = build_workbook(B, _free_name(os.path.join(out, stem + "_data_pack.xlsx"), log))
        p("Writing raw CSV tables", 94)
        files["raw_csv"] = write_raw_csv_zip(T, M, _free_name(os.path.join(out, stem + "_raw_tables_csv.zip"), log), MC)
    if write_json:
        files["json"] = os.path.join(out, stem + "_dashboard_data.json")
        with open(files["json"], "w", encoding="utf-8") as f:
            json.dump(public_data(B), f, ensure_ascii=False, indent=1, default=str)
    p("Done", 100)
    return {"books": B, "files": files}


def summary(B):
    """Small, JSON-safe summary for the app."""
    return {
        "company": B["company"], "fy_start": B["fy_start"], "fy_end": B["fy_end"], "as_at": B["as_at"],
        "first_voucher": B["first_voucher"], "last_voucher": B["last_voucher"], "kpi": B["kpi"],
        "verdict": B["verdict"], "checks": B["checks"], "categories": B["check_categories"], "notes": B.get("notes", []),
        "vouchers": len(B["_vouchers"]), "used": len(B["_included"]), "closing_loaded": B["files"]["closing_masters"],
    }
