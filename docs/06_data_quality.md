# Data quality checks

A dashboard is only as good as the books under it. Most Tally files have small problems that never show up in Tally's own reports but quietly distort MIS: receipts not matched to invoices, a ledger under the wrong group, cash that dips below zero for two days, a duplicate invoice number. This tool runs about 35 checks before it draws a single chart, and tells you what each finding means and how to fix it in Tally.

## The verdict

| Verdict | Meaning |
|---|---|
| **Clean** | Every check passed. |
| **Review before use** | The books tie out with Tally. One or more *warnings* affect a specific view (usually ageing or cash). Read them before sharing. |
| **Not reliable** | A *critical* check failed: the numbers do not tie out. Fix it before using anything. |

Severity of each check:

- **Critical**: if this fails, totals are wrong (unbalanced vouchers, opening difference, closing mismatch with Tally).
- **Warning**: totals are right, but a specific view is distorted (ageing, cash, classification).
- **Info**: worth knowing, not an error.

Every finding comes with the list behind it: in the app (first 50 rows), and in full in the Excel pack (the `Checks` sheet, with one `DQ_` sheet per finding).

---

## 1. Files and coverage

| Check | Severity | What it catches |
|---|---|---|
| Same company in every file | Critical | Opening masters from one company, vouchers from another. |
| Closing masters loaded | Warning | Without them nothing proves the numbers match Tally. |
| Transactions run up to the as-at date | Warning | Transactions export period shorter than the closing date: recent entries missing. |
| All vouchers fall in the financial year | Warning | Vouchers from another year in the file. The year is taken from settings, the as-at date, or the year holding most vouchers (never from one stray voucher). |
| Every month has vouchers | Warning | Wrong export period, or books not written for a month. |
| Vouchers left out of the figures | Info | Cancelled, optional, orders, memos, post-dated. Listed so you can see nothing real was dropped. |
| How each voucher type was treated | Info | Every voucher type with the predefined type it traces to, whether it was counted, and the value left out. This is where a custom type like "GST Service" shows up. |
| Every voucher type is found in the masters export | Critical when the guessed types carry amounts | Voucher type master missing, so types were judged by name only. |
| No voucher type with posted amounts is left out on a guess | Warning | A type dropped by name or by a setting while its vouchers carry ledger amounts. |

## 2. Opening position

| Check | Severity | What it catches |
|---|---|---|
| Opening trial balance nets to zero | Critical (warning when forex openings exist) | Ledger openings + opening stock must net to zero. With foreign-currency openings, Tally keeps the rupee rounding outside ledgers as *Unadjusted Forex Gain/Loss*; if the difference equals that line, accept it with `accept_opening_difference`. |
| Opening balances in foreign currency | Warning | Openings stored as `$X @ rate = ₹Y`. A wrong stored rate is the usual cause of an opening difference. |
| Income and expense ledgers open at zero | Warning | Opening masters exported as on the wrong date or without "closing balance as opening". The tool moves any such balance into Profit & Loss A/c so the P&L stays clean, and tells you. |
| Opening bills add up to opening balances | Warning | A party's opening bill-wise details do not total its opening balance. The gap has no date and cannot be aged. |
| Ledgers created during the year | Info | Ledgers that exist only in the closing masters; opening taken as zero. |

## 3. Transaction integrity

| Check | Severity | What it catches |
|---|---|---|
| Every amount could be read | Critical | An amount text the tool could not parse (it would otherwise count as zero). Formats handled: commas, Dr/Cr, (-), Rs./₹, forex "$X @ rate = ₹Y". |
| Every voucher balances | Critical | A voucher whose debits and credits differ after reading all three places Tally stores postings. |
| Total debits equal total credits | Critical | The double-entry test over the year. |
| Every ledger in vouchers exists in masters | Critical | Masters exported as "accounting masters" only, or before new ledgers were created. |
| Voucher numbers are unique within each voucher type | Warning | Duplicate invoice numbers: a GST and audit issue, often a double entry. |
| Vouchers stored in two views read once | Info | Some vouchers carry the same postings in the accounting view and the invoice view. One complete, balanced set is used so nothing is counted twice. |

## 4. Closing reconciliation with Tally (needs closing masters)

This is the strongest test. For every balance sheet ledger:

> **opening (from opening masters) + debits − credits (from vouchers) = closing (from closing masters)**

