"""Turn flattened Tally tables into books: GL lines, trial balance, P&L, balance
sheet, monthly series, receivables/payables ageing and data checks.

Nothing here is specific to one company. Ledgers are classified by walking up
the Tally group tree to a predefined (reserved) group such as "Sales Accounts"
or "Sundry Debtors". Custom groups are classified through their parents, so a
group like "Employee Costs" under "Indirect Expenses" is an indirect expense.
Anything unusual can be overridden in tallydash.json (see config.example.json).

Sign convention inside this module: Dr = positive, Cr = negative.
(Tally XML stores Dr as negative; we flip it once, when reading.)
"""
import collections
import datetime as dt
import json
import os

# ------------------------------------------------------------------ config --
DEFAULT_CONFIG = {
    "company_name": "",          # blank = read from the export
    "fy_start": "",              # e.g. "2026-04-01"; blank = FY of the earliest voucher
    "fy_start_month": 4,         # April for Indian FY
    "as_at": "",                 # blank = today (capped at last voucher date for charts)
    "currency_symbol": "₹",
    "group_map": {},             # {"My Custom Group": "indirect_exp"} - overrides classification
    "ledger_map": {},            # {"Some Ledger": "bank"} - overrides for single ledgers
    "closing_stock": {},         # {"2026-04": 1250000.00, ...} month-end stock value, if you value stock
    "accounting_voucher_bases": ["Sales", "Purchase", "Payment", "Receipt", "Contra", "Journal",
                                  "Credit Note", "Debit Note", "Payroll"],
    "top_n": 10,
}

BUCKETS = {
    # P&L
    "sales": ("P&L", "Revenue from sales"),
    "direct_inc": ("P&L", "Direct income"),
    "purchases": ("P&L", "Purchases"),
    "direct_exp": ("P&L", "Direct expenses"),
    "indirect_inc": ("P&L", "Other income"),
    "indirect_exp": ("P&L", "Indirect expenses"),
    # Balance sheet
    "capital": ("BS", "Capital & reserves"),
    "pl_ac": ("BS", "Profit & Loss A/c (retained)"),
    "loans": ("BS", "Loans"),
    "bank_od": ("BS", "Bank OD / CC"),
    "creditors": ("BS", "Trade payables (Sundry Creditors)"),
    "taxes": ("BS", "Duties & taxes"),
    "other_cl": ("BS", "Other current liabilities & provisions"),
    "fixed_assets": ("BS", "Fixed assets"),
    "investments": ("BS", "Investments"),
    "stock": ("BS", "Stock-in-hand"),
    "debtors": ("BS", "Trade receivables (Sundry Debtors)"),
    "bank": ("BS", "Bank balances"),
    "cash": ("BS", "Cash-in-hand"),
    "other_ca": ("BS", "Other current assets, loans & advances"),
    "suspense": ("BS", "Suspense"),
    "other_bs": ("BS", "Other balance sheet items"),
    "unknown": ("BS", "Not in master (check export)"),
}

# Tally's predefined groups (TallyPrime and Tally.ERP 9 names)
RESERVED = {
    "sales accounts": "sales", "purchase accounts": "purchases",
    "direct expenses": "direct_exp", "expenses (direct)": "direct_exp",
    "indirect expenses": "indirect_exp", "expenses (indirect)": "indirect_exp",
    "direct incomes": "direct_inc", "income (direct)": "direct_inc",
    "indirect incomes": "indirect_inc", "income (indirect)": "indirect_inc",
    "sundry debtors": "debtors", "sundry creditors": "creditors",
    "bank accounts": "bank", "cash-in-hand": "cash", "cash-in-hand ": "cash",
    "bank od a/c": "bank_od", "bank occ a/c": "bank_od",
    "duties & taxes": "taxes", "stock-in-hand": "stock",
    "fixed assets": "fixed_assets", "investments": "investments",
    "capital account": "capital", "reserves & surplus": "capital", "retained earnings": "capital",
    "loans (liability)": "loans", "secured loans": "loans", "unsecured loans": "loans",
    "current assets": "other_ca", "loans & advances (asset)": "other_ca", "deposits (asset)": "other_ca",
    "current liabilities": "other_cl", "provisions": "other_cl",
    "misc. expenses (asset)": "other_bs", "branch / divisions": "other_bs",
    "suspense a/c": "suspense",
}

