# How the numbers are built

Everything is plain, readable Python in `tallydash/`. No AI or internet is used when the tool runs.

```
Tally XML ──► parse.py ──► model.py ──► quality.py ──► dashboard.py  (HTML)
 (3 files)    clean +      classify,     ~35 data       excel.py      (workbook + CSV zip)
              flatten      compute,      checks +       app.py        (the local app around it)
                           reconcile     verdict
```

## 1. Reading the exports (`parse.py`)

- Tally writes UTF-16 XML with control-character entities (`&#4;` etc.) that break normal parsers. These are stripped first.
- Large files are split on `<TALLYMESSAGE>` boundaries and parsed in parallel (a 300 MB year takes about 15 seconds on a laptop).
- Every XML element becomes a row in a table named by its path: `VOUCHER`, `VOUCHER.ALLLEDGERENTRIES`, `LEDGER.BILLALLOCATIONS`, and so on. Duplicate vouchers (same GUID) are dropped.

## 2. Which vouchers count

A voucher is **left out** (and listed in the workbook's `Excluded_Vouchers` sheet) when it is:

| Reason | Why |
|---|---|
| Cancelled, deleted or optional | Tally excludes them from books |
| Non-accounting type: orders, delivery/receipt notes, stock journals, memorandum, reversing journals | They do not touch the ledger |
| Dated after the as-at date | Post-dated entries |
| Outside the financial year | Export one FY at a time |

Custom voucher types ("GST Service", "Tax Invoice", "Export Sales") are traced to Tally's predefined type through the voucher type master, including renamed predefined types (via their reserved name). The rule is inclusive: **only** orders, delivery/receipt notes, rejections, stock and manufacturing journals, physical stock, material in/out, memorandum, reversing journals and attendance are left out; every other type is counted, whatever it is called. If the voucher type master is missing, types are judged by name and a warning says so. The *How each voucher type was treated* check lists every type with what was done and why; `include_voucher_types` / `exclude_voucher_types` in settings override it.

## 3. Ledger lines (the GL)

Tally stores ledger postings in three places depending on how the voucher was entered:

| Where | Used by |
|---|---|
| `ALLLEDGERENTRIES` | vouchers entered in accounting mode |
| `LEDGERENTRIES` | party and tax lines of invoice-mode vouchers |
| `ALLINVENTORYENTRIES > ACCOUNTINGALLOCATIONS` | sales/purchase ledger lines of item invoices |

The GL is the union of all three. Reading `ALLLEDGERENTRIES` alone (a common mistake) leaves item invoices out of balance. If a voucher still does not balance, the tool tries `ALLLEDGERENTRIES` alone and counts that as a "fallback"; anything still unbalanced is listed in the `Unbalanced` sheet.

Foreign-currency amounts arrive as text such as `$36556.32 @ ₹ 87/$ = ₹ 3180399.84`; the rupee value after `=` is used.

## 4. Classifying ledgers

Each ledger is walked up the group tree until a **Tally predefined group** is found. The closest one wins:

| Predefined group | Class | Shown as |
|---|---|---|
| Sales Accounts | `sales` | Revenue |
| Direct Incomes | `direct_inc` | Revenue (part of gross profit) |
| Purchase Accounts | `purchases` | Cost |
| Direct Expenses | `direct_exp` | Cost (above gross profit) |
| Indirect Incomes | `indirect_inc` | Other income |
| Indirect Expenses | `indirect_exp` | Indirect expenses |
| Sundry Debtors | `debtors` | Receivables |
| Sundry Creditors | `creditors` | Payables |
| Bank Accounts | `bank` | Cash & bank |
| Cash-in-Hand | `cash` | Cash & bank |
| Bank OD A/c / Bank OCC A/c | `bank_od` | OD/CC drawn |
| Duties & Taxes | `taxes` | Balance sheet |
| Capital Account, Reserves & Surplus | `capital` | Balance sheet |
| Loans (Liability), Secured/Unsecured Loans | `loans` | Balance sheet |
| Fixed Assets, Investments, Stock-in-Hand | own classes | Balance sheet |
| Current Assets, Loans & Advances, Deposits | `other_ca` | Balance sheet |
| Current Liabilities, Provisions | `other_cl` | Balance sheet |

So your own groups need no setup: "Employee Costs" under Indirect Expenses is an indirect expense; "Export Customers" under Sundry Debtors is a receivable. The breakdown charts use the group directly below the predefined group (e.g. "Employee Costs").

If a primary group was created by you (not predefined), the tool uses Tally's own flags on that group (*is revenue*, *affects gross profit*, *debit nature*) to place it.

### Overrides

In `tallydash.json`:

```json
{
  "group_map":  { "Project Costs": "direct_exp" },
  "ledger_map": { "Director Current A/c": "loans" }
}
```

Valid classes: `sales, direct_inc, purchases, direct_exp, indirect_inc, indirect_exp, debtors, creditors, bank, cash, bank_od, taxes, capital, loans, fixed_assets, investments, stock, other_ca, other_cl, other_bs, suspense`.

## 5. The figures

| Figure | Calculation |
|---|---|
| Revenue | Sales Accounts + Direct Incomes (excl. GST, since GST sits in Duties & Taxes) |
| Gross profit | Revenue − Purchases − Direct expenses + stock change (if you supply closing stock) |
| Net profit | Gross profit + Other income − Indirect expenses |
| Cash & bank | Bank + Cash-in-Hand ledger balances at month end (opening + movements) |
| OD/CC drawn | Credit balance on Bank OD/OCC ledgers |
| Money in / out | Every debit / credit to bank, cash and OD ledgers, except vouchers that only move money between them (contra) |
| Receivables / payables | Sundry Debtors / Sundry Creditors balances at month end |
| DSO / DPO | Closing receivables ÷ FYTD revenue × days elapsed; closing payables ÷ FYTD (purchases + all expenses) × days. Rough indicators: receivables include GST, revenue does not |
| Top customers | Revenue in each voucher attributed to the debtor ledger in that voucher; cash sales shown separately |
| Top vendors | Purchases and expenses in each voucher attributed to the creditor ledger in that voucher (bills booked). Expenses paid directly from bank are not attributed to a vendor |
| Ageing | Bill-wise: opening bills from the ledger master plus every New Ref / Agst Ref in the year, netted per bill and aged from the bill date to the as-at date. On Account amounts and any balance not tied to a bill (ledgers without bill-wise) show as "On account / unallocated" |

## 6. Opening and closing balances

- **Openings** come from the opening masters (closing balance as opening, as on the day before the FY). If an income or expense ledger arrives with an opening, it is moved into Profit & Loss A/c and flagged.
- **Closings** shown everywhere are *computed*: opening + vouchers. Tally's closing masters are used only to prove them (see [06_data_quality.md](06_data_quality.md)), never to replace them. That way a mismatch is visible instead of silently papered over.
- **Ageing** uses Tally's own closing bills when closing masters are loaded, otherwise bills rebuilt from opening bills + vouchers.

## 7. Closing stock

Closing stock is not a voucher; Tally values it inside its reports. When closing masters are loaded, the stock value on the closing date is read from them (stock items, or Stock-in-Hand ledgers) and applied to the last month, so FYTD gross and net profit are right. For a correct *monthly* gross profit, add month-end values (from Tally's Stock Summary) in the app's Advanced settings, or in `tallydash.json`:

```json
{ "closing_stock": { "2026-04": 1250000, "2026-05": 1310000, "2026-06": 1190000 } }
```

Opening stock is taken from the opening masters. The P&L then shows a "Stock change" line.

## 8. Data checks

About 35 checks with a verdict, explained one by one in [06_data_quality.md](06_data_quality.md).

## Customising the dashboard

The dashboard is a single template: `tallydash/templates/dashboard.html`; the app is `tallydash/templates/app.html`. Charts are hand-written SVG in plain JavaScript (no libraries, no CDN) and fonts are embedded, so the file works offline and on locked-down office machines. Colours: Ink `#0C0C0F` and DA White `#F3F4F5` for surfaces, Cyprus Blue `#133B5C` as the single accent, green/amber/red only on status pills. All numbers are in one JSON block at the bottom of the generated file. To add a chart, compute the series in `model.py`, add it to the returned dict, and draw it in the template with the existing `barLine`, `hbar` or `table` helpers. Your AI assistant can do this for you; see [AI_SETUP_PROMPT.md](AI_SETUP_PROMPT.md).