| Check | Severity | What it catches |
|---|---|---|
| Opening and closing masters agree on ledgers with no entries | Critical | A ledger with no entries this year must close where it opened. If many differ, a masters file was exported wrongly: usually the closing file with *Export closing balance as opening balance* = No, which carries balances from the start of the books. Checked first so you fix the export before chasing ledger differences. |
| Closing masters differ from opening masters where entries were made | Critical | Closing masters exported for the opening date: ledgers with entries show no movement. |
| No left-out voucher type is counted by Tally | Critical | If adding a left-out type's postings makes the closing balances agree with Tally, Tally counts that type. Names the type to add to `include_voucher_types`. This is the safety net for unusual custom types. |
| Ledger closing balances match Tally | Critical | Any ledger where the rebuilt closing differs from Tally's by ₹1 or more. Shows opening, debit, credit, computed, Tally and difference per ledger. |
| Profit matches Tally | Critical | Net profit after stock change must equal the profit Tally carried into Profit & Loss A/c. If ledgers match but profit does not, closing stock is the usual cause. |
| Tally's closing trial balance nets to zero | Warning | If Tally's own closing does not net, the problem is inside Tally (forex, opening difference), not this tool. |

How income and expense ledgers are handled: when Tally exports "closing balance as opening", it rolls income and expense ledgers into Profit & Loss A/c (they show zero, P&L A/c carries the profit). The tool detects this and checks P&L A/c moved by exactly the year's profit. If your export keeps P&L ledger balances instead, it compares them ledger by ledger. The method used is printed on the check.

Usual causes of a mismatch, in order: closing masters exported for a different date than the as-at date; transactions period shorter than the closing date; a voucher entered or changed between exports; forex revaluation. Export all three files together for the same date.

## 5. Receivables and payables

This is where most real-world Tally data is weakest, and where dashboards most often mislead.

| Check | Severity | What it catches |
|---|---|---|
| Ledger balance vs bill-wise outstanding | Warning | **The ageing gap.** Part of a party's balance not tied to any bill: On Account receipts, unadjusted advances, payments not matched Agst Ref. That amount has no age, so it sits in "unallocated". Reported per party, with the total and % of receivables. |
| Party ledgers without bill-wise details | Warning | Bill-wise switched off: the whole balance cannot be aged. |
| Parties with a credit balance (debtors) / debit balance (creditors) | Info | Usually genuine advances; sometimes a receipt or payment posted to the wrong party. |
| Receivables older than one year | Info | Provisioning candidates; banks usually exclude them from drawing power. |
| Agst Ref entries point to an existing bill | Warning | A receipt "against" a bill number that was never raised (typo in the reference). Creates a phantom negative bill in ageing. |
| Each bill reference is raised once | Warning | The same New Ref twice on one party: two invoices merged into one bill, or a duplicate entry. |
| Bill-wise outstanding matches Tally | Warning | Every open bill rebuilt from vouchers vs Tally's own closing bills. |

When closing masters are loaded, the dashboard ages receivables and payables from **Tally's own closing bills** (with their bill dates). Without them, bills are rebuilt from opening bills plus every New Ref / Agst Ref in the year. Either way, receivables on the dashboard always equal the ledger balance; the part that cannot be explained by bills is shown openly as "On account / unallocated" instead of being hidden.

## 6. Cash and bank

| Check | Severity | What it catches |
|---|---|---|
| Cash-in-hand never goes negative | Warning | Day-by-day cash balance below zero: a receipt entered late or a payment wrongly booked to cash. A favourite of auditors and tax officers. |
| Bank and cash moved only through payment, receipt or contra | Info | Journals touching bank or cash, easy to miss in bank reconciliation. |
| Suspense account is clear | Warning | Unclassified entries; the P&L or balance sheet is short by that amount. |

## 7. Masters and classification

| Check | Severity | What it catches |
|---|---|---|
| Every ledger maps to a predefined Tally group | Warning | A ledger under a primary group you created, which the tool could only place in "other balance sheet items". Fix with `group_map` in settings. |
| Ledgers placed using group nature flags | Info | Custom income/expense primary groups placed using Tally's own nature flags. |
| Active parties have a GSTIN in masters | Info | For registered parties, a missing GSTIN costs input credit and breaks GSTR reconciliation. |
| Ledgers kept their group during the year | Warning | Ledger moved to another group mid-year. The current grouping (closing masters) is used, as in Tally's own reports. |
| Ledger names match across files | Info | Ledgers renamed during the year (matched by Tally GUID) and names differing only in case or spacing. |
| Customer, vendor and bank ledgers sit in the right groups | Warning | Ledgers with bill-wise details, a GSTIN or bank details outside Sundry Debtors/Creditors or Bank Accounts. |
| Profit & Loss A/c identified | Info | Which ledger holds prior-year profit, also when renamed (via its reserved name). |
| Vouchers carry a narration | Info | The audit trail; flags if more than 10% of vouchers have none (journals listed first). |

---

## Adding a check

Checks live in `tallydash/quality.py`. Each is one `C.add(...)` call with an id, category, title, severity, pass condition, a short result, *why it matters*, *how to fix*, and the rows behind it. The app, dashboard and Excel pack pick it up automatically. Ideas welcome as pull requests: GST rate consistency by HSN, TDS deducted vs ledger, reverse-charge entries, round-sum journals near month end, entries dated on holidays.
