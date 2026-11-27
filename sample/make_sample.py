"""Generate a fictional company's Tally XML exports for testing.

  python sample/make_sample.py
    -> sample/Masters_Opening.xml   closing balance as opening, as on 31-Mar-2026
       sample/Masters_Closing.xml   closing balance as opening, as on 30-Nov-2026
       sample/Transactions.xml      1-Apr-2026 onwards

The files imitate real TallyPrime exports: UTF-16 with BOM, &#4; control
entities, reserved groups, invoice-mode and accounting-mode vouchers,
bill-wise references, stock items, a cancelled voucher, a sales order and a
post-dated entry. Closing balances are worked out here independently of the
tool, the way Tally would export them (income/expense ledgers rolled into
Profit & Loss A/c), so the closing reconciliation is a genuine test.

A few data quality problems are planted on purpose so the checks have
something to find: an Agst Ref to a bill that does not exist, a debtor without
bill-wise details, a day of negative petty cash, a duplicate purchase number
and a journal through the bank. All names and numbers are made up.
"""
import datetime as dt
import os
import random
from xml.sax.saxutils import escape as x

random.seed(7)
OUT = os.path.dirname(os.path.abspath(__file__))
CO = "Demo Engineering Pvt Ltd"
FY0 = dt.date(2026, 4, 1)
LAST = dt.date(2026, 11, 20)
CLOSE = dt.date(2026, 11, 30)          # "closing balance as on" date of the closing masters
OPEN_STOCK, CLOSE_STOCK = 500000.0, 620000.0

RESERVED = [
    ("Capital Account", "", "No", "No", "No"), ("Reserves & Surplus", "Capital Account", "No", "No", "No"),
    ("Current Assets", "", "No", "No", "Yes"), ("Bank Accounts", "Current Assets", "No", "No", "Yes"),
    ("Cash-in-Hand", "Current Assets", "No", "No", "Yes"), ("Deposits (Asset)", "Current Assets", "No", "No", "Yes"),
    ("Stock-in-Hand", "Current Assets", "No", "No", "Yes"), ("Sundry Debtors", "Current Assets", "No", "No", "Yes"),
    ("Loans & Advances (Asset)", "Current Assets", "No", "No", "Yes"),
    ("Current Liabilities", "", "No", "No", "No"), ("Duties & Taxes", "Current Liabilities", "No", "No", "No"),
    ("Provisions", "Current Liabilities", "No", "No", "No"), ("Sundry Creditors", "Current Liabilities", "No", "No", "No"),
    ("Loans (Liability)", "", "No", "No", "No"), ("Bank OD A/c", "Loans (Liability)", "No", "No", "No"),
    ("Secured Loans", "Loans (Liability)", "No", "No", "No"), ("Unsecured Loans", "Loans (Liability)", "No", "No", "No"),
    ("Fixed Assets", "", "No", "No", "Yes"), ("Investments", "", "No", "No", "Yes"),
    ("Suspense A/c", "", "No", "No", "No"), ("Branch / Divisions", "", "No", "No", "No"),
    ("Misc. Expenses (ASSET)", "", "No", "No", "Yes"),
    ("Sales Accounts", "", "Yes", "Yes", "No"), ("Purchase Accounts", "", "Yes", "Yes", "Yes"),
    ("Direct Incomes", "", "Yes", "Yes", "No"), ("Direct Expenses", "", "Yes", "Yes", "Yes"),
    ("Indirect Incomes", "", "Yes", "No", "No"), ("Indirect Expenses", "", "Yes", "No", "Yes"),
]
CUSTOM = [("Employee Costs", "Indirect Expenses"), ("Office & Admin", "Indirect Expenses"), ("Finance Costs", "Indirect Expenses"),
          ("Domestic Customers", "Sundry Debtors"), ("Export Customers", "Sundry Debtors")]

CUSTOMERS = [("Aravind Solar Parks Ltd", "Domestic Customers", 260000), ("Kaveri Wind Energy LLP", "Domestic Customers", 180000),
             ("Nilgiri Power Systems", "Domestic Customers", 90000), ("Coromandel Grid Co", "Domestic Customers", 70000),
             ("Deccan Infra Projects", "Domestic Customers", 0), ("Gulf Renewables FZE", "Export Customers", 0)]