NON_ACCOUNTING_HINTS = ("order", "delivery note", "receipt note", "memorandum", "memo",
                        "stock journal", "physical stock", "rejection", "material in",
                        "material out", "job work", "reversing journal", "attendance")

GL_TABLES = [
    ("ALLLEDGERENTRIES", "VOUCHER.ALLLEDGERENTRIES"),
    ("LEDGERENTRIES", "VOUCHER.LEDGERENTRIES"),
    ("ITEM ACCOUNTING ALLOC", "VOUCHER.ALLINVENTORYENTRIES.ACCOUNTINGALLOCATIONS"),
    ("ITEM ACCOUNTING ALLOC", "VOUCHER.INVENTORYENTRIES.ACCOUNTINGALLOCATIONS"),
]


def load_config(path):
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
        cfg.update({k: v for k, v in user.items() if not k.startswith("_")})
    return cfg


# ----------------------------------------------------------------- helpers --
def inr(v):
    """Tally amount text -> float in Tally sign. Forex text '$X @ r/$ = Rs Y' -> Y."""
    if v is None:
        return 0.0
    v = str(v).strip()
    if not v:
        return 0.0
    if "=" in v:
        v = v.split("=")[-1]
    neg = v.startswith("-") or v.endswith("Dr")
    v = "".join(ch for ch in v if ch.isdigit() or ch in ".-")
    try:
        x = float(v) if v not in ("", "-", ".") else 0.0
    except ValueError:
        return 0.0
    return -abs(x) if neg else x


def d8(s):
    s = (s or "").strip()
    if len(s) == 8 and s.isdigit():
        try:
            return dt.date(int(s[:4]), int(s[4:6]), int(s[6:]))
        except ValueError:
            return None
    return None


def ym(d):
    return f"{d.year}-{d.month:02d}"


def rows(tables, name):
    return tables.get(name, {"rows": []})["rows"]


def yes(v):
    return str(v or "").strip().lower() == "yes"


