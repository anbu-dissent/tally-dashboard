"""Data quality checks.

Every check returns the same shape so the app, the dashboard and the workbook
can show it the same way:

  id, category, title, severity, status, value, why, fix, detail{cols, rows}

severity: critical (numbers cannot be trusted if this fails)
          warning  (numbers are usable, but a specific view is affected)
          info     (worth knowing; not an error)
status:   pass | fail | info | skipped

The verdict is "Not reliable" if any critical check fails, "Review before use"
if any warning fails, otherwise "Clean".
"""
import collections
import datetime as dt

MAX_ROWS = 300
CATEGORIES = [
    ("files", "Files and coverage"),
    ("opening", "Opening position"),
    ("integrity", "Transaction integrity"),
    ("closing", "Closing reconciliation with Tally"),
    ("parties", "Receivables and payables"),
    ("cash", "Cash and bank"),
    ("masters", "Masters and classification"),
]


def _r(x):
    return round(x, 2) if isinstance(x, float) else x


def _fmt(x):
    return f"{x:,.2f}"


class Checks:
    def __init__(self):
        self.items = []

    def add(self, id, category, title, severity, ok, value, why, fix, cols=None, rows=None, status=None):
        rows = rows or []
        self.items.append({
            "id": id, "category": category, "title": title, "severity": severity,
            "status": status or ("pass" if ok else ("info" if severity == "info" else "fail")),
            "value": value, "why": why, "fix": fix,
            "detail": {"cols": cols or [], "rows": [[_r(c) if not isinstance(c, dt.date) else c.isoformat() for c in r] for r in rows[:MAX_ROWS]],
                       "total_rows": len(rows)},
        })