VENDORS = [("Shakti Electricals", 120000), ("Precision Cables Pvt Ltd", 80000), ("CloudNine Hosting", 50000),
           ("Metro Logistics", 0), ("Prime Office Spaces", 0)]

LEDGERS = [  # name, parent, opening (Dr +), billwise
    ("Share Capital", "Capital Account", -1000000, False), ("Profit & Loss A/c", "", -1000000, False),
    ("HDFC Bank Current A/c", "Bank Accounts", 800000, False), ("Petty Cash", "Cash-in-Hand", 50000, False),
    ("SBI Cash Credit A/c", "Bank OD A/c", -300000, False), ("Office Furniture", "Fixed Assets", 300000, False),
    ("Rent Deposit", "Deposits (Asset)", 300000, False),
    ("Output CGST", "Duties & Taxes", 0, False), ("Output SGST", "Duties & Taxes", 0, False), ("Output IGST", "Duties & Taxes", 0, False),
    ("Input CGST", "Duties & Taxes", 0, False), ("Input SGST", "Duties & Taxes", 0, False), ("Input IGST", "Duties & Taxes", 0, False),
    ("TDS Payable", "Duties & Taxes", 0, False),
    ("Sales - Software Services", "Sales Accounts", 0, False), ("Sales - Hardware", "Sales Accounts", 0, False),
    ("Export Sales", "Sales Accounts", 0, False),
    ("Purchase - Hardware", "Purchase Accounts", 0, False), ("Freight Inward", "Direct Expenses", 0, False),
    ("Salaries", "Employee Costs", 0, False), ("PF Employer Contribution", "Employee Costs", 0, False),
    ("Rent", "Office & Admin", 0, False), ("Cloud & Software Subscriptions", "Office & Admin", 0, False),
    ("Travel & Conveyance", "Office & Admin", 0, False), ("Interest on Cash Credit", "Finance Costs", 0, False),
    ("Bank Charges", "Finance Costs", 0, False), ("Interest Income", "Indirect Incomes", 0, False),
    ("Salary Payable", "Provisions", 0, False), ("Walk-in Customers", "Domestic Customers", 0, False),
]
for n, p, ob in CUSTOMERS:
    LEDGERS.append((n, p, ob, True))
for n, ob in VENDORS:
    LEDGERS.append((n, "Sundry Creditors", -ob, True))

VTYPES = [("Sales", "Sales"), ("Purchase", "Purchase"), ("Payment", "Payment"), ("Receipt", "Receipt"), ("Contra", "Contra"),
          ("Journal", "Journal"), ("Credit Note", "Credit Note"), ("Debit Note", "Debit Note"), ("Sales Order", "Sales Order"),
          ("Memorandum", "Memorandum"), ("GST Sales", "Sales"), ("Salary JV", "Journal")]


def amt(v):  # Tally sign: Dr negative
    return f"{-v:.2f}"


def env(report, body):
    return ("<ENVELOPE>\r\n <HEADER>\r\n  <TALLYREQUEST>Import Data</TALLYREQUEST>\r\n </HEADER>\r\n <BODY>\r\n  <IMPORTDATA>\r\n"
            f"   <REQUESTDESC>\r\n    <REPORTNAME>{report}</REPORTNAME>\r\n    <STATICVARIABLES>\r\n"
            f"     <SVCURRENTCOMPANY>{x(CO)}</SVCURRENTCOMPANY>\r\n    </STATICVARIABLES>\r\n   </REQUESTDESC>\r\n"
            f"   <REQUESTDATA>\r\n{body}   </REQUESTDATA>\r\n  </IMPORTDATA>\r\n </BODY>\r\n</ENVELOPE>\r\n")


def write(name, text):
    with open(os.path.join(OUT, name), "wb") as f:
        f.write(b"\xff\xfe" + text.encode("utf-16-le"))