# ------------------------------------------------------------------- books --
def build_books(T, M, company="", cfg=None, as_at=None):
    cfg = cfg or dict(DEFAULT_CONFIG)
    warnings = []
    company = cfg.get("company_name") or company or "Company"

    # ---- groups and classification
    G = {r["@NAME"]: r for r in rows(M, "GROUP") if r.get("@NAME")}
    gmap = {k.lower(): v for k, v in cfg.get("group_map", {}).items()}
    lmap = {k.lower(): v for k, v in cfg.get("ledger_map", {}).items()}

    def chain(g):
        out, seen = [], set()
        while g and g not in seen:
            seen.add(g)
            out.append(g)
            p = (G.get(g) or {}).get("PARENT", "")
            if not p or p.lower() == "primary" or p not in G:
                break
            g = p
        return out

    def classify_group(g):
        ch = chain(g)
        for x in ch:                                   # closest override wins
            if x.lower() in gmap:
                return gmap[x.lower()], x
        for x in ch:                                   # closest predefined group wins
            r = G.get(x) or {}
            res = (r.get("@RESERVEDNAME") or r.get("RESERVEDNAME") or "").strip().lower()
            if res in RESERVED:
                return RESERVED[res], x
            if x.lower() in RESERVED:
                return RESERVED[x.lower()], x
        prim = G.get(ch[-1], {}) if ch else {}
        if yes(prim.get("ISREVENUE")):
            direct = yes(prim.get("AFFECTSGROSSPROFIT"))
            exp = yes(prim.get("ISDEEMEDPOSITIVE"))
            return ("direct_exp" if exp else "direct_inc") if direct else ("indirect_exp" if exp else "indirect_inc"), (ch[-1] if ch else "")
        return "other_bs", (ch[-1] if ch else "")

    led_rows = [r for r in rows(M, "LEDGER") if r.get("@NAME")]
    LED = {r["@NAME"]: r for r in led_rows}
    ledger_meta = {}
    for name, r in LED.items():
        parent = r.get("PARENT", "")
        if name.lower() in lmap:
            b, anchor = lmap[name.lower()], parent
        elif name.lower() == "profit & loss a/c" or (not parent or parent.lower() == "primary"):
            b, anchor = ("pl_ac", "") if name.lower() == "profit & loss a/c" else classify_group(parent)
        else:
            b, anchor = classify_group(parent)
        ch = chain(parent)
        # breakdown key: the group just below the anchor group, else the ledger itself
        sub = name
        if anchor in ch:
            i = ch.index(anchor)
            sub = ch[i - 1] if i > 0 else name
        ledger_meta[name] = {
            "parent": parent, "primary": ch[-1] if ch else "(Primary)", "bucket": b,
            "statement": BUCKETS[b][0], "path": " > ".join(reversed(ch)), "sub": sub,
            "opening": -inr(r.get("OPENINGBALANCE")),
            "billwise": yes(r.get("ISBILLWISEON")),
            "gstin": r.get("PARTYGSTIN") or "", "pan": r.get("INCOMETAXNUMBER") or "",
        }

    def meta(name):
        if name not in ledger_meta:
            ledger_meta[name] = {"parent": "", "primary": "(not in master)", "bucket": "unknown", "statement": "BS",
                                 "path": "", "sub": name, "opening": 0.0, "billwise": False, "gstin": "", "pan": ""}
        return ledger_meta[name]

    # ---- voucher types: which vouchers are accounting vouchers
    VT = {r["@NAME"]: r for r in rows(M, "VOUCHERTYPE") if r.get("@NAME")}
    bases = {b.lower() for b in cfg["accounting_voucher_bases"]}

    def base_type(name):
        seen = set()
        n = name
        while n in VT and n not in seen:
            seen.add(n)
            p = VT[n].get("PARENT", "")
            if not p or p == n or p.lower() == "primary":
                break
            n = p
        return n

    def is_accounting(vtype):
        if VT and vtype in VT:
            return base_type(vtype).lower() in bases
        low = (vtype or "").lower()
        return not any(h in low for h in NON_ACCOUNTING_HINTS)

    # ---- vouchers
    V = {r["_ID"]: r for r in rows(T, "VOUCHER")}
    if not V:
        raise SystemExit("No vouchers found in the transactions file. Check the export (see docs/01_export_from_tally.md).")
    all_dates = sorted(d for d in (d8(v.get("DATE")) for v in V.values()) if d)
    if cfg.get("fy_start"):
        fy0 = dt.date.fromisoformat(cfg["fy_start"])
    else:
        d0 = all_dates[0]
        m0 = int(cfg.get("fy_start_month", 4))
        fy0 = dt.date(d0.year if d0.month >= m0 else d0.year - 1, m0, 1)
    fy1 = dt.date(fy0.year + 1, fy0.month, 1) - dt.timedelta(days=1)
    as_at = as_at or (dt.date.fromisoformat(cfg["as_at"]) if cfg.get("as_at") else dt.date.today())
    as_at = min(as_at, fy1)

    by_root = collections.defaultdict(lambda: collections.defaultdict(list))
    for src, tab in GL_TABLES:
        for e in rows(T, tab):
            by_root[e["_ROOT_ID"]][src].append(e)

    included, excluded = [], []
    gl = []
    fallback = 0
    unbalanced = []
    for vid, v in sorted(V.items(), key=lambda kv: (d8(kv[1].get("DATE")) or dt.date.min, kv[0])):
        d = d8(v.get("DATE"))
        vtype = v.get("VOUCHERTYPENAME") or v.get("@VCHTYPE") or ""
        reason = None
        if d is None:
            reason = "no date"
        elif yes(v.get("ISCANCELLED")):
            reason = "cancelled"
        elif yes(v.get("ISDELETED")):
            reason = "deleted"
        elif yes(v.get("ISOPTIONAL")):
            reason = "optional"
        elif not is_accounting(vtype):
            reason = "non-accounting voucher type"
        elif d < fy0:
            reason = "before FY start"
        elif d > fy1:
            reason = "after FY end"
        elif d > as_at:
            reason = "after as-at date (post-dated)"
        parts = by_root.get(vid, {})
        if reason:
            excluded.append((vid, d, vtype, v.get("VOUCHERNUMBER"), reason))
            continue
        lines = [(src, e) for src in ("ALLLEDGERENTRIES", "LEDGERENTRIES", "ITEM ACCOUNTING ALLOC") for e in parts.get(src, [])]
        net = sum(inr(e.get("AMOUNT")) for _, e in lines)
        if abs(net) > 0.5 and parts.get("ALLLEDGERENTRIES"):
            alone = sum(inr(e.get("AMOUNT")) for e in parts["ALLLEDGERENTRIES"])
            if abs(alone) <= 0.5:
                lines = [("ALLLEDGERENTRIES", e) for e in parts["ALLLEDGERENTRIES"]]
                net = alone
                fallback += 1
        if abs(net) > 0.5:
            unbalanced.append((vid, d, vtype, v.get("VOUCHERNUMBER"), round(-net, 2)))
        included.append(vid)
        for src, e in lines:
            led = (e.get("LEDGERNAME") or "").strip()
            amt = -inr(e.get("AMOUNT"))
            if not led or amt == 0:
                continue
            meta(led)
            gl.append({"vid": vid, "date": d, "month": ym(d), "vtype": vtype, "vno": v.get("VOUCHERNUMBER") or "",
                       "party": v.get("PARTYLEDGERNAME") or "", "ledger": led, "dr": amt, "src": src,
                       "narration": v.get("NARRATION") or "", "ref": v.get("REFERENCE") or "",
                       "guid": v.get("GUID") or "", "_e": e})

    if not gl:
        raise SystemExit("No accounting lines were found for the period. Check the FY / as-at settings and the export.")
    last = max(x["date"] for x in gl)
    end = min(as_at, last) if last < as_at else as_at
    months = []
    m = dt.date(fy0.year, fy0.month, 1)
    while m <= end:
        months.append(ym(m))
        m = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)

    # ---- trial balance
    tb = collections.OrderedDict()
    for name, mt in ledger_meta.items():
        tb[name] = {"opening": mt["opening"], "dr": 0.0, "cr": 0.0}
    for x in gl:
        t = tb.setdefault(x["ledger"], {"opening": 0.0, "dr": 0.0, "cr": 0.0})
        if x["dr"] > 0:
            t["dr"] += x["dr"]
        else:
            t["cr"] -= x["dr"]
    for name, t in tb.items():
        t["closing"] = t["opening"] + t["dr"] - t["cr"]

    # ---- monthly movement by bucket and by ledger
    mv_bucket = collections.defaultdict(lambda: collections.defaultdict(float))
    mv_sub = collections.defaultdict(lambda: collections.defaultdict(float))
    for x in gl:
        mt = ledger_meta[x["ledger"]]
        mv_bucket[mt["bucket"]][x["month"]] += x["dr"]
        if mt["statement"] == "P&L":
            mv_sub[(mt["bucket"], mt["sub"])][x["month"]] += x["dr"]

    def series(bucket, sign=1):
        return [round(sign * mv_bucket[bucket].get(mm, 0.0), 2) for mm in months]

    sales = series("sales", -1)
    dinc = series("direct_inc", -1)
    purch = series("purchases")
    dexp = series("direct_exp")
    iinc = series("indirect_inc", -1)
    iexp = series("indirect_exp")

    # stock adjustment (only where the user supplied month-end stock values)
    opening_stock = sum(mt["opening"] for mt in ledger_meta.values() if mt["bucket"] == "stock")
    if not opening_stock:
        si = sum(-inr(r.get("OPENINGVALUE")) for r in rows(M, "STOCKITEM"))
        opening_stock = abs(si)
    cs = {k: float(v) for k, v in (cfg.get("closing_stock") or {}).items()}
    stock_adj, prev = [], opening_stock
    for mm in months:
        if mm in cs:
            stock_adj.append(round(cs[mm] - prev, 2))
            prev = cs[mm]
        else:
            stock_adj.append(0.0)
    stock_applied = [mm in cs for mm in months]
    if (purch and sum(purch) or opening_stock) and not all(stock_applied):
        warnings.append("Gross profit has no closing-stock adjustment for some months. If you hold stock, add month-end "
                        "values under closing_stock in tallydash.json (see docs/03_dashboard.md).")

    gp = [round(s + di - p - de + sa, 2) for s, di, p, de, sa in zip(sales, dinc, purch, dexp, stock_adj)]
    np_ = [round(g + ii - ie, 2) for g, ii, ie in zip(gp, iinc, iexp)]

    pl_lines = []
    for b, sign in [("sales", -1), ("direct_inc", -1), ("purchases", 1), ("direct_exp", 1), ("indirect_inc", -1), ("indirect_exp", 1)]:
        subs = sorted({k[1] for k in mv_sub if k[0] == b})
        for s in subs:
            vals = [round(sign * mv_sub[(b, s)].get(mm, 0.0), 2) for mm in months]
            if any(vals):
                pl_lines.append({"bucket": b, "line": s, "values": vals})

    # ---- running balances for BS buckets
    def opening_of(bucket_set):
        return sum(mt["opening"] for mt in ledger_meta.values() if mt["bucket"] in bucket_set)

    def running(bucket_set, sign=1):
        bal = opening_of(bucket_set)
        out = []
        for mm in months:
            bal += sum(mv_bucket[b].get(mm, 0.0) for b in bucket_set)
            out.append(round(sign * bal, 2))
        return out

    cash_bank = running({"bank", "cash"})
    od = running({"bank_od"}, -1)
    receivables = running({"debtors"})
    payables = running({"creditors"}, -1)

    # collections vs payments through cash/bank/OD (contra excluded)
    cashlike = {"bank", "cash", "bank_od"}
    per_v = collections.defaultdict(list)
    for x in gl:
        per_v[x["vid"]].append(x)
    inflow = collections.defaultdict(float)
    outflow = collections.defaultdict(float)
    for vid, xs in per_v.items():
        if all(ledger_meta[x["ledger"]]["bucket"] in cashlike for x in xs):
            continue
        for x in xs:
            if ledger_meta[x["ledger"]]["bucket"] in cashlike:
                (inflow if x["dr"] > 0 else outflow)[x["month"]] += abs(x["dr"])
    cash_in = [round(inflow.get(mm, 0.0), 2) for mm in months]
    cash_out = [round(outflow.get(mm, 0.0), 2) for mm in months]

    # ---- top customers / vendors (attributed through the party ledger in each voucher)
    top_n = int(cfg.get("top_n", 10))
    cust = collections.defaultdict(float)
    vend = collections.defaultdict(float)
    for vid, xs in per_v.items():
        debt = [x for x in xs if ledger_meta[x["ledger"]]["bucket"] == "debtors"]
        cred = [x for x in xs if ledger_meta[x["ledger"]]["bucket"] == "creditors"]
        rev = -sum(x["dr"] for x in xs if ledger_meta[x["ledger"]]["bucket"] in ("sales", "direct_inc"))
        cost = sum(x["dr"] for x in xs if ledger_meta[x["ledger"]]["bucket"] in ("purchases", "direct_exp", "indirect_exp"))
        if rev:
            who = max(debt, key=lambda x: abs(x["dr"]))["ledger"] if debt else "(cash / bank sales)"
            cust[who] += rev
        if cost and cred:
            vend[max(cred, key=lambda x: abs(x["dr"]))["ledger"]] += cost

    def top(d, n):
        items = sorted(d.items(), key=lambda kv: -kv[1])
        head = [[k, round(v, 2)] for k, v in items[:n] if v > 0]
        rest = sum(v for _, v in items[n:])
        if rest > 0:
            head.append(["All others", round(rest, 2)])
        return head

    # ---- bill-wise ageing
    BUCKS = ["0-30", "31-60", "61-90", "91-180", "181-365", ">365"]

    def bucket_of(days):
        for lim, name in [(30, "0-30"), (60, "31-60"), (90, "61-90"), (180, "91-180"), (365, "181-365")]:
            if days <= lim:
                return name
        return ">365"

    lid = {r["_ID"]: r["@NAME"] for r in led_rows}
    bills = []   # ledger, bill, type, date, amount(Dr+), source
    for b in rows(M, "LEDGER.BILLALLOCATIONS"):
        led = lid.get(b.get("_PARENT_ID"))
        if led:
            bills.append([led, b.get("NAME") or "(no ref)", "Opening", d8(b.get("BILLDATE")) or fy0, -inr(b.get("OPENINGBALANCE")), "master"])
    inc = set(included)
    for tab, parent in [("VOUCHER.ALLLEDGERENTRIES.BILLALLOCATIONS", "VOUCHER.ALLLEDGERENTRIES"),
                        ("VOUCHER.LEDGERENTRIES.BILLALLOCATIONS", "VOUCHER.LEDGERENTRIES")]:
        P = {e["_ID"]: e for e in rows(T, parent)}
        for b in rows(T, tab):
            if b["_ROOT_ID"] not in inc:
                continue
            e = P.get(b["_PARENT_ID"], {})
            v = V[b["_ROOT_ID"]]
            btype = b.get("BILLTYPE") or ""
            name = "(On Account)" if btype.lower() == "on account" else (b.get("NAME") or "(no ref)")
            bills.append([e.get("LEDGERNAME") or "", name, btype, d8(v.get("DATE")), -inr(b.get("AMOUNT")), "voucher"])

    def ageing(bucket, sign):
        names = [n for n, mt in ledger_meta.items() if mt["bucket"] == bucket]
        per = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, None]))
        for led, ref, btype, d, amt, _ in bills:
            if led in names or ledger_meta.get(led, {}).get("bucket") == bucket:
                rec = per[led][ref]
                rec[0] += amt
                if d and (rec[1] is None or d < rec[1]):
                    rec[1] = d
        totals = {k: 0.0 for k in BUCKS + ["On account / unallocated"]}
        parties = []
        for led in set(names) | set(per):
            close = sign * tb.get(led, {}).get("closing", 0.0)
            if abs(close) < 0.5 and led not in per:
                continue
            pb = {k: 0.0 for k in totals}
            allocated = 0.0
            for ref, (amt, d) in per.get(led, {}).items():
                a = sign * amt
                if abs(a) < 0.5:
                    continue
                allocated += a
                if ref == "(On Account)" or d is None:
                    pb["On account / unallocated"] += a
                else:
                    pb[bucket_of((as_at - d).days)] += a
            pb["On account / unallocated"] += close - allocated
            for k in totals:
                totals[k] += pb[k]
            if abs(close) >= 0.5:
                over90 = sum(pb[k] for k in ["91-180", "181-365", ">365"])
                parties.append({"party": led, "outstanding": round(close, 2), "over_90": round(over90, 2),
                                "buckets": {k: round(v, 2) for k, v in pb.items()}})
        parties.sort(key=lambda p: -p["outstanding"])
        return {k: round(v, 2) for k, v in totals.items()}, parties

    ar_buckets, ar_parties = ageing("debtors", 1)
    ap_buckets, ap_parties = ageing("creditors", -1)

    # ---- balance sheet summary
    bs = collections.OrderedDict()
    for name, t in tb.items():
        mt = ledger_meta[name]
        if mt["statement"] != "BS":
            continue
        row = bs.setdefault(mt["bucket"], {"label": BUCKETS[mt["bucket"]][1], "opening": 0.0, "closing": 0.0})
        row["opening"] += t["opening"]
        row["closing"] += t["closing"]
    profit_ytd = round(sum(np_), 2)

    # ---- expense breakdown (YTD)
    exp_break = collections.defaultdict(float)
    for (b, s), mv in mv_sub.items():
        if b in ("indirect_exp", "direct_exp", "purchases"):
            exp_break[s] += sum(mv.get(mm, 0.0) for mm in months)
    exp_break = top(exp_break, 12)

    # ---- checks
    total_dr = round(sum(x["dr"] for x in gl if x["dr"] > 0), 2)
    total_cr = round(-sum(x["dr"] for x in gl if x["dr"] < 0), 2)
    open_diff = round(sum(mt["opening"] for mt in ledger_meta.values()), 2)
    missing = sorted(n for n, mt in ledger_meta.items() if mt["bucket"] == "unknown")
    excl_count = collections.Counter(r[4] for r in excluded)
    checks = [
        {"check": "Vouchers in export", "value": len(V), "ok": True},
        {"check": "Vouchers used for figures", "value": len(included), "ok": True},
    ]
    for reason, n in sorted(excl_count.items()):
        checks.append({"check": f"Vouchers left out: {reason}", "value": n, "ok": True})
    checks += [
        {"check": "Vouchers where debit does not equal credit", "value": len(unbalanced), "ok": not unbalanced},
        {"check": "Total debit minus total credit", "value": round(total_dr - total_cr, 2), "ok": abs(total_dr - total_cr) < 1},
        {"check": "Ledgers used in vouchers but missing from masters export", "value": len(missing), "ok": not missing},
        {"check": "Opening balances difference (should be 0)", "value": open_diff, "ok": abs(open_diff) < 1},
        {"check": "Vouchers posted only through ALLLEDGERENTRIES (fallback)", "value": fallback, "ok": True},
    ]
    if missing:
        warnings.append(f"{len(missing)} ledger(s) appear in vouchers but not in the masters file, e.g. {missing[:3]}. "
                        "Re-export All Masters.")
    if abs(open_diff) >= 1:
        warnings.append(f"Opening balances do not net to zero (difference {open_diff:,.2f}). Compare with Tally's Trial "
                        "Balance on the first day of the year; check the masters export period and any forex openings.")
    if excl_count.get("before FY start") or excl_count.get("after FY end"):
        warnings.append("Some vouchers fall outside the financial year and were left out. Export one FY at a time, "
                        "or set fy_start in tallydash.json.")
    if unbalanced:
        warnings.append(f"{len(unbalanced)} voucher(s) do not balance. See the Unbalanced sheet in the workbook.")

    days = (min(as_at, end) - fy0).days + 1
    rev_ytd = sum(sales) + sum(dinc)
    cost_ytd = sum(purch) + sum(dexp) + sum(iexp)
    kpi = {
        "revenue": round(rev_ytd, 2), "gross_profit": round(sum(gp), 2), "net_profit": profit_ytd,
        "cash_bank": cash_bank[-1] if cash_bank else 0.0, "od": od[-1] if od else 0.0,
        "receivables": receivables[-1] if receivables else 0.0, "payables": payables[-1] if payables else 0.0,
        "dso": round(receivables[-1] / rev_ytd * days, 0) if rev_ytd and receivables else None,
        "dpo": round(payables[-1] / cost_ytd * days, 0) if cost_ytd and payables else None,
        "days": days,
    }

    return {
        "company": company, "fy_start": fy0.isoformat(), "fy_end": fy1.isoformat(), "as_at": as_at.isoformat(),
        "first_voucher": min(x["date"] for x in gl).isoformat(), "last_voucher": last.isoformat(),
        "generated": dt.date.today().isoformat(), "currency": cfg.get("currency_symbol", "₹"),
        "months": months,
        "pl": {"sales": sales, "direct_inc": dinc, "purchases": purch, "direct_exp": dexp, "stock_adj": stock_adj,
               "stock_applied": stock_applied, "gross_profit": gp, "indirect_inc": iinc, "indirect_exp": iexp,
               "net_profit": np_},
        "pl_lines": pl_lines,
        "cash": {"cash_bank": cash_bank, "od": od, "inflow": cash_in, "outflow": cash_out},
        "wc": {"receivables": receivables, "payables": payables},
        "kpi": kpi,
        "ar": {"buckets": ar_buckets, "parties": ar_parties[:top_n * 2]},
        "ap": {"buckets": ap_buckets, "parties": ap_parties[:top_n * 2]},
        "top_customers": top(cust, top_n), "top_vendors": top(vend, top_n),
        "expense_breakdown": exp_break,
        "bs": [{"bucket": k, **{kk: (round(vv, 2) if isinstance(vv, float) else vv) for kk, vv in v.items()}} for k, v in bs.items()],
        "profit_ytd": profit_ytd,
        "checks": checks, "warnings": warnings,
        # detail for the workbook (not sent to the dashboard)
        "_gl": gl, "_tb": tb, "_ledger_meta": ledger_meta, "_bills": bills, "_excluded": excluded,
        "_unbalanced": unbalanced, "_groups": G, "_vouchers": V, "_included": included,
        "_ar_all": ar_parties, "_ap_all": ap_parties,
    }
