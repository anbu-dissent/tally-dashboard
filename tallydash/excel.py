"""Excel data pack built from the books. Totals are live formulas so an
accountant can trace every number back to GL_Lines."""
import csv
import io
import os
import zipfile

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L

from .model import d8

AF = lambda **k: Font(name="Arial", size=10, **k)
HF = Font(name="Arial", size=10, bold=True, color="FFFFFF")
HFILL = PatternFill("solid", start_color="1F3864")
BLUE = AF(color="0000FF")
BOLD = AF(bold=True)
TITLE = Font(name="Arial", size=14, bold=True)
NOTE = AF(italic=True, color="595959")
NUM = "#,##0.00;(#,##0.00);-"
DATE = "dd-mmm-yyyy"


def _sheet(wb, name, headers, widths):
    ws = wb.create_sheet(name)
    for j, h in enumerate(headers, 1):
        c = ws.cell(1, j, h)
        c.font = HF
        c.fill = HFILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.freeze_panes = "A2"
    for j, w in enumerate(widths, 1):
        ws.column_dimensions[L(j)].width = w
    return ws


def _fmt(ws, cols, f, n):
    for c in cols:
        for row in ws.iter_rows(min_row=2, max_row=n, min_col=c, max_col=c):
            row[0].number_format = f