def opening_bills():
    out = []   # ledger, ref, date, amount Dr+
    for i, (n, p, ob, bw) in enumerate(LEDGERS):
        if bw and ob:
            left, k = ob, 0
            while abs(left) > 0.5:
                part = left if abs(left) < 60000 else (60000 if left > 0 else -60000)
                out.append((n, f"OB-{i}-{k}", FY0 - dt.timedelta(days=20 + 45 * k), part))
                left -= part
                k += 1
    return out


def masters(fname, balances, bills, stock_value):
    """balances: ledger -> Dr+ amount; bills: (ledger, ref, date, Dr+)."""
    m = []
    for gi, (n, p, rev, gp, dp) in enumerate(RESERVED):
        parent = x(p) if p else "&#4; Primary"
        m.append(f'<TALLYMESSAGE xmlns:UDF="TallyUDF"><GROUP NAME="{x(n)}" RESERVEDNAME="{x(n)}" ACTION="Create">'
                 f'<GUID>g-{gi}</GUID><PARENT>{parent}</PARENT><ISREVENUE>{rev}</ISREVENUE>'
                 f'<AFFECTSGROSSPROFIT>{gp}</AFFECTSGROSSPROFIT><ISDEEMEDPOSITIVE>{dp}</ISDEEMEDPOSITIVE>'
                 f'<LANGUAGENAME.LIST><NAME.LIST TYPE="String"><NAME>{x(n)}</NAME></NAME.LIST></LANGUAGENAME.LIST></GROUP></TALLYMESSAGE>\r\n')
    for gi, (n, p) in enumerate(CUSTOM, 100):
        m.append(f'<TALLYMESSAGE xmlns:UDF="TallyUDF"><GROUP NAME="{x(n)}" RESERVEDNAME="" ACTION="Create"><GUID>g-{gi}</GUID>'
                 f'<PARENT>{x(p)}</PARENT><ISREVENUE>No</ISREVENUE></GROUP></TALLYMESSAGE>\r\n')
    by_led = {}
    for led, ref, d, a in bills:
        by_led.setdefault(led, []).append((ref, d, a))
    for i, (n, p, _, bw) in enumerate(LEDGERS):
        ob = round(balances.get(n, 0.0), 2)
        bl = "".join(f"<BILLALLOCATIONS.LIST><NAME>{x(ref)}</NAME><BILLDATE>{d:%Y%m%d}</BILLDATE>"
                     f"<OPENINGBALANCE>{amt(a)}</OPENINGBALANCE><ISADVANCE>No</ISADVANCE></BILLALLOCATIONS.LIST>"
                     for ref, d, a in by_led.get(n, []) if abs(a) >= 0.005)
        parent = x(p) if p else "&#4; Primary"
        gst = "" if p != "Domestic Customers" or not bw else f"<PARTYGSTIN>29ABCDE{i:04d}F1Z5</PARTYGSTIN>"
        m.append(f'<TALLYMESSAGE xmlns:UDF="TallyUDF"><LEDGER NAME="{x(n)}" RESERVEDNAME="" ACTION="Create"><GUID>l-{i}</GUID>'
                 f'<PARENT>{parent}</PARENT><ISBILLWISEON>{"Yes" if bw else "No"}</ISBILLWISEON>{gst}'
                 f'<OPENINGBALANCE>{amt(ob) if ob else ""}</OPENINGBALANCE>{bl}'
                 f'<LANGUAGENAME.LIST><NAME.LIST TYPE="String"><NAME>{x(n)}</NAME></NAME.LIST></LANGUAGENAME.LIST></LEDGER></TALLYMESSAGE>\r\n')
    for i, (n, p) in enumerate(VTYPES):
        m.append(f'<TALLYMESSAGE xmlns:UDF="TallyUDF"><VOUCHERTYPE NAME="{x(n)}" RESERVEDNAME="{x(n) if n == p else ""}">'
                 f'<GUID>vt-{i}</GUID><PARENT>{x(p)}</PARENT><ISACTIVE>Yes</ISACTIVE></VOUCHERTYPE></TALLYMESSAGE>\r\n')
    m.append('<TALLYMESSAGE xmlns:UDF="TallyUDF"><STOCKITEM NAME="Data Logger DL-200"><GUID>si-1</GUID><PARENT>&#4; Primary</PARENT>'
             f'<OPENINGVALUE>{amt(stock_value)}</OPENINGVALUE></STOCKITEM></TALLYMESSAGE>\r\n')
    write(fname, env("All Masters", "".join(m)))