def run_checks(B, T, M, MC):
    C = Checks()
    LM, TB, V, gl = B["_ledger_meta"], B["_tb"], B["_vouchers"], B["_gl"]
    as_at, fy0 = B["_as_at"], B["_fy0"]
    included = B["_included"]
    companies = B.get("_companies") or {}

    # ------------------------------------------------------------ files
    names = {k: v for k, v in companies.items() if v}
    distinct = sorted({n for v in names.values() for n in v.split(" / ")})
    C.add("company_match", "files", "Same company in every file", "critical", len(distinct) <= 1,
          " / ".join(distinct) or "not stated in exports",
          "Mixing exports from two companies gives numbers that belong to neither.",
          "Open the right company in Tally and export all files again.",
          ["File", "Company"], [[k, v] for k, v in names.items()])

    C.add("closing_loaded", "files", "Closing masters loaded", "warning", bool(MC),
          "yes" if MC else "no",
          "Without Tally's own closing balances the tool cannot prove its numbers match Tally. Everything else still works.",
          "Export masters a second time with 'Closing balance as on' = your as-at date and load it as Closing masters.")

    last = dt.date.fromisoformat(B["last_voucher"])
    gap = (as_at - last).days
    C.add("coverage_end", "files", "Transactions run up to the as-at date", "warning", gap <= 7,
          f"last voucher {last:%d-%b-%Y}, as-at {as_at:%d-%b-%Y}" + (" (as-at taken from last voucher)" if B.get("_as_at_source") != "given" else ""),
          "If the transactions export stops before the as-at date, recent receipts, payments and bills are missing and "
          "balances look stale.",
          "Re-export Transactions with the period ending on the as-at date, or set the as-at date to the last day exported.")

    per_month = collections.Counter(V[v].get("DATE", "")[:6] for v in included)
    empty = [m for m in B["months"] if per_month.get(m.replace("-", ""), 0) == 0]
    C.add("empty_months", "files", "Every month has vouchers", "warning", not empty,
          f"{len(empty)} empty month(s)" if empty else "all months have entries",
          "A month with no entries usually means the export period was wrong or books are not yet written for that month.",
          "Check the export period, or accept that books for those months are pending.",
          ["Month"], [[m] for m in empty])

    reasons = collections.Counter(e[4] for e in B["_excluded"])
    C.add("left_out", "files", "Vouchers left out of the figures", "info", True,
          ", ".join(f"{n} {r}" for r, n in reasons.most_common()) or "none",
          "Cancelled, optional, order, memo and post-dated vouchers do not belong in the books. They are listed so you can "
          "see nothing real was dropped.",
          "If a real voucher is listed, see 'Voucher types' below; force a type in with include_voucher_types in settings.",
          ["Voucher id", "Date", "Type", "Number", "Reason"], [list(e) for e in B["_excluded"]], status="info")

    out_fy = [e for e in B["_excluded"] if e[4] in ("before FY start", "after FY end")]
    C.add("fy_range", "files", "All vouchers fall in the financial year", "warning", not out_fy,
          f"{len(out_fy)} voucher(s) outside {B['fy_start']} to {B['fy_end']} (year taken from {B.get('_fy_source')})" if out_fy
          else f"FY {B['fy_start']} to {B['fy_end']} (taken from {B.get('_fy_source')})",
          "Only one financial year is analysed. Vouchers from another year are left out; if the year was picked wrongly, real "
          "vouchers would be left out instead.",
          "Export one FY at a time, or set the FY start in step 2 / fy_start in settings.",
          ["Voucher id", "Date", "Type", "Number", "Reason"], [list(e) for e in out_fy])
    un = B.get("_unparsed", [])
    C.add("amounts_unread", "integrity", "Every amount could be read", "critical", not un, f"{len(un)} amount(s) unreadable",
          "An amount the tool cannot read is taken as zero, which silently drops a posting.",
          "Report the amount format as a GitHub issue (the text only, no names).", ["Amount text as exported"], [[u] for u in un[:300]])

    vts = B.get("_vtypes", [])
    out_types = [t for t in vts if t["treated_as"] == "left out"]
    C.add("voucher_types", "files", "How each voucher type was treated", "info", True,
          f"{len(vts)} type(s): {sum(1 for t in vts if t['treated_as'] == 'included')} included, {len(out_types)} left out",
          "Custom voucher types (e.g. 'GST Service', 'Tax Invoice') are traced to Tally's predefined type through the voucher "
          "type master. Only orders, delivery/receipt notes, stock journals, memorandum, reversing journals and attendance "
          "are left out; every other type, however it is named, is counted.",
          "If a type is treated wrongly, add its name to include_voucher_types or exclude_voucher_types in settings.",
          ["Voucher type", "Traced to", "How", "Treated as", "Vouchers used", "Vouchers left out", "Value left out"],
          [[t["type"], t["base"], t["how"], t["treated_as"], t["used"], t["left_out"], round(t["amount_left_out"], 2)] for t in vts],
          status="info")
    guessed = [t for t in vts if t["how"] == "name only"]
    guessed_value = any(t["amount_left_out"] >= 1 or t["used"] for t in guessed)
    C.add("voucher_type_master", "files", "Every voucher type is found in the masters export",
          "critical" if guessed_value else "warning", not guessed,
          f"{len(guessed)} type(s) judged by name only" if guessed else "all traced",
          "Without the voucher type master the tool can only judge a type by its name. A custom type named like an order or a "
          "note could then be counted or dropped wrongly.",
          "Re-export the masters with Type of master = All Masters (it includes voucher types).",
          ["Voucher type", "Treated as", "Vouchers"], [[t["type"], t["treated_as"], t["used"] + t["left_out"]] for t in guessed])
    big_out = [t for t in out_types if t["how"] != "voucher type master" and t["amount_left_out"] >= 1]
    C.add("left_out_with_value", "files", "No voucher type with posted amounts is left out on a guess", "warning", not big_out,
          f"{len(big_out)} type(s), {_fmt(sum(t['amount_left_out'] for t in big_out))}" if big_out else "none",
          "A voucher type left out by name or by a setting, whose vouchers carry ledger amounts, may be real business that is "
          "missing from the figures.",
          "Confirm in Tally whether these vouchers affect the books; use include_voucher_types if they do.",
          ["Voucher type", "How decided", "Vouchers", "Value"], [[t["type"], t["how"], t["left_out"], round(t["amount_left_out"], 2)] for t in big_out])

    # ------------------------------------------------------------ opening
    open_sum = sum(mt["opening"] for mt in LM.values())
    stock_open = B["_opening_stock"] if B["_stock_from_items"] else 0.0
    diff = open_sum + stock_open
    accepted = float((B.get("_cfg") or {}).get("accept_opening_difference") or 0)
    has_fx = any(mt.get("opening_text") and ("@" in mt["opening_text"] or "=" in mt["opening_text"]) for mt in LM.values())
    ok_open = abs(diff) < 1 or (accepted and abs(diff - accepted) < 1)
    C.add("opening_balanced", "opening", "Opening trial balance nets to zero", "critical" if not has_fx else "warning", ok_open,
          _fmt(diff) + (" (accepted in settings)" if accepted and ok_open and abs(diff) >= 1 else "")
          + (" - compare with 'Unadjusted Forex Gain/Loss' or 'Difference in opening balances' in Tally's Balance Sheet" if has_fx and not ok_open else ""),
          "Opening balances are the base for every closing balance. A difference here flows into the balance sheet. When "
          "ledgers carry foreign-currency openings, Tally shows the rupee rounding of those as a separate Balance Sheet line "
          "('Unadjusted Forex Gain/Loss') that is not a ledger, so the export cannot net to zero by itself.",
          "Export the opening masters with 'Export closing balance as opening balance' = Yes and 'Closing balance as on' = "
          "the day before the FY starts (e.g. 31-Mar-26). Compare with Tally's 'Difference in opening balances' and "
          "'Unadjusted Forex Gain/Loss'. If the amount equals one of those, set accept_opening_difference in settings to that amount.",
          ["Item", "Amount (Dr + / Cr -)"],
          [["Ledger openings", open_sum], ["Opening stock (stock items)", stock_open], ["Difference", diff]])

    fx = [[n, mt["parent"], mt["opening_text"], mt["opening"]] for n, mt in LM.items()
          if mt.get("opening_text") and ("@" in mt["opening_text"] or "=" in mt["opening_text"])]
    C.add("forex_openings", "opening", "Opening balances in foreign currency", "warning", not fx,
          f"{len(fx)} ledger(s)",
          "Forex openings are converted at the rate stored in Tally. A wrong stored rate shows up as an opening difference.",
          "Check the rate on these ledgers in Tally. Revalue or correct the opening if the rupee value is wrong.",
          ["Ledger", "Group", "Tally value", "Rupee value used"], fx)

    moved = B["_pl_moved"]
    C.add("pl_openings", "opening", "Income and expense ledgers open at zero", "warning", not moved,
          f"{len(moved)} ledger(s) had an opening; moved to Profit & Loss A/c" if moved else "all zero",
          "Income and expense ledgers start every year at zero. An opening on them means the opening masters were exported "
          "as on the wrong date or without 'closing balance as opening balance'.",
          "Re-export the opening masters as on the day before the FY starts with 'Export closing balance as opening balance' = Yes.",
          ["Ledger", "Opening (Dr + / Cr -)"], [list(m) for m in moved])

    ob_bills = collections.defaultdict(float)
    for led, ref, btype, d, amt, src in B["_bills"]:
        if src == "master":
            ob_bills[led] += amt
    bad = []
    for n, mt in LM.items():
        if mt["bucket"] in ("debtors", "creditors") and mt["billwise"]:
            if abs(mt["opening"] - ob_bills.get(n, 0.0)) >= 1:
                bad.append([n, mt["opening"], ob_bills.get(n, 0.0), mt["opening"] - ob_bills.get(n, 0.0)])
    C.add("opening_bills", "opening", "Opening bills add up to opening balances", "warning", not bad,
          f"{len(bad)} part(y/ies) differ" if bad else "all tie",
          "Ageing starts from the opening bills. If they do not add up to the party balance, the gap has no date and "
          "lands in 'unallocated'.",
          "In Tally, open the party ledger master and correct the bill-wise opening details so they total the opening balance.",
          ["Party", "Opening balance", "Opening bills", "Gap"], sorted(bad, key=lambda r: -abs(r[3])))

    new = B["_new_in_year"]
    C.add("new_ledgers", "opening", "Ledgers created during the year", "info", True, f"{len(new)} ledger(s)",
          "Ledgers that exist only in the closing masters were created after the opening date. Their opening is taken as zero.",
          "Nothing to do unless one of them should have had an opening balance.", ["Ledger"], [[n] for n in new], status="info")

    # ------------------------------------------------------------ integrity
    ub = B["_unbalanced"]
    C.add("unbalanced", "integrity", "Every voucher balances (debit = credit)", "critical", not ub, f"{len(ub)} voucher(s)",
          "An unbalanced voucher means part of it was not read, so ledger totals are wrong.",
          "Open these vouchers in Tally. If they look fine there, report the voucher layout as a GitHub issue (no data).",
          ["Voucher id", "Date", "Type", "Number", "Dr - Cr"], [list(u) for u in ub])

    dr = sum(x["dr"] for x in gl if x["dr"] > 0)
    cr = -sum(x["dr"] for x in gl if x["dr"] < 0)
    C.add("dr_cr", "integrity", "Total debits equal total credits", "critical", abs(dr - cr) < 1, _fmt(dr - cr),
          "The basic double-entry test across the whole year.", "Follows from the unbalanced vouchers check.",
          ["Total debit", "Total credit"], [[dr, cr]])

    missing = [[n, round(TB[n]["dr"], 2), round(TB[n]["cr"], 2)] for n, mt in LM.items() if mt["bucket"] == "unknown"]
    C.add("missing_ledgers", "integrity", "Every ledger in vouchers exists in masters", "critical", not missing,
          f"{len(missing)} ledger(s)",
          "A ledger missing from masters cannot be placed in the P&L or balance sheet.",
          "Export 'All Masters' (not accounting masters only), after all ledgers are created. Loading closing masters also fixes this.",
          ["Ledger", "Debit", "Credit"], missing)

    seen = collections.defaultdict(list)
    for vid in included:
        v = V[vid]
        no = (v.get("VOUCHERNUMBER") or "").strip()
        if no:
            seen[(v.get("VOUCHERTYPENAME") or "", no)].append(vid)
    dups = [[t, n, len(ids), ", ".join(V[i].get("DATE", "") for i in ids)] for (t, n), ids in seen.items() if len(ids) > 1]
    C.add("dup_numbers", "integrity", "Voucher numbers are unique within each voucher type", "warning", not dups,
          f"{len(dups)} duplicate number(s)",
          "Duplicate invoice numbers are a GST and audit problem, and often mean the same bill was entered twice.",
          "Check each pair in Tally. Delete the duplicate or renumber; consider automatic numbering with prevent-duplicates.",
          ["Voucher type", "Number", "Count", "Dates"], dups)

    C.add("fallback", "integrity", "Vouchers stored in two views read once", "info", True, str(B["_fallback"]),
          "Some vouchers carry the same postings twice (accounting view and invoice view). The tool uses one complete, "
          "balanced set so nothing is counted twice.", "Nothing to do; listed for transparency.", status="info")

    # ------------------------------------------------------------ closing reconciliation
    R = B["_recon"]
    if not R:
        for id_, title in [("closing_ledgers", "Ledger closing balances match Tally"), ("closing_profit", "Profit matches Tally")]:
            C.add(id_, "closing", title, "critical", True, "not checked (no closing masters)",
                  "This is the strongest test: opening + every voucher must equal Tally's own closing balance.",
                  "Load the closing masters export to run it.", status="skipped")
    else:
        moved = [r for r in R["rows"] if (r["debit"] or r["credit"]) and r["class"] not in ("pl_ac", "stock")]
        same = [r for r in moved if abs(r["tally_closing"] - r["opening"]) < 1]
        stale = len(moved) >= 5 and len(same) / len(moved) >= 0.9
        C.add("closing_same_as_opening", "closing", "Closing masters differ from opening masters where entries were made",
              "critical", not stale, f"{len(same)} of {len(moved)} ledgers with entries show no change in Tally's closing",
              "If ledgers that had entries this year close exactly where they opened, the closing masters were exported for the "
              "opening date (or with 'Export closing balance as opening balance' = No).",
              "Re-export the closing masters with 'Closing balance as on' = your as-at date and closing-as-opening = Yes.",
              ["Ledger", "Opening", "Debit", "Credit", "Tally closing"],
              [[r["ledger"], r["opening"], r["debit"], r["credit"], r["tally_closing"]] for r in same] if stale else [])
        dormant = [r for r in R["rows"] if r["debit"] == 0 and r["credit"] == 0 and r["class"] != "pl_ac" and not r["note"]]
        dmis = [r for r in dormant if abs(r["tally_closing"] - r["opening"]) >= 1]
        bad_export = len(dormant) >= 5 and len(dmis) / len(dormant) > 0.10
        C.add("closing_export_shape", "closing", "Opening and closing masters agree on ledgers with no entries", "critical",
              not dmis,
              f"{len(dmis)} of {len(dormant)} untouched ledgers differ" + (" - the closing masters do not look like closing balances" if bad_export else ""),
              "A ledger with no entries this year must close where it opened. If many of them differ, one masters file was "
              "exported with the wrong settings, and every closing comparison after this is meaningless until it is re-exported.",
              "Most likely the closing masters were exported with 'Export closing balance as opening balance' = No (that gives "
              "the balances at the start of the books, not closing balances), or with a different 'Closing balance as on' date. "
              "Re-export both masters files with 'Export closing balance as opening balance' = Yes: opening as on the day before "
              "the FY starts, closing as on your as-at date. If only a few ledgers differ, entries were probably changed between exports.",
              ["Ledger", "Class", "Group", "Opening (opening masters)", "Closing (closing masters)", "Difference"],
              [[r["ledger"], r["class"], r["group"], r["opening"], r["tally_closing"], round(r["tally_closing"] - r["opening"], 2)]
               for r in sorted(dmis, key=lambda r: -abs(r["tally_closing"] - r["opening"]))])
        mm = R["mismatched"]
        C.add("closing_ledgers", "closing", "Ledger closing balances match Tally", "critical", not mm,
              f"{len(mm)} of {len(R['rows'])} ledger(s) differ, total gap {_fmt(sum(abs(r['difference']) for r in mm))}" if mm
              else f"all {len(R['rows'])} ledgers match",
              "Opening balance + every debit and credit in the year must equal the closing balance Tally reports. If this "
              "passes, every figure on the dashboard is consistent with Tally. Method: " + R["mode"] + ".",
              "Usual causes: closing masters exported for a different date than the as-at date; transactions export "
              "period shorter than the closing date; entries changed after exporting; forex revaluation. Export all three "
              "files together, for the same date.",
              ["Ledger", "Class", "Group", "Opening", "Debit", "Credit", "Computed closing", "Tally closing", "Difference", "Note"],
              [[r["ledger"], r["class"], r["group"], r["opening"], r["debit"], r["credit"], r["computed_closing"],
                r["tally_closing"], r["difference"], r["note"]] for r in sorted(mm, key=lambda r: -abs(r["difference"]))])
        # would a left-out voucher type close the gap? then Tally does count it
        gap0 = sum(abs(r["difference"]) for r in mm)
        hits = []
        for vt_, mv in (B.get("_exc_moves") or {}).items():
            if not mv or gap0 < 1:
                continue
            after = sum(abs(r["difference"] - mv.get(r["ledger"], 0.0)) for r in R["rows"] if r["class"] != "pl_ac")
            before = sum(abs(r["difference"]) for r in R["rows"] if r["class"] != "pl_ac")
            if before >= 1 and after < 0.1 * before:
                hits.append([vt_, round(before, 2), round(after, 2)])
        C.add("excluded_type_posts", "closing", "No left-out voucher type is counted by Tally", "critical", not hits,
              ", ".join(h[0] for h in hits) if hits else "none",
              "When adding a left-out voucher type's postings makes the closing balances agree with Tally, Tally treats that "
              "type as accounting and the figures are missing it.",
              "Add these types to include_voucher_types in settings and run again.",
              ["Voucher type", "Gap without it", "Gap with it"], hits)
        tp, op = R["tally_profit"], R["tool_profit"]
        ok = tp is not None and abs(tp - op) < 1
        C.add("closing_profit", "closing", "Profit matches Tally", "critical", ok,
              f"tool {_fmt(op)} vs Tally {_fmt(tp)}" if tp is not None else "could not derive Tally profit",
              "Net profit (after stock change) from the vouchers must equal the profit Tally carries into Profit & Loss A/c.",
              "If ledgers match but profit does not, the stock value is the usual cause: check closing stock in settings "
              "against Tally's Stock Summary.",
              ["Measure", "Amount"], [["Net profit per tool", op], ["Net profit per Tally", tp],
                                      ["Closing stock per Tally", R["closing_stock_tally"]], ["Opening stock", B["_opening_stock"]]])
        tot = R["tally_closing_total"] + ((R["closing_stock_tally"] or 0.0) if B["_stock_from_items"] else 0.0)
        C.add("closing_tb", "closing", "Tally's closing trial balance nets to zero", "warning", abs(tot) < 1, _fmt(tot),
              "If Tally's own closing balances do not net to zero, the difference is inside Tally (usually forex or an "
              "opening difference), not in this tool.",
              "Look at 'Difference in opening balances' and forex ledgers in Tally.")

    # ------------------------------------------------------------ parties
    for side, bucket, parties, sign_word in [("Receivables", "debtors", B["_ar_all"], "debit"),
                                             ("Payables", "creditors", B["_ap_all"], "credit")]:
        key = side.lower()
        bw = [p for p in parties if p["billwise"]]
        gaps = [[p["party"], p["outstanding"], round(p["outstanding"] - p["unallocated"], 2), p["unallocated"]]
                for p in bw if abs(p["unallocated"]) >= 1]
        tot_out = sum(abs(p["outstanding"]) for p in parties)
        tot_gap = sum(abs(g[3]) for g in gaps)
        C.add(f"{key}_billwise_gap", "parties", f"{side}: ledger balance vs bill-wise outstanding", "warning", not gaps,
              f"{len(gaps)} part(y/ies), gap {_fmt(tot_gap)} ({tot_gap / tot_out * 100:.1f}% of gross balances {_fmt(tot_out)})" if gaps and tot_out
              else (f"{len(gaps)} part(y/ies)" if gaps else "every party ties to its bills"),
              "Ageing is only as good as bill-wise allocation. Any part of a party balance not tied to a bill (On Account, "
              "unadjusted advance, receipt not matched to an invoice) has no age and sits in 'unallocated'. This is the gap "
              "between what the ledger says and what the ageing can explain.",
              "In Tally, open each party's Bills Outstanding and adjust On Account and unmatched receipts/payments "
              "against the right invoices (Agst Ref).",
              ["Party", "Ledger balance", "Allocated to bills", "Unallocated gap"], sorted(gaps, key=lambda g: -abs(g[3])))

        nbw = [[p["party"], p["outstanding"]] for p in parties if not p["billwise"] and abs(p["outstanding"]) >= 1]
        C.add(f"{key}_not_billwise", "parties", f"{side}: party ledgers without bill-wise details", "warning", not nbw,
              f"{len(nbw)} part(y/ies), {_fmt(sum(r[1] for r in nbw))}",
              "Ledgers with bill-wise switched off cannot be aged at all; their whole balance is 'unallocated'.",
              "Enable 'Maintain balances bill-by-bill' on these ledgers in Tally and allocate the open amounts.",
              ["Party", "Outstanding"], sorted(nbw, key=lambda r: -abs(r[1])))

        wrong = [[p["party"], p["outstanding"]] for p in parties if p["outstanding"] <= -1]
        C.add(f"{key}_reverse_balance", "parties",
              f"{side}: parties with a {'credit' if bucket == 'debtors' else 'debit'} balance", "info", not wrong,
              f"{len(wrong)} part(y/ies), {_fmt(sum(r[1] for r in wrong))}",
              "Usually customer advances or vendor advances, which is fine. Sometimes a receipt or payment posted to the wrong party.",
              "Confirm each is a genuine advance; reclassify or correct the posting if not.",
              ["Party", "Balance (opposite side)"], sorted(wrong, key=lambda r: r[1]))

        if bucket == "debtors":
            old = [[p["party"], p["outstanding"], p["buckets"].get(">365", 0.0)] for p in parties if p["buckets"].get(">365", 0.0) >= 1]
            C.add("receivables_over_365", "parties", "Receivables older than one year", "info", not old,
                  f"{len(old)} part(y/ies), {_fmt(sum(r[2] for r in old))}",
                  "Debts over a year old are candidates for provisioning or write-off, and lenders usually exclude them from "
                  "drawing power.", "Review recoverability; provide or write off where needed.",
                  ["Party", "Outstanding", "Over 365 days"], sorted(old, key=lambda r: -r[2]))

    # orphan and duplicate references (computed bill-wise)
    cb = B["_computed_bills"]
    orphan = [[led, ref, round(rec["amount"], 2)] for (led, ref), rec in cb.items()
              if ref not in ("(On Account)", "(no ref)") and abs(rec["amount"]) >= 1
              and rec["types"] and all(t.lower().startswith("agst") for t in rec["types"])
              and LM.get(led, {}).get("bucket") in ("debtors", "creditors")]
    C.add("orphan_refs", "parties", "Agst Ref entries point to an existing bill", "warning", not orphan,
          f"{len(orphan)} reference(s)",
          "An 'Agst Ref' to a bill that was never raised (and is not in the opening bills) leaves a phantom bill in the ageing.",
          "Correct the reference in the receipt/payment, or add the missing bill to the party's opening bill-wise details.",
          ["Party", "Bill reference", "Net amount"], orphan)

    newref = collections.Counter((led, ref) for led, ref, t, d, a, s in B["_bills"] if t.lower() == "new ref")
    dupref = [[led, ref, n] for (led, ref), n in newref.items() if n > 1 and LM.get(led, {}).get("bucket") in ("debtors", "creditors")]
    C.add("dup_refs", "parties", "Each bill reference is raised once", "warning", not dupref, f"{len(dupref)} reference(s)",
          "The same New Ref twice on one party merges two invoices into one bill and distorts ageing; it can also be a "
          "duplicate entry.", "Rename one of the references in Tally, or delete the duplicate voucher.",
          ["Party", "Bill reference", "Times raised"], dupref)

    tbills = B["_tally_bills"]
    if tbills is None:
        C.add("bills_vs_tally", "parties", "Bill-wise outstanding matches Tally", "warning", True,
              "not checked (no closing masters)", "Compares every open bill with Tally's own bill-wise closing.",
              "Load closing masters.", status="skipped")
    else:
        keys = {k for k in set(cb) | set(tbills) if k[1] != "(On Account)" and LM.get(k[0], {}).get("bucket") in ("debtors", "creditors")}
        mis = []
        for k in keys:
            a = cb.get(k, {"amount": 0.0})["amount"]
            b = tbills.get(k, {"amount": 0.0})["amount"]
            if abs(a - b) >= 1:
                mis.append([k[0], k[1], round(a, 2), round(b, 2), round(b - a, 2)])
        C.add("bills_vs_tally", "parties", "Bill-wise outstanding matches Tally", "warning", not mis,
              f"{len(mis)} bill(s) differ" if mis else "every open bill matches",
              "Confirms the tool reads bill allocations the way Tally does. The dashboard ageing uses Tally's own closing "
              "bills when closing masters are loaded, so this mainly flags export timing issues.",
              "Re-export all files for the same date. If differences remain, report the pattern as a GitHub issue.",
              ["Party", "Bill", "Computed", "Tally", "Difference"], sorted(mis, key=lambda r: -abs(r[4])))

    # ------------------------------------------------------------ cash and bank
    cash_ledgers = [n for n, mt in LM.items() if mt["bucket"] == "cash"]
    neg = []
    for n in cash_ledgers:
        bal = LM[n]["opening"]
        daily = collections.defaultdict(float)
        for x in gl:
            if x["ledger"] == n:
                daily[x["date"]] += x["dr"]
        for d in sorted(daily):
            bal += daily[d]
            if bal < -0.5:
                neg.append([n, d, round(bal, 2)])
    C.add("negative_cash", "cash", "Cash-in-hand never goes negative", "warning", not neg,
          f"{len(neg)} day(s) across {len({r[0] for r in neg})} ledger(s)" if neg else "never negative",
          "Physical cash cannot be negative. A negative day means a receipt was entered late or a payment was booked to cash "
          "by mistake. Auditors and tax officers look for this.",
          "Check entries around these dates: back-date the cash receipt / withdrawal, or move the payment to the bank ledger.",
          ["Cash ledger", "Date", "Closing balance that day"], neg)

    vbase = B.get("_vbase", {})
    jv = []
    for vid, xs in B["_per_v"].items():
        if "journal" in (vbase.get(vid) or "").lower() and any(LM[x["ledger"]]["bucket"] in ("bank", "cash") for x in xs):
            v = V[vid]
            jv.append([vid, v.get("DATE"), v.get("VOUCHERTYPENAME"), v.get("VOUCHERNUMBER"),
                       ", ".join(sorted({x["ledger"] for x in xs if LM[x["ledger"]]["bucket"] in ("bank", "cash")}))])
    C.add("journal_bank", "cash", "Bank and cash moved only through payment, receipt or contra", "info", not jv,
          f"{len(jv)} journal(s)",
          "Bank and cash entries in journals are easy to miss in bank reconciliation and cash flow review.",
          "Re-enter as Payment / Receipt / Contra where possible.", ["Voucher id", "Date", "Type", "Number", "Bank/cash ledger"], jv)

    susp = [[n, round(TB[n]["closing"], 2)] for n, mt in LM.items() if mt["bucket"] == "suspense" and abs(TB.get(n, {}).get("closing", 0)) >= 1]
    C.add("suspense", "cash", "Suspense account is clear", "warning", not susp, _fmt(sum(r[1] for r in susp)) if susp else "nil",
          "A balance in suspense is an entry nobody has classified yet; the P&L or balance sheet is short by that amount.",
          "Identify and reclassify the entries before reporting.", ["Ledger", "Closing"], susp)

    # ------------------------------------------------------------ masters
    active = {x["ledger"] for x in gl} | {n for n, mt in LM.items() if abs(mt["opening"]) >= 1}
    fb = [[n, LM[n]["parent"], LM[n]["primary"], LM[n]["bucket"]] for n in sorted(active) if LM[n]["classified_by"] == "fallback"]
    C.add("unclassified", "masters", "Every ledger maps to a predefined Tally group", "warning", not fb, f"{len(fb)} ledger(s)",
          "Ledgers under a primary group you created (not one of Tally's predefined groups) are placed in 'other balance "
          "sheet items' and may be missing from receivables, cash or the P&L.",
          "Add the group to group_map in settings (e.g. {\"Promoter Funds\": \"loans\"}), or move it under the right predefined group in Tally.",
          ["Ledger", "Group", "Primary group", "Placed as"], fb)
    flags = [[n, LM[n]["parent"], LM[n]["bucket"]] for n in sorted(active) if LM[n]["classified_by"] == "group flags"]
    C.add("flag_classified", "masters", "Ledgers placed using group nature flags", "info", not flags, f"{len(flags)} ledger(s)",
          "These sit under a custom primary group marked as income/expense; the tool used Tally's nature flags to place them.",
          "Confirm the placement; override with group_map if needed.", ["Ledger", "Group", "Placed as"], flags)

    party_active = {x["ledger"] for x in gl if LM[x["ledger"]]["bucket"] in ("debtors", "creditors")}
    nogst = [[n, LM[n]["bucket"], round(TB[n]["closing"], 2)] for n in sorted(party_active) if not LM[n]["gstin"]]
    C.add("party_gstin", "masters", "Active parties have a GSTIN in masters", "info", not nogst, f"{len(nogst)} part(y/ies)",
          "Unregistered parties are normal (exports, small vendors, individuals). For registered ones, a missing GSTIN "
          "costs input credit and breaks GSTR reconciliation.", "Update GSTIN in the party master where the party is registered.",
          ["Party", "Type", "Closing balance"], nogst)

    no_narr = [vid for vid in included if not (V[vid].get("NARRATION") or "").strip()]
    pct = len(no_narr) / len(included) * 100 if included else 0
    C.add("narration", "masters", "Vouchers carry a narration", "info", pct < 10, f"{len(no_narr)} voucher(s), {pct:.0f}%",
          "Narrations are the audit trail. Journals without them are the first thing an auditor questions.",
          "Make narration mandatory for journals in your team's SOP.",
          ["Voucher id", "Date", "Type", "Number"], [[v, V[v].get("DATE"), V[v].get("VOUCHERTYPENAME"), V[v].get("VOUCHERNUMBER")]
                                                    for v in no_narr if "journal" in (vbase.get(v) or "").lower()] or
          [[v, V[v].get("DATE"), V[v].get("VOUCHERTYPENAME"), V[v].get("VOUCHERNUMBER")] for v in no_narr])

    rg = B.get("_regrouped", [])
    C.add("ledger_regrouped", "masters", "Ledgers kept their group during the year", "warning", not rg, f"{len(rg)} ledger(s) moved",
          "A ledger moved to another group mid-year changes where its whole year sits. The tool follows the current grouping, "
          "as Tally's own reports do.", "Confirm the moves were intended.",
          ["Ledger", "Group at opening", "Group now"], [list(x) for x in rg])
    rn = B.get("_renamed", [])
    nf = B.get("_name_fixes", {})
    C.add("ledger_renamed", "masters", "Ledger names match across files", "info", not rn and not nf,
          f"{len(rn)} renamed (matched by GUID), {len(nf)} matched ignoring case/spacing",
          "Ledgers renamed during the year are matched to their opening balance through Tally's GUID; names that differ only "
          "in case or spacing are matched too.", "Nothing to do; listed for transparency.",
          ["Name in one file", "Name used", "How"], [[a, b, "renamed (GUID)"] for a, b in rn] + [[a, b, "case/spacing"] for (a, b) in nf])
    raw = B.get("_led_raw", {})
    act = {x["ledger"] for x in gl}
    partyish = []
    for n in sorted(act):
        mt = LM.get(n, {})
        if mt.get("bucket") in ("debtors", "creditors", "taxes", "bank", "bank_od", "cash", "unknown"):
            continue
        r = raw.get(n, {})
        why = [w for w, c in [("bill-wise on", mt.get("billwise")), ("has GSTIN", mt.get("gstin")),
                              ("bank details", any("IFSC" in k.upper() or "BANKACC" in k.upper() for k in r))] if c]
        if why:
            partyish.append([n, mt.get("parent"), mt.get("bucket"), ", ".join(why)])
    C.add("party_like", "masters", "Customer, vendor and bank ledgers sit in the right groups", "warning", not partyish,
          f"{len(partyish)} ledger(s) look misplaced" if partyish else "none",
          "A ledger with bill-wise details, a GSTIN or bank details usually belongs under Sundry Debtors/Creditors or Bank "
          "Accounts. Elsewhere it is missing from receivables, payables, ageing or cash. Some are legitimate (advances, deposits).",
          "Move the ledger in Tally, or map it with ledger_map / group_map in settings.",
          ["Ledger", "Group", "Placed as", "Why it looks like a party/bank"], partyish)
    C.add("pl_ac", "masters", "Profit & Loss A/c identified", "info", bool(B.get("_pl_ac_name")),
          B.get("_pl_ac_name") or "not found", "Prior-year profit sits in this ledger; it is used for the profit check.",
          "If it was renamed and not found, add it to ledger_map as pl_ac.", status="info")

    # ------------------------------------------------------------ verdict
    items = C.items
    crit = [c for c in items if c["severity"] == "critical" and c["status"] == "fail"]
    warn = [c for c in items if c["severity"] == "warning" and c["status"] == "fail"]
    if crit:
        verdict = {"level": "fail", "label": "Not reliable", "text": f"{len(crit)} critical check(s) failed. Fix these before using the numbers."}
    elif warn:
        proven = B["files"]["closing_masters"]
        verdict = {"level": "warn", "label": "Review before use",
                   "text": (f"Books tie out with Tally. " if proven else "Internally consistent. ")
                   + f"{len(warn)} warning(s) affect specific views (see below)."}
    else:
        verdict = {"level": "pass", "label": "Clean", "text": "All checks passed."}
    if not B["files"]["closing_masters"] and verdict["level"] != "fail":
        verdict["text"] += " Not proven against Tally: closing masters not loaded."
    B["checks"] = items
    B["check_categories"] = CATEGORIES
    B["verdict"] = verdict
    B["warnings"] = B.get("warnings", []) + [f"{c['title']}: {c['value']}" for c in crit + warn] + B.get("notes", [])
    return items
