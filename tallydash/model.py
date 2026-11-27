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
import re
import unicodedata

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
    "include_voucher_types": [],  # voucher type names to always include, e.g. ["Proforma Journal"]
    "exclude_voucher_types": [],  # voucher type names to always leave out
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

# Base voucher types that never post to the books. Everything else is treated as
# accounting, so custom types ("GST Service", "Tax Invoice", "Export Sales") are
# included automatically whatever their parent is called.
NON_ACCOUNTING_BASES = {
    "sales order", "purchase order", "delivery note", "receipt note", "rejections in", "rejections out",
    "rejection in", "rejection out", "stock journal", "manufacturing journal", "physical stock",
    "material in", "material out", "job work in order", "job work out order", "memorandum",
    "reversing journal", "attendance",
}
# Used only when a voucher type cannot be traced to a base type (voucher type master missing)
NON_ACCOUNTING_HINTS = ("sales order", "purchase order", "delivery note", "receipt note", "rejection",
                        "stock journal", "manufacturing journal", "physical stock", "material in",
                        "material out", "job work", "memorandum", "reversing journal", "attendance",
                        "challan", "proforma", "pro forma", "quotation", "estimate")

GL_TABLES = [
    ("ALLLEDGERENTRIES", "VOUCHER.ALLLEDGERENTRIES"),
    ("LEDGERENTRIES", "VOUCHER.LEDGERENTRIES"),
    ("ITEM ACCOUNTING ALLOC", "VOUCHER.ALLINVENTORYENTRIES.ACCOUNTINGALLOCATIONS"),
    ("ITEM ACCOUNTING ALLOC (INV)", "VOUCHER.INVENTORYENTRIES.ACCOUNTINGALLOCATIONS"),
]


def load_config(path):
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
        cfg.update({k: v for k, v in user.items() if not k.startswith("_")})
    return cfg


# ----------------------------------------------------------------- helpers --
NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?|\.\d+")
UNPARSED = []        # amount texts that could not be read in the current run