class Vch:
    n = 0

    def __init__(self, vtype, d, party="", narration="", invoice=False, flags=None, no=None):
        Vch.n += 1
        self.id = Vch.n
        self.vtype, self.d, self.party, self.narr, self.invoice = vtype, d, party, narration, invoice
        self.flags = flags or {}
        self.lines = []      # (table, ledger, dr_amount, bills)
        self.items = []      # (item, qty, rate, ledger, amount Dr+)
        self.no = no or f"{vtype[:3].upper()}/{self.id:04d}"

    def line(self, ledger, dr, bills=None, table=None):
        self.lines.append((table or ("LEDGERENTRIES" if self.invoice else "ALLLEDGERENTRIES"), ledger, dr, bills or []))
        return self

    def xml(self):
        flags = "".join(f"<{k}>{v}</{k}>" for k, v in self.flags.items())
        s = (f'<TALLYMESSAGE xmlns:UDF="TallyUDF"><VOUCHER REMOTEID="r-{self.id}" VCHTYPE="{x(self.vtype)}" ACTION="Create">'
             f'<DATE>{self.d:%Y%m%d}</DATE><GUID>v-{self.id}</GUID><VOUCHERTYPENAME>{x(self.vtype)}</VOUCHERTYPENAME>'
             f'<VOUCHERNUMBER>{self.no}</VOUCHERNUMBER><PARTYLEDGERNAME>{x(self.party)}</PARTYLEDGERNAME>'
             + (f'<NARRATION>{x(self.narr)}&#13;&#10;</NARRATION>' if self.narr else '') + f'<PERSISTEDVIEW>{"Invoice Voucher View" if self.invoice else "Accounting Voucher View"}</PERSISTEDVIEW>'
             f'<ISINVOICE>{"Yes" if self.invoice else "No"}</ISINVOICE>{flags}')
        for item, qty, rate, led, a in self.items:
            s += (f"<ALLINVENTORYENTRIES.LIST><STOCKITEMNAME>{x(item)}</STOCKITEMNAME><RATE>{rate:.2f}/Nos</RATE>"
                  f"<AMOUNT>{amt(a)}</AMOUNT><ACTUALQTY> {qty} Nos</ACTUALQTY><BILLEDQTY> {qty} Nos</BILLEDQTY>"
                  f"<ACCOUNTINGALLOCATIONS.LIST><LEDGERNAME>{x(led)}</LEDGERNAME><ISDEEMEDPOSITIVE>{'Yes' if a > 0 else 'No'}</ISDEEMEDPOSITIVE>"
                  f"<AMOUNT>{amt(a)}</AMOUNT></ACCOUNTINGALLOCATIONS.LIST></ALLINVENTORYENTRIES.LIST>")
        for table, led, dr, bills in self.lines:
            b = "".join(f"<BILLALLOCATIONS.LIST><NAME>{x(n)}</NAME><BILLTYPE>{t}</BILLTYPE><AMOUNT>{amt(a)}</AMOUNT></BILLALLOCATIONS.LIST>"
                        for n, t, a in bills)
            s += (f"<{table}.LIST><LEDGERNAME>{x(led)}</LEDGERNAME><ISDEEMEDPOSITIVE>{'Yes' if dr > 0 else 'No'}</ISDEEMEDPOSITIVE>"
                  f"<AMOUNT>{amt(dr)}</AMOUNT>{b}</{table}.LIST>")
        return s + "</VOUCHER></TALLYMESSAGE>\r\n"