def build_workbook(B, path):
    wb = Workbook()
    wb._named_styles["Normal"].font = AF()
    readme = wb.active
    readme.title = "README"
    chk = wb.create_sheet("Checks")
    LM, TB, V, gl, months = B["_ledger_meta"], B["_tb"], B["_vouchers"], B["_gl"], B["months"]

    # GL lines
    gw = _sheet(wb, "GL_Lines", ["VCH_ID", "DATE", "MONTH", "VOUCHER_TYPE", "VOUCHER_NO", "PARTY", "LEDGER", "PARENT_GROUP",
                                 "PRIMARY_GROUP", "CLASS", "DEBIT", "CREDIT", "NARRATION", "REFERENCE", "SOURCE", "GUID"],
                [8, 12, 9, 16, 12, 32, 40, 24, 24, 16, 15, 15, 50, 18, 20, 38])
    for x in gl:
        m = LM[x["ledger"]]
        gw.append([x["vid"], x["date"], x["month"], x["vtype"], x["vno"], x["party"], x["ledger"], m["parent"], m["primary"],
                   m["bucket"], x["dr"] if x["dr"] > 0 else 0, -x["dr"] if x["dr"] < 0 else 0, x["narration"], x["ref"], x["src"], x["guid"]])
    gN = len(gl) + 1
    _fmt(gw, [2], DATE, gN)
    _fmt(gw, [11, 12], NUM, gN)
    gw.auto_filter.ref = f"A1:P{gN}"

    # Trial balance
    tw = _sheet(wb, "Trial_Balance", ["LEDGER", "PARENT_GROUP", "PRIMARY_GROUP", "CLASS", "STATEMENT", "OPENING (Dr + / Cr -)", "DEBIT", "CREDIT", "CLOSING (Dr + / Cr -)"],
                [44, 26, 26, 16, 10, 20, 18, 18, 20])
    names = [n for n, t in TB.items() if abs(t["opening"]) > 0.004 or t["dr"] or t["cr"]]
    names.sort(key=lambda n: (LM[n]["statement"] != "BS", LM[n]["bucket"], LM[n]["parent"], n))
    for i, n in enumerate(names, 2):
        m = LM[n]
        tw.append([n, m["parent"], m["primary"], m["bucket"], m["statement"], round(TB[n]["opening"], 2),
                   f"=SUMIFS(GL_Lines!$K:$K,GL_Lines!$G:$G,$A{i})", f"=SUMIFS(GL_Lines!$L:$L,GL_Lines!$G:$G,$A{i})", f"=F{i}+G{i}-H{i}"])
        tw.cell(i, 6).font = BLUE
    tN = len(names) + 1
    tr = tN + 1
    tw.cell(tr, 1, "TOTAL").font = BOLD
    for c in "FGHI":
        tw[f"{c}{tr}"] = f"=SUM({c}2:{c}{tN})"
        tw[f"{c}{tr}"].font = BOLD
    _fmt(tw, [6, 7, 8, 9], NUM, tr)
    tw.auto_filter.ref = f"A1:I{tN}"
    tw.cell(tr + 2, 1, "Blue = opening balance from the Tally masters export. Debit/Credit are SUMIFS on GL_Lines.").font = NOTE

    # Monthly P&L
    mw = _sheet(wb, "Monthly_PnL", ["LINE", "CLASS"] + months + ["FY TO DATE"], [40, 14] + [14] * len(months) + [16])
    pl = B["pl"]
    order = [("Revenue from sales", "sales"), ("Direct income", "direct_inc"), ("Purchases", "purchases"),
             ("Direct expenses", "direct_exp"), ("Stock adjustment (closing - opening)", "stock_adj"),
             ("GROSS PROFIT", "gross_profit"), ("Other income", "indirect_inc"), ("Indirect expenses", "indirect_exp"),
             ("NET PROFIT", "net_profit")]
    r = 2
    for label, key in order:
        mw.cell(r, 1, label).font = BOLD if label.isupper() else AF()
        mw.cell(r, 2, key)
        for j, v in enumerate(pl[key], 3):
            mw.cell(r, j, v).number_format = NUM
        c = mw.cell(r, 3 + len(months), f"=SUM({L(3)}{r}:{L(2 + len(months))}{r})")
        c.number_format = NUM
        c.font = BOLD
        r += 1
    r += 1
    mw.cell(r, 1, "Detail by group / ledger").font = BOLD
    r += 1
    for line in B["pl_lines"]:
        mw.cell(r, 1, line["line"])
        mw.cell(r, 2, line["bucket"])
        for j, v in enumerate(line["values"], 3):
            mw.cell(r, j, v).number_format = NUM
        mw.cell(r, 3 + len(months), f"=SUM({L(3)}{r}:{L(2 + len(months))}{r})").number_format = NUM
        r += 1

    # Balance sheet summary
    bw = _sheet(wb, "BS_Summary", ["CLASS", "DESCRIPTION", "OPENING (Dr + / Cr -)", "CLOSING (Dr + / Cr -)"], [16, 44, 22, 22])
    for i, row in enumerate(B["bs"], 2):
        bw.append([row["bucket"], row["label"], f'=SUMIFS(Trial_Balance!$F:$F,Trial_Balance!$D:$D,$A{i},Trial_Balance!$E:$E,"BS")',
                   f'=SUMIFS(Trial_Balance!$I:$I,Trial_Balance!$D:$D,$A{i},Trial_Balance!$E:$E,"BS")'])
    n = len(B["bs"]) + 1
    bw.cell(n + 1, 2, "Current period profit (P&L ledgers, Cr -)").font = BOLD
    bw.cell(n + 1, 4, '=SUMIFS(Trial_Balance!$I:$I,Trial_Balance!$E:$E,"P&L")')
    bw.cell(n + 2, 2, "Total (should equal the opening difference, normally 0)").font = BOLD
    bw.cell(n + 2, 3, f"=SUM(C2:C{n})").font = BOLD
    bw.cell(n + 2, 4, f"=SUM(D2:D{n + 1})").font = BOLD
    _fmt(bw, [3, 4], NUM, n + 2)

    # Vouchers
    vw = _sheet(wb, "Vouchers", ["VCH_ID", "DATE", "VOUCHER_TYPE", "VOUCHER_NO", "PARTY", "REFERENCE", "NARRATION", "GUID", "DEBIT", "CREDIT", "DR-CR"],
                [8, 12, 16, 12, 34, 16, 50, 38, 16, 16, 10])
    for i, vid in enumerate(B["_included"], 2):
        v = V[vid]
        vw.append([vid, d8(v.get("DATE")), v.get("VOUCHERTYPENAME"), v.get("VOUCHERNUMBER"), v.get("PARTYLEDGERNAME"),
                   v.get("REFERENCE"), v.get("NARRATION"), v.get("GUID"),
                   f"=SUMIFS(GL_Lines!$K:$K,GL_Lines!$A:$A,$A{i})", f"=SUMIFS(GL_Lines!$L:$L,GL_Lines!$A:$A,$A{i})", f"=ROUND(I{i}-J{i},2)"])
    vN = len(B["_included"]) + 1
    _fmt(vw, [2], DATE, vN)
    _fmt(vw, [9, 10, 11], NUM, vN)
    vw.auto_filter.ref = f"A1:K{vN}"

    # Ledgers and groups
    lw = _sheet(wb, "Ledgers", ["LEDGER", "PARENT_GROUP", "PRIMARY_GROUP", "CLASS", "GROUP_PATH", "OPENING (Dr + / Cr -)", "BILLWISE", "GSTIN", "PAN"],
                [44, 26, 24, 16, 50, 20, 9, 18, 13])
    for n_, m in sorted(LM.items()):
        lw.append([n_, m["parent"], m["primary"], m["bucket"], m["path"], round(m["opening"], 2), "Yes" if m["billwise"] else "", m["gstin"], m["pan"]])
    _fmt(lw, [6], NUM, len(LM) + 1)
    lw.auto_filter.ref = f"A1:I{len(LM) + 1}"
    grw = _sheet(wb, "Groups", ["GROUP", "PARENT", "RESERVED_NAME", "IS_REVENUE", "AFFECTS_GROSS_PROFIT"], [34, 30, 26, 10, 12])
    for n_, g in sorted(B["_groups"].items()):
        grw.append([n_, g.get("PARENT") or "Primary", g.get("@RESERVEDNAME") or g.get("RESERVEDNAME"), g.get("ISREVENUE"), g.get("AFFECTSGROSSPROFIT")])

    # Bills and ageing
    bl = _sheet(wb, "Bills", ["LEDGER", "BILL_REF", "TYPE", "DATE", "AMOUNT (Dr + / Cr -)", "SOURCE"], [44, 24, 14, 12, 18, 10])
    for b in sorted(B["_bills"], key=lambda b: (b[0], b[1], str(b[3]))):
        bl.append(b)
    _fmt(bl, [4], DATE, len(B["_bills"]) + 1)
    _fmt(bl, [5], NUM, len(B["_bills"]) + 1)
    bucks = ["0-30", "31-60", "61-90", "91-180", "181-365", ">365", "On account / unallocated"]
    for title, parties in [("Receivables_Ageing", B["_ar_all"]), ("Payables_Ageing", B["_ap_all"])]:
        aw = _sheet(wb, title, ["PARTY", "OUTSTANDING"] + bucks, [44, 18] + [15] * len(bucks))
        for p in parties:
            aw.append([p["party"], p["outstanding"]] + [p["buckets"][k] for k in bucks])
        k = len(parties) + 1
        aw.cell(k + 1, 1, "TOTAL").font = BOLD
        for j in range(2, 3 + len(bucks)):
            aw.cell(k + 1, j, f"=SUM({L(j)}2:{L(j)}{k})").font = BOLD
        _fmt(aw, range(2, 3 + len(bucks)), NUM, k + 1)
        aw.cell(k + 3, 1, f"Ageing as at {B['as_at']} from bill date. Unallocated = ledger balance not tied to a bill reference.").font = NOTE

    # Excluded and unbalanced
    ew = _sheet(wb, "Excluded_Vouchers", ["VCH_ID", "DATE", "VOUCHER_TYPE", "VOUCHER_NO", "REASON"], [8, 12, 22, 14, 34])
    for e in B["_excluded"]:
        ew.append(list(e))
    _fmt(ew, [2], DATE, len(B["_excluded"]) + 1)
    uw = _sheet(wb, "Unbalanced", ["VCH_ID", "DATE", "VOUCHER_TYPE", "VOUCHER_NO", "DR - CR"], [8, 12, 22, 14, 16])
    for u in B["_unbalanced"]:
        uw.append(list(u))

    # Closing reconciliation (all ledgers)
    R = B.get("_recon")
    if R:
        rw = _sheet(wb, "Closing_Recon", ["LEDGER", "CLASS", "GROUP", "OPENING", "DEBIT", "CREDIT", "COMPUTED CLOSING", "TALLY CLOSING", "DIFFERENCE", "NOTE"],
                    [44, 14, 26, 16, 16, 16, 18, 18, 14, 50])
        for r_ in sorted(R["rows"], key=lambda r: (-abs(r["difference"]), r["ledger"])):
            rw.append([r_["ledger"], r_["class"], r_["group"], r_["opening"], r_["debit"], r_["credit"], r_["computed_closing"],
                       r_["tally_closing"], f"=ROUND(H{rw.max_row + 1}-G{rw.max_row + 1},2)", r_["note"]])
        k = len(R["rows"]) + 1
        _fmt(rw, [4, 5, 6, 7, 8, 9], NUM, k)
        rw.auto_filter.ref = f"A1:J{k}"
        rw.cell(k + 2, 1, f"Method: {R['mode']}. Tally closing = closing masters export.").font = NOTE

    # Data quality
    STATUS = {"pass": ("PASS", "3D7A5A"), "fail": ("FAIL", "7A3535"), "info": ("INFO", "41627D"), "skipped": ("NOT RUN", "8A6A1E")}
    chk["A1"] = "Data quality"
    chk["A1"].font = TITLE
    v = B["verdict"]
    chk["A2"] = f"Verdict: {v['label']}. {v['text']}"
    chk["A2"].font = AF(bold=True, color={"pass": "3D7A5A", "warn": "8A6A1E", "fail": "7A3535"}[v["level"]])
    hdr = ["AREA", "CHECK", "SEVERITY", "STATUS", "RESULT", "WHY IT MATTERS", "HOW TO FIX", "DETAIL"]
    for j, h in enumerate(hdr, 1):
        c = chk.cell(4, j, h)
        c.font = HF
        c.fill = HFILL
    cats = dict(B["check_categories"])
    r = 5
    used = set()
    for c in B["checks"]:
        st, col = STATUS[c["status"]]
        vals = [cats.get(c["category"], c["category"]), c["title"], c["severity"], st, str(c["value"]), c["why"], c["fix"]]
        for j, val in enumerate(vals, 1):
            cell = chk.cell(r, j, val)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        chk.cell(r, 4).font = AF(bold=True, color=col)
        d = c["detail"]
        if d["rows"] and c["status"] in ("fail", "info"):
            name = ("DQ_" + c["id"])[:31]
            while name in used:
                name = name[:29] + str(len(used))
            used.add(name)
            dw = _sheet(wb, name, d["cols"], [max(12, min(44, len(str(h)) + 6)) for h in d["cols"]])
            for row in d["rows"]:
                dw.append(row)
            dw.cell(len(d["rows"]) + 3, 1, f"{c['title']}: {c['value']}").font = NOTE
            if d["total_rows"] > len(d["rows"]):
                dw.cell(len(d["rows"]) + 4, 1, f"Showing first {len(d['rows'])} of {d['total_rows']} rows.").font = NOTE
            link = chk.cell(r, 8, f"{name} ({d['total_rows']} rows)")
            link.hyperlink = f"#'{name}'!A1"
            link.font = AF(color="0563C1", underline="single")
        r += 1
    for col_, w_ in zip("ABCDEFGH", [24, 40, 10, 9, 34, 60, 60, 26]):
        chk.column_dimensions[col_].width = w_
    chk.freeze_panes = "A5"
    r += 1
    chk.cell(r, 1, "Workbook cross-checks (live formulas)").font = BOLD
    chk.cell(r + 1, 1, "GL debit - credit")
    chk.cell(r + 1, 5, "=ROUND(SUM(GL_Lines!K:K)-SUM(GL_Lines!L:L),2)")
    chk.cell(r + 2, 1, "Vouchers where Dr <> Cr")
    chk.cell(r + 2, 5, '=COUNTIF(Vouchers!K:K,">0.5")+COUNTIF(Vouchers!K:K,"<-0.5")')

    # README
    readme["A1"] = f"{B['company']} - Tally data pack"
    readme["A1"].font = TITLE
    meta = [("Period", f"{B['fy_start']} to {B['as_at']} (vouchers {B['first_voucher']} to {B['last_voucher']})"),
            ("Sign convention", "Dr + / Cr - everywhere."),
            ("Classification", "CLASS comes from Tally's predefined groups (Sales Accounts, Sundry Debtors, ...). Override in tallydash.json."),
            ("Formulas", "Trial_Balance, BS_Summary, Vouchers totals, ageing totals and workbook cross-checks are live formulas. Blue = from Tally."),
            ("Generated", f"{B['generated']} by tally-dashboard (open source)")]
    for i, (k, v) in enumerate(meta, 3):
        readme.cell(i, 1, k).font = BOLD
        readme.cell(i, 2, v)
    r0 = len(meta) + 4
    for i, s in enumerate(wb.sheetnames[1:], r0):
        c = readme.cell(i, 1, s)
        c.hyperlink = f"#'{s}'!A1"
        c.font = AF(color="0563C1", underline="single")
    readme.column_dimensions["A"].width = 22
    readme.column_dimensions["B"].width = 110
    wb.save(path)
    return path


def write_raw_csv_zip(T, M, path, MC=None):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for pre, TT in [("transactions", T), ("opening_masters", M), ("closing_masters", MC or {})]:
            for name, t in TT.items():
                cols = list(t["cols"])
                buf = io.StringIO()
                w = csv.writer(buf)
                w.writerow(cols)
                for row in t["rows"]:
                    w.writerow([row.get(c, "") for c in cols])
                z.writestr(f"{pre}/{name}.csv", "﻿" + buf.getvalue())
    return path