def inr(v):
    """Tally amount text -> float in Tally sign (Dr negative).

    Handles '1,234.50', '-1234.50', '1234.50 Dr', '(-)1234', 'Rs. 1234', '₹ 1234' and forex text
    '$36556.32 @ ₹ 87/$ = ₹ 3180399.84' (or '= -₹ ...'): the rupee value after the last '=' is used,
    with the sign taken from either side.
    """
    if v is None:
        return 0.0
    t = str(v).strip()
    if not t:
        return 0.0
    whole = t
    if "=" in t:
        t = t.rsplit("=", 1)[1]
    m = NUM_RE.search(t.replace("Rs.", " ").replace("I\u20b9", " "))
    if not m:
        if any(ch.isdigit() for ch in whole):
            UNPARSED.append(whole)
        return 0.0
    x = float(m.group(0).replace(",", ""))
    neg_right = "-" in t[:m.start()] or t.rstrip().lower().endswith("dr")
    neg_left = whole.lstrip().startswith("-") or whole.lstrip().startswith("(-)")
    neg = neg_right or (neg_left and "=" in whole and "-" not in t)
    if "=" not in whole:
        neg = neg_right or neg_left
    return -x if neg else x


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
def build_books(T, M, company="", cfg=None, as_at=None, MC=None, companies=None):
    """T = transactions, M = opening masters, MC = closing masters (optional).

    Opening masters: exported with "closing balance as opening balance" as on the
    day before the FY starts, so OPENINGBALANCE = balance at FY start.
    Closing masters: same export as on the closing date, so OPENINGBALANCE = Tally's
    own closing balance. It is used only to check the numbers, never to make them.
    """
    cfg = cfg or dict(DEFAULT_CONFIG)
    UNPARSED.clear()
    warnings = []
    notes = []
    company = cfg.get("company_name") or company or "Company"

    # ---- groups and classification (closing master adds groups created during the year)
    # the closing masters describe the current structure, which is what Tally's own reports use
    G = {r["@NAME"]: r for r in rows(M, "GROUP") if r.get("@NAME")}
    if MC:
        for r in rows(MC, "GROUP"):
            if r.get("@NAME"):
                G[r["@NAME"]] = r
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
                return gmap[x.lower()], x, "override"
        for x in ch:                                   # closest predefined group wins
            r = G.get(x) or {}
            res = (r.get("@RESERVEDNAME") or r.get("RESERVEDNAME") or "").strip().lower()
            if res in RESERVED:
                return RESERVED[res], x, "predefined group"
            if x.lower() in RESERVED:
                return RESERVED[x.lower()], x, "predefined group"
        prim = G.get(ch[-1], {}) if ch else {}
        if yes(prim.get("ISREVENUE")):
            direct = yes(prim.get("AFFECTSGROSSPROFIT"))
            exp = yes(prim.get("ISDEEMEDPOSITIVE"))
            return ("direct_exp" if exp else "direct_inc") if direct else ("indirect_exp" if exp else "indirect_inc"), (ch[-1] if ch else ""), "group flags"
        return "other_bs", (ch[-1] if ch else ""), "fallback"

    led_rows = [r for r in rows(M, "LEDGER") if r.get("@NAME")]
    LED = {r["@NAME"]: r for r in led_rows}
    LEDC = {r["@NAME"]: r for r in rows(MC, "LEDGER") if r.get("@NAME")} if MC else {}
    # ledgers renamed during the year: same GUID, new name -> carry the opening under the current name
    renamed = []
    if LEDC:
        cg = {r.get("GUID"): n for n, r in LEDC.items() if r.get("GUID")}
        for n in list(LED):
            g = LED[n].get("GUID")
            if g and g in cg and cg[g] != n and cg[g] not in LED:
                LED[cg[g]] = dict(LED.pop(n), **{"@NAME": cg[g]})
                renamed.append((n, cg[g]))
    rename_map = dict(renamed)
    new_in_year = sorted(n for n in LEDC if n not in LED)
    for n in new_in_year:                       # created after the opening date: opening = 0
        LED[n] = dict(LEDC[n], OPENINGBALANCE="")
    ledger_meta = {}
    regrouped = []
    for name, r in LED.items():
        parent = (LEDC.get(name) or {}).get("PARENT") or r.get("PARENT", "")
        if LEDC.get(name) and (r.get("PARENT") or "") != parent and name not in new_in_year:
            regrouped.append((name, r.get("PARENT") or "", parent))
        res = (r.get("@RESERVEDNAME") or (LEDC.get(name) or {}).get("@RESERVEDNAME") or "").strip().lower()
        if name.lower() in lmap:
            b, anchor, how = lmap[name.lower()], parent, "override"
        elif name.strip().lower() == "profit & loss a/c" or res == "profit & loss a/c":
            b, anchor, how = "pl_ac", "", "predefined ledger"
        else:
            b, anchor, how = classify_group(parent)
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
            "opening_text": r.get("OPENINGBALANCE") or "",
            "billwise": yes(r.get("ISBILLWISEON")),
            "gstin": r.get("PARTYGSTIN") or r.get("GSTIN") or "", "pan": r.get("INCOMETAXNUMBER") or "",
            "classified_by": how,
        }
    # GSTIN can sit in a sub-table in newer TallyPrime exports
    lid_all = {r["_ID"]: r["@NAME"] for r in led_rows}
    for r in rows(M, "LEDGER.LEDGSTREGDETAILS"):
        n = lid_all.get(r.get("_PARENT_ID"))
        if n and r.get("GSTIN") and not ledger_meta[n]["gstin"]:
            ledger_meta[n]["gstin"] = r["GSTIN"]

    # income/expense ledgers must open at zero; any balance belongs in Profit & Loss A/c
    pl_moved = []
    pl_ac_name = next((n for n, mt in ledger_meta.items() if mt["bucket"] == "pl_ac"), None)
    for n, mt in ledger_meta.items():
        if mt["statement"] == "P&L" and abs(mt["opening"]) >= 0.005:
            pl_moved.append((n, mt["opening"]))
    if pl_moved:
        if not pl_ac_name:
            pl_ac_name = "Profit & Loss A/c"
            ledger_meta[pl_ac_name] = {"parent": "", "primary": "(Primary)", "bucket": "pl_ac", "statement": "BS", "path": "",
                                       "sub": pl_ac_name, "opening": 0.0, "opening_text": "", "billwise": False, "gstin": "",
                                       "pan": "", "classified_by": "predefined ledger"}
        for n, ob in pl_moved:
            ledger_meta[pl_ac_name]["opening"] += ob
            ledger_meta[n]["opening"] = 0.0

    def norm(x):
        return " ".join(unicodedata.normalize("NFC", x or "").split()).casefold()
    NL = {norm(n): n for n in ledger_meta}
    name_fixes = collections.Counter()

    def canon(name):
        """Ledger name in vouchers -> name in masters (handles renames, spacing and case)."""
        if name in ledger_meta:
            return name
        if name in rename_map:
            return rename_map[name]
        k = NL.get(norm(name))
        if k:
            name_fixes[(name, k)] += 1
            return k
        return name

    def meta(name):
        if name not in ledger_meta:
            ledger_meta[name] = {"parent": "", "primary": "(not in master)", "bucket": "unknown", "statement": "BS",
                                 "path": "", "sub": name, "opening": 0.0, "opening_text": "", "billwise": False,
                                 "gstin": "", "pan": "", "classified_by": "missing"}
        return ledger_meta[name]

    # ---- voucher types: which vouchers post to the books
    VT = {}
    for r in rows(M, "VOUCHERTYPE") + (rows(MC, "VOUCHERTYPE") if MC else []):
        if r.get("@NAME") and r["@NAME"] not in VT:
            VT[r["@NAME"]] = r
    VTL = {k.strip().lower(): v for k, v in VT.items()}
    inc_types = {x.strip().lower() for x in cfg.get("include_voucher_types") or []}
    exc_types = {x.strip().lower() for x in cfg.get("exclude_voucher_types") or []}

    def base_type(name):
        """Walk the voucher type's parents to Tally's predefined type. Returns (base, how)."""
        seen, n = set(), (name or "").strip()
        while n.lower() in VTL and n.lower() not in seen:
            seen.add(n.lower())
            r = VTL[n.lower()]
            res = (r.get("@RESERVEDNAME") or r.get("RESERVEDNAME") or "").strip()
            if res:
                return res, "voucher type master"
            p = (r.get("PARENT") or "").strip()
            if not p or p.lower() in (n.lower(), "primary"):
                return n, "voucher type master"
            n = p
        return (n, "voucher type master") if seen else (name or "", "name only")

    vt_cache = {}

    def classify_vtype(vtype):
        """Returns (include?, base, how)."""
        if vtype in vt_cache:
            return vt_cache[vtype]
        low = (vtype or "").strip().lower()
        base, how = base_type(vtype)
        if low in inc_types:
            out = (True, base, "settings: include")
        elif low in exc_types:
            out = (False, base, "settings: exclude")
        elif how == "voucher type master":
            out = (base.strip().lower() not in NON_ACCOUNTING_BASES, base, how)
        else:
            out = (not any(h in low for h in NON_ACCOUNTING_HINTS), base, "name only")
        vt_cache[vtype] = out
        return out

    # ---- vouchers
    V = {r["_ID"]: r for r in rows(T, "VOUCHER")}
    if not V:
        raise SystemExit("No vouchers found in the transactions file. Check the export (see docs/01_export_from_tally.md).")
    all_dates = sorted(d for d in (d8(v.get("DATE")) for v in V.values()) if d)
    m0 = int(cfg.get("fy_start_month", 4))

    def fy_of(d):
        return dt.date(d.year if d.month >= m0 else d.year - 1, m0, 1)

    if not as_at and cfg.get("as_at"):
        as_at = dt.date.fromisoformat(cfg["as_at"])
    if cfg.get("fy_start"):
        fy0, fy_source = dt.date.fromisoformat(cfg["fy_start"]), "settings"
    elif as_at:
        fy0, fy_source = fy_of(as_at), "as-at date"
    else:
        # the FY holding most vouchers (a stray prior-year voucher must not move the year)
        counts = collections.Counter(fy_of(d) for d in all_dates)
        fy0 = max(counts, key=lambda k: (counts[k], k))
        fy_source = "most vouchers"
    fy1 = dt.date(fy0.year + 1, fy0.month, 1) - dt.timedelta(days=1)
    as_at_source = "given"
    if not as_at:
        # default: last voucher date in the year (not today), so a stale export is not aged to today
        live = [d8(v.get("DATE")) for v in V.values() if d8(v.get("DATE")) and not yes(v.get("ISCANCELLED"))]
        live = [d for d in live if fy0 <= d <= fy1] or live
        upto = [d for d in live if d <= dt.date.today()] or live or all_dates
        as_at, as_at_source = max(upto), "last voucher date"
    as_at = min(as_at, fy1)

    by_root = collections.defaultdict(lambda: collections.defaultdict(list))
    for src, tab in GL_TABLES:
        for e in rows(T, tab):
            by_root[e["_ROOT_ID"]][src].append(e)

    def pick_lines(parts):
        """Choose the posting set Tally uses for this voucher. Returns (lines, net, how)."""
        A = [("ALLLEDGERENTRIES", e) for e in parts.get("ALLLEDGERENTRIES", [])]
        alloc = parts.get("ITEM ACCOUNTING ALLOC") or parts.get("ITEM ACCOUNTING ALLOC (INV)") or []
        Bset = [("LEDGERENTRIES", e) for e in parts.get("LEDGERENTRIES", [])] + [("ITEM ACCOUNTING ALLOC", e) for e in alloc]
        net = lambda L: sum(inr(e.get("AMOUNT")) for _, e in L)
        okA, okB = A and abs(net(A)) <= 0.5, Bset and abs(net(Bset)) <= 0.5
        if okA and okB:
            return A, net(A), "dual"
        if okA:
            return A, net(A), "A"
        if okB:
            return Bset, net(Bset), "B"
        C = A + Bset
        return C, net(C), "C"

    included, excluded = [], []
    gl = []
    fallback = 0
    unbalanced = []
    exc_moves = collections.defaultdict(lambda: collections.defaultdict(float))   # vtype -> ledger -> Dr
    for vid, v in sorted(V.items(), key=lambda kv: (d8(kv[1].get("DATE")) or dt.date.min, kv[0])):
        d = d8(v.get("DATE"))
        vtype = v.get("VOUCHERTYPENAME") or v.get("@VCHTYPE") or ""
        parts = by_root.get(vid, {})
        reason = None
        if d is None:
            reason = "no date"
        elif yes(v.get("ISCANCELLED")):
            reason = "cancelled"
        elif yes(v.get("ISDELETED")):
            reason = "deleted"
        elif yes(v.get("ISVOID")):
            reason = "void"
        elif yes(v.get("ISOPTIONAL")):
            reason = "optional"
        elif not classify_vtype(vtype)[0]:
            reason = "non-accounting voucher type"
        elif d < fy0:
            reason = "before FY start"
        elif d > fy1:
            reason = "after FY end"
        elif d > as_at:
            reason = "after as-at date (post-dated)"
        lines, net, how = pick_lines(parts)
        if not reason and not any(abs(inr(e.get("AMOUNT"))) > 0 for _, e in lines):
            reason = "no ledger amounts"
        if reason:
            excluded.append((vid, d, vtype, v.get("VOUCHERNUMBER"), reason))
            if reason == "non-accounting voucher type" and d and fy0 <= d <= as_at:
                for _, e in lines:
                    exc_moves[vtype][canon((e.get("LEDGERNAME") or "").strip())] += -inr(e.get("AMOUNT"))
            continue
        if how == "dual":
            fallback += 1
        if abs(net) > 0.5:
            unbalanced.append((vid, d, vtype, v.get("VOUCHERNUMBER"), round(-net, 2)))
        included.append(vid)
        for src, e in lines:
            led = canon((e.get("LEDGERNAME") or "").strip())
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

    # stock: from Stock-in-Hand ledgers if the company keeps them, else stock item values
    stock_ledgers = [n for n, mt in ledger_meta.items() if mt["bucket"] == "stock"]
    def item_value(MM):
        return abs(sum(-inr(r.get("OPENINGVALUE")) for r in rows(MM, "STOCKITEM")))
    stock_from_items = not any(abs(ledger_meta[n]["opening"]) > 0.5 for n in stock_ledgers) and not (
        MC and any(abs(inr(LEDC.get(n, {}).get("OPENINGBALANCE"))) > 0.5 for n in stock_ledgers))
    opening_stock = item_value(M) if stock_from_items else sum(ledger_meta[n]["opening"] for n in stock_ledgers)
    closing_stock_tally = None
    if MC:
        closing_stock_tally = item_value(MC) if stock_from_items else sum(-inr(LEDC.get(n, {}).get("OPENINGBALANCE")) for n in stock_ledgers)
    cs = {k: float(v) for k, v in (cfg.get("closing_stock") or {}).items()}
    if MC and months and months[-1] not in cs and (closing_stock_tally or opening_stock):
        cs[months[-1]] = closing_stock_tally
        notes.append(f"Closing stock of {closing_stock_tally:,.2f} taken from the closing masters export and applied to "
                     f"{months[-1]}. Add month-end values in settings for an accurate monthly gross profit.")
    stock_adj, prev = [], opening_stock
    for mm in months:
        if mm in cs:
            stock_adj.append(round(cs[mm] - prev, 2))
            prev = cs[mm]
        else:
            stock_adj.append(0.0)
    stock_applied = [mm in cs for mm in months]
    if (purch and sum(purch) or opening_stock) and not any(stock_applied):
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

    # ---- bills: computed from opening bills + vouchers; Tally's own closing bills if given
    BUCKS = ["0-30", "31-60", "61-90", "91-180", "181-365", ">365"]
    UNALLOC = "On account / unallocated"

    def bucket_of(days):
        for lim, name in [(30, "0-30"), (60, "31-60"), (90, "61-90"), (180, "91-180"), (365, "181-365")]:
            if days <= lim:
                return name
        return ">365"

    def norm_billtype(t):
        k = " ".join(t.lower().replace(".", " ").split())
        if k.startswith("agst") or k.startswith("against"):
            return "Agst Ref"
        if k.startswith("new"):
            return "New Ref"
        if k.startswith("on acc"):
            return "On Account"
        if k.startswith("adv"):
            return "Advance"
        return t

    def master_bills(MM):
        lid_ = {r["_ID"]: r["@NAME"] for r in rows(MM, "LEDGER") if r.get("@NAME")}
        out = []
        for b in rows(MM, "LEDGER.BILLALLOCATIONS"):
            led = lid_.get(b.get("_PARENT_ID"))
            if led:
                led = rename_map.get(led, led)
                out.append([led, b.get("NAME") or "(no ref)", "Opening" + (" (Advance)" if yes(b.get("ISADVANCE")) else ""),
                            d8(b.get("BILLDATE")), -inr(b.get("OPENINGBALANCE")), "master"])
        return out

    bills = [list(x) for x in master_bills(M)]   # ledger, ref, type, date (None = undated), Dr+, source
    inc = set(included)
    for tab, parent in [("VOUCHER.ALLLEDGERENTRIES.BILLALLOCATIONS", "VOUCHER.ALLLEDGERENTRIES"),
                        ("VOUCHER.LEDGERENTRIES.BILLALLOCATIONS", "VOUCHER.LEDGERENTRIES")]:
        P = {e["_ID"]: e for e in rows(T, parent)}
        for b in rows(T, tab):
            if b["_ROOT_ID"] not in inc:
                continue
            e = P.get(b["_PARENT_ID"], {})
            v = V[b["_ROOT_ID"]]
            btype = norm_billtype(b.get("BILLTYPE") or "")
            name = "(On Account)" if btype == "On Account" else (b.get("NAME") or "(no ref)")
            bills.append([canon((e.get("LEDGERNAME") or "").strip()), name, btype, d8(v.get("DATE")), -inr(b.get("AMOUNT")), "voucher"])

    def net_bills(src):
        per = collections.defaultdict(lambda: {"amount": 0.0, "date": None, "types": set()})
        for led, ref, btype, d, amt, _ in src:
            rec = per[(led, ref)]
            rec["amount"] += amt
            rec["types"].add(btype)
            if d and (rec["date"] is None or d < rec["date"]):
                rec["date"] = d
        return per

    computed_bills = net_bills(bills)
    tally_bills = net_bills(master_bills(MC)) if MC else None
    ageing_source = "Tally closing bills (closing masters)" if MC else "computed from opening bills + vouchers"

    def ageing(bucket, sign):
        names = {n for n, mt in ledger_meta.items() if mt["bucket"] == bucket}
        src = tally_bills if tally_bills is not None else computed_bills
        per = collections.defaultdict(dict)
        for (led, ref), rec in src.items():
            if led in names:
                per[led][ref] = rec
        totals = {k: 0.0 for k in BUCKS + [UNALLOC]}
        parties = []
        for led in names | set(per):
            close = sign * tb.get(led, {}).get("closing", 0.0)
            if abs(close) < 0.5 and not any(abs(r["amount"]) >= 0.5 for r in per.get(led, {}).values()):
                continue
            pb = {k: 0.0 for k in totals}
            allocated = 0.0
            for ref, rec in per.get(led, {}).items():
                a = sign * rec["amount"]
                if abs(a) < 0.5:
                    continue
                allocated += a
                if ref == "(On Account)" or rec["date"] is None:
                    pb[UNALLOC] += a      # undated opening bills cannot be aged
                else:
                    pb[bucket_of((as_at - rec["date"]).days)] += a
            pb[UNALLOC] += close - allocated
            for k in totals:
                totals[k] += pb[k]
            over90 = sum(pb[k] for k in ["91-180", "181-365", ">365"])
            parties.append({"party": led, "outstanding": round(close, 2), "over_90": round(over90, 2),
                            "unallocated": round(pb[UNALLOC], 2), "billwise": ledger_meta[led]["billwise"],
                            "buckets": {k: round(v, 2) for k, v in pb.items()}})
        parties.sort(key=lambda p: -p["outstanding"])
        return {k: round(v, 2) for k, v in totals.items()}, parties

    ar_buckets, ar_parties = ageing("debtors", 1)
    ap_buckets, ap_parties = ageing("creditors", -1)

    profit_ytd = round(sum(np_), 2)

    # ---- closing reconciliation against Tally's closing masters
    recon = None
    if MC:
        pl_names = [n for n, mt in ledger_meta.items() if mt["statement"] == "P&L"]
        tally_close = {n: -inr(r.get("OPENINGBALANCE")) for n, r in LEDC.items()}
        pl_nonzero = sum(1 for n in pl_names if abs(tally_close.get(n, 0.0)) >= 0.5)
        pl_moved_in_year = sum(1 for n in pl_names if abs(tb.get(n, {}).get("closing", 0.0)) >= 0.5)
        carried = pl_nonzero == 0 and pl_moved_in_year > 0     # Tally rolled P&L ledgers into Profit & Loss A/c
        rr = []
        for n in sorted(set(tb) | set(tally_close)):
            mt = meta(n)
            t = tb.get(n, {"opening": 0.0, "dr": 0.0, "cr": 0.0, "closing": 0.0})
            if mt["statement"] == "P&L" and carried:
                continue
            ours = t["closing"]
            theirs = tally_close.get(n)
            expected = ours
            note = ""
            if mt["bucket"] == "pl_ac" and carried:
                expected = ours - profit_ytd
                note = "includes current period profit (Tally carries it into Profit & Loss A/c)"
            elif mt["bucket"] == "stock" and not stock_from_items and theirs is not None:
                expected = theirs
                note = "closing stock ledger: value entered in Tally, used as closing stock"
            if theirs is None:
                note = "not in closing masters" if abs(ours) >= 0.5 else note
                theirs = 0.0
            rr.append({"ledger": n, "class": mt["bucket"], "group": mt["parent"], "opening": round(t["opening"], 2),
                       "debit": round(t["dr"], 2), "credit": round(t["cr"], 2), "computed_closing": round(expected, 2),
                       "tally_closing": round(theirs, 2), "difference": round(theirs - expected, 2), "note": note})
        tally_profit = None
        if pl_ac_name or carried:
            plc = next((r for r in rr if r["class"] == "pl_ac"), None)
            if plc and carried:
                tally_profit = round(-(plc["tally_closing"] - (plc["computed_closing"] + profit_ytd)), 2)
        if not carried:
            tally_profit = round(-sum(tally_close.get(n, 0.0) for n in pl_names) + (
                (closing_stock_tally or 0.0) - opening_stock), 2)
        recon = {
            "mode": "P&L ledgers carried into Profit & Loss A/c" if carried else "ledger by ledger (including P&L ledgers)",
            "rows": rr,
            "mismatched": [r for r in rr if abs(r["difference"]) >= 1],
            "tally_profit": tally_profit, "tool_profit": profit_ytd,
            "tally_closing_total": round(sum(tally_close.values()), 2),
            "closing_stock_tally": closing_stock_tally,
        }

    # ---- balance sheet summary
    bs = collections.OrderedDict()
    for name, t in tb.items():
        mt = ledger_meta[name]
        if mt["statement"] != "BS":
            continue
        row = bs.setdefault(mt["bucket"], {"label": BUCKETS[mt["bucket"]][1], "opening": 0.0, "closing": 0.0})
        row["opening"] += t["opening"]
        row["closing"] += t["closing"]
    od_ = sum(mt["opening"] for mt in ledger_meta.values()) + (opening_stock if stock_from_items else 0.0)
    if abs(od_) >= 1:
        bs["opening_diff"] = {"label": "Opening difference (Tally: Difference in opening balances / Unadjusted forex)",
                              "opening": -od_, "closing": -od_}
    if stock_from_items and (opening_stock or cs):
        bs["stock_items"] = {"label": "Closing stock (stock items)", "opening": opening_stock,
                             "closing": cs.get(months[-1], opening_stock) if months else opening_stock}

    # ---- expense breakdown (YTD)
    exp_break = collections.defaultdict(float)
    for (b, s_), mv in mv_sub.items():
        if b in ("indirect_exp", "direct_exp", "purchases"):
            exp_break[s_] += sum(mv.get(mm, 0.0) for mm in months)
    exp_break = top(exp_break, 12)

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

    B = {
        "company": company, "fy_start": fy0.isoformat(), "fy_end": fy1.isoformat(), "as_at": as_at.isoformat(),
        "first_voucher": min(x["date"] for x in gl).isoformat(), "last_voucher": last.isoformat(),
        "generated": dt.date.today().isoformat(), "currency": cfg.get("currency_symbol", "\u20b9"),
        "months": months,
        "pl": {"sales": sales, "direct_inc": dinc, "purchases": purch, "direct_exp": dexp, "stock_adj": stock_adj,
               "stock_applied": stock_applied, "gross_profit": gp, "indirect_inc": iinc, "indirect_exp": iexp,
               "net_profit": np_},
        "pl_lines": pl_lines,
        "cash": {"cash_bank": cash_bank, "od": od, "inflow": cash_in, "outflow": cash_out},
        "wc": {"receivables": receivables, "payables": payables},
        "kpi": kpi,
        "ar": {"buckets": ar_buckets, "parties": ar_parties[:top_n * 2], "source": ageing_source},
        "ap": {"buckets": ap_buckets, "parties": ap_parties[:top_n * 2], "source": ageing_source},
        "top_customers": top(cust, top_n), "top_vendors": top(vend, top_n),
        "expense_breakdown": exp_break,
        "bs": [{"bucket": k, **{kk: (round(vv, 2) if isinstance(vv, float) else vv) for kk, vv in v.items()}} for k, v in bs.items()],
        "profit_ytd": profit_ytd,
        "notes": notes, "warnings": warnings,
        "files": {"closing_masters": bool(MC)},
        # detail for checks and the workbook (not sent to the dashboard)
        "_gl": gl, "_tb": tb, "_ledger_meta": ledger_meta, "_bills": bills, "_excluded": excluded,
        "_unbalanced": unbalanced, "_groups": G, "_vouchers": V, "_included": included,
        "_ar_all": ar_parties, "_ap_all": ap_parties, "_recon": recon,
        "_computed_bills": computed_bills, "_tally_bills": tally_bills, "_pl_moved": pl_moved,
        "_new_in_year": new_in_year, "_opening_stock": opening_stock, "_stock_from_items": stock_from_items,
        "_fallback": fallback, "_per_v": per_v, "_cfg": cfg, "_fy0": fy0, "_as_at": as_at,
    }
    B["_companies"] = companies or {}
    B.update({"_renamed": renamed, "_regrouped": regrouped, "_name_fixes": dict(name_fixes), "_exc_moves": exc_moves,
              "_fy_source": fy_source, "_unparsed": list(UNPARSED), "_led_raw": LED, "_pl_ac_name": pl_ac_name})
    B["_vbase"] = {vid: classify_vtype(V[vid].get("VOUCHERTYPENAME") or V[vid].get("@VCHTYPE") or "")[1] for vid in V}
    # voucher type summary: how every type was treated, with counts and amounts
    vts = collections.OrderedDict()
    inc_set = set(included)
    for vid, v in V.items():
        vt = v.get("VOUCHERTYPENAME") or v.get("@VCHTYPE") or ""
        ok, base, how = classify_vtype(vt)
        rec = vts.setdefault(vt, {"type": vt, "base": base, "how": how, "treated_as": "included" if ok else "left out",
                                  "used": 0, "left_out": 0, "amount_left_out": 0.0})
        if vid in inc_set:
            rec["used"] += 1
        else:
            rec["left_out"] += 1
            parts = by_root.get(vid, {})
            rec["amount_left_out"] += sum(abs(inr(e.get("AMOUNT"))) for src in parts for e in parts[src]) / 2
    B["_vtypes"] = list(vts.values())
    B["_as_at_source"] = as_at_source
    from .quality import run_checks
    run_checks(B, T, M, MC)
    return B