def transactions():
    vs = []
    open_ar = {n: [] for n, _, _ in CUSTOMERS}
    open_ap = {n: [] for n, _ in VENDORS}
    for i, (n, p, ob, bw) in enumerate(LEDGERS):
        if bw and ob:
            left, k = ob, 0
            while abs(left) > 0.5:
                part = left if abs(left) < 60000 else (60000 if left > 0 else -60000)
                (open_ar if ob > 0 else open_ap)[n].append([f"OB-{i}-{k}", abs(part), FY0 - dt.timedelta(days=20 + 45 * k)])
                left -= part
                k += 1
    month = FY0
    while month <= LAST:
        days = [month + dt.timedelta(days=k) for k in range(28)]
        growth = 1 + 0.06 * ((month.month - 4) % 12)
        # sales
        for _ in range(random.randint(6, 9)):
            cust, grp, _ = random.choice(CUSTOMERS)
            d = random.choice(days)
            if d > LAST:
                continue
            export = grp == "Export Customers"
            ref = f"INV-{Vch.n + 1:04d}"
            if random.random() < 0.5:   # invoice mode, hardware: party + tax via LEDGERENTRIES, sales via item allocation
                qty = random.randint(2, 12)
                rate = random.choice([18500, 22000, 26500])
                base = qty * rate
                gst = 0 if export else round(base * 0.18, 2)
                v = Vch("GST Sales", d, cust, f"Supply of data loggers to {cust}", invoice=True)
                v.items.append(("Data Logger DL-200", qty, rate, "Export Sales" if export else "Sales - Hardware", -base))
                v.line(cust, base + gst, [(ref, "New Ref", base + gst)])
            else:                       # accounting mode, services
                base = round(random.uniform(80000, 320000) * growth, -2)
                gst = 0 if export else round(base * 0.18, 2)
                v = Vch("Sales", d, cust, f"SCADA software services - {month:%b %Y}")
                v.line(cust, base + gst, [(ref, "New Ref", base + gst)])
                v.line("Export Sales" if export else "Sales - Software Services", -base)
            if gst:
                if random.random() < 0.7:
                    v.line("Output CGST", -gst / 2).line("Output SGST", -gst / 2)
                else:
                    v.line("Output IGST", -gst)
            vs.append(v)
            open_ar[cust].append([ref, base + gst, d])
        # receipts: customers pay most bills 30-75 days after invoice; some part-pay, some pay on account
        for cust in open_ar:
            for bill in list(open_ar[cust]):
                ref, bal, bd = bill
                if (month - bd).days < random.randint(25, 75) or random.random() < 0.2:
                    continue
                d = min(LAST, month + dt.timedelta(days=random.randint(5, 27)))
                pay = bal if random.random() < 0.85 else round(bal * 0.5, 2)
                bills = [(ref, "Agst Ref", -pay)]
                extra = 25000.0 if random.random() < 0.05 else 0.0
                if extra:
                    bills.append(("", "On Account", -extra))
                vs.append(Vch("Receipt", d, cust, f"Received from {cust}").line(cust, -(pay + extra), bills)
                          .line("HDFC Bank Current A/c", pay + extra))
                bill[1] -= pay
                if bill[1] < 0.5:
                    open_ar[cust].remove(bill)
        # purchases
        for _ in range(random.randint(3, 5)):
            ven = random.choice(VENDORS[:3])[0]
            d = random.choice(days)
            if d > LAST:
                continue
            base = round(random.uniform(40000, 210000), -2)
            led = {"CloudNine Hosting": "Cloud & Software Subscriptions"}.get(ven, "Purchase - Hardware")
            gst = round(base * 0.18, 2)
            ref = f"{ven[:3].upper()}-{Vch.n:04d}"
            v = Vch("Purchase", d, ven, f"Bill from {ven}").line(ven, -(base + gst), [(ref, "New Ref", -(base + gst))])
            v.line(led, base).line("Input CGST", gst / 2).line("Input SGST", gst / 2)
            vs.append(v)
            open_ap[ven].append([ref, base + gst, d])
        d = month + dt.timedelta(days=9)
        vs.append(Vch("Purchase", d, "Metro Logistics", "Freight on inward material")
                  .line("Metro Logistics", -11800, [(f"ML-{month:%m}", "New Ref", -11800)]).line("Freight Inward", 10000).line("Input IGST", 1800))
        open_ap["Metro Logistics"].append([f"ML-{month:%m}", 11800, d])
        # rent bill + payment
        vs.append(Vch("Journal", month, "Prime Office Spaces", "Office rent").line("Rent", 150000)
                  .line("TDS Payable", -15000).line("Prime Office Spaces", -135000, [(f"RENT-{month:%m}", "New Ref", -135000)]))
        vs.append(Vch("Payment", month + dt.timedelta(days=4), "Prime Office Spaces", "Rent paid")
                  .line("Prime Office Spaces", 135000, [(f"RENT-{month:%m}", "Agst Ref", 135000)]).line("HDFC Bank Current A/c", -135000))
        # vendor payments (oldest first)
        for ven in open_ap:
            if open_ap[ven] and ven != "Prime Office Spaces" and random.random() < 0.65:
                ref, bal, _ = open_ap[ven][0]
                d = min(LAST, month + dt.timedelta(days=random.randint(12, 27)))
                bank = "SBI Cash Credit A/c" if random.random() < 0.4 else "HDFC Bank Current A/c"
                vs.append(Vch("Payment", d, ven, f"Paid to {ven}").line(ven, bal, [(ref, "Agst Ref", bal)]).line(bank, -bal))
                open_ap[ven].pop(0)
        # salaries
        sal = round(420000 * (1 + 0.03 * ((month.month - 4) % 12)), -2)
        eom = (month.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
        if eom <= LAST:
            vs.append(Vch("Salary JV", eom, "", f"Salary for {month:%B %Y}").line("Salaries", sal)
                      .line("PF Employer Contribution", round(sal * 0.06, 2)).line("Salary Payable", -round(sal * 1.06, 2)))
        if month > FY0:
            prev = round(420000 * (1 + 0.03 * ((month.month - 5) % 12)), -2)
            vs.append(Vch("Payment", month + dt.timedelta(days=1), "", "Salary paid").line("Salary Payable", round(prev * 1.06, 2))
                      .line("HDFC Bank Current A/c", -round(prev * 1.06, 2)))
        # bank items, contra, travel
        vs.append(Vch("Journal", month + dt.timedelta(days=27), "", "Interest on CC").line("Interest on Cash Credit", 3150).line("SBI Cash Credit A/c", -3150))
        vs.append(Vch("Payment", month + dt.timedelta(days=15), "", "Bank charges").line("Bank Charges", 590).line("HDFC Bank Current A/c", -590))
        vs.append(Vch("Contra", month + dt.timedelta(days=3), "", "Cash withdrawn").line("Petty Cash", 30000).line("HDFC Bank Current A/c", -30000))
        tr = round(random.uniform(9000, 26000), 2)
        vs.append(Vch("Payment", month + dt.timedelta(days=18), "", "Local travel").line("Travel & Conveyance", tr).line("Petty Cash", -tr))
        if month.month in (6, 9):
            vs.append(Vch("Receipt", month + dt.timedelta(days=20), "", "FD interest").line("HDFC Bank Current A/c", 18400).line("Interest Income", -18400))
        month = (month.replace(day=28) + dt.timedelta(days=4)).replace(day=1)

    # planted data quality problems (the checks should find each of these)
    vs.append(Vch("Receipt", dt.date(2026, 9, 12), "Coromandel Grid Co", "Receipt quoting a wrong invoice number")
              .line("Coromandel Grid Co", -40000, [("INV-9999", "Agst Ref", -40000)]).line("HDFC Bank Current A/c", 40000))
    for d, amt_ in [(dt.date(2026, 6, 9), 36000.0), (dt.date(2026, 8, 21), 52000.0)]:
        vs.append(Vch("Sales", d, "Walk-in Customers", "Counter sale of spares")
                  .line("Walk-in Customers", amt_ * 1.18).line("Sales - Hardware", -amt_)
                  .line("Output CGST", -amt_ * 0.09).line("Output SGST", -amt_ * 0.09))
    vs.append(Vch("Payment", dt.date(2026, 5, 2), "", "Site visit advance paid in cash")
              .line("Travel & Conveyance", 95000).line("Petty Cash", -95000))
    first_pur = next(v for v in vs if v.vtype == "Purchase" and v.d.month == 7)
    vs.append(Vch("Purchase", dt.date(2026, 7, 25), "Shakti Electricals", "Cable trays", no=first_pur.no)
              .line("Shakti Electricals", -59000, [("SHA-DUP1", "New Ref", -59000)]).line("Purchase - Hardware", 50000)
              .line("Input CGST", 4500).line("Input SGST", 4500))
    vs.append(Vch("Journal", dt.date(2026, 10, 31), "", "").line("Bank Charges", 1180).line("HDFC Bank Current A/c", -1180))

    # things the tool must leave out
    vs.append(Vch("Sales", dt.date(2026, 7, 10), "Nilgiri Power Systems", "Raised in error", flags={"ISCANCELLED": "Yes"})
              .line("Nilgiri Power Systems", 100000).line("Sales - Software Services", -100000))
    vs.append(Vch("Sales Order", dt.date(2026, 8, 5), "Deccan Infra Projects", "Order for 40 loggers")
              .line("Deccan Infra Projects", 900000).line("Sales - Hardware", -900000))
    vs.append(Vch("Payment", dt.date(2026, 12, 15), "", "Post-dated advance tax", flags={"ISPOSTDATED": "Yes"})
              .line("TDS Payable", 45000).line("HDFC Bank Current A/c", -45000))
    random.shuffle(vs)
    write("Transactions.xml", env("Vouchers", "".join(v.xml() for v in vs)))
    return vs


def closing_position(vs):
    """Work out Tally's closing balances and open bills as on CLOSE, independently of the tool."""
    parent = {n: p for n, p, _, _ in LEDGERS}
    bal = {n: float(ob) for n, _, ob, _ in LEDGERS}
    bills = {}
    for led, ref, d, a in opening_bills():
        bills[(led, ref)] = [a, d]
    for v in vs:
        if v.flags.get("ISCANCELLED") == "Yes" or v.vtype == "Sales Order" or v.d > CLOSE:
            continue
        for _, led, dr, bl in v.lines:
            bal[led] += dr
            for ref, t, a in bl:
                if t == "On Account":
                    continue
                rec = bills.setdefault((led, ref), [0.0, v.d])
                rec[0] += a
                rec[1] = min(rec[1], v.d)
        for _, _, _, led, a in v.items:
            bal[led] += a
    pl_groups = {"Sales Accounts", "Purchase Accounts", "Direct Expenses", "Indirect Expenses", "Indirect Incomes",
                 "Employee Costs", "Office & Admin", "Finance Costs"}
    pl = sum(b for n, b in bal.items() if parent[n] in pl_groups)          # Dr+ : net loss positive
    profit = -pl + (CLOSE_STOCK - OPEN_STOCK)
    for n in bal:
        if parent[n] in pl_groups:
            bal[n] = 0.0                                                    # rolled into P&L A/c, as Tally does
    bal["Profit & Loss A/c"] -= profit
    open_b = [(led, ref, d, round(a, 2)) for (led, ref), (a, d) in bills.items() if abs(a) >= 0.005]
    return bal, open_b, profit


if __name__ == "__main__":
    masters("Masters_Opening.xml", {n: ob for n, _, ob, _ in LEDGERS}, opening_bills(), OPEN_STOCK)
    vs = transactions()
    bal, bills, profit = closing_position(vs)
    masters("Masters_Closing.xml", bal, bills, CLOSE_STOCK)
    print(f"Wrote Masters_Opening.xml, Transactions.xml ({len(vs)} vouchers), Masters_Closing.xml for {CO}")
    print(f"Closing as on {CLOSE:%d-%b-%Y}: profit {profit:,.2f}, closing TB + stock = {sum(bal.values()) + CLOSE_STOCK:,.2f}")
