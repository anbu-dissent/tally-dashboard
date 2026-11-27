# Step 3: Verify against Tally (do this once per company)

The tool is only useful if its numbers match Tally's. Spend ten minutes on this the first time you run it for a company, and again if you change settings.

Open the workbook (`out/<Company>_..._data_pack.xlsx`) next to Tally.

| # | In Tally | In the workbook | Should match |
|---|---|---|---|
| 1 | Trial Balance, period = first day of FY only (Alt+F2: 1-4-2026 to 1-4-2026), *Opening Balance* column | `Trial_Balance` column F (opening), filtered to a few ledgers; TOTAL row | Openings ledger by ledger; total = 0 (or Tally's "Difference in opening balances") |
| 2 | Trial Balance for the full period, closing balances | `Trial_Balance` column I | Closing ledger by ledger for bank, debtors, creditors, sales |
| 3 | Profit & Loss A/c for the period | `Monthly_PnL`, FY TO DATE column | Sales, purchases, direct/indirect totals, net profit (excluding closing stock unless you supplied it) |
| 4 | Day Book count for the period (or Statistics, Alt+F2 period) | `Checks` > Vouchers used for figures + vouchers left out | Same total |
| 5 | Bills Receivable / Ledger Outstandings for 2 or 3 big customers | `Receivables_Ageing` | Outstanding per party |
| 6 | Bank ledger closing balance | Dashboard "Cash & bank" tile for the last month | Same |

## Common differences and what they mean

| You see | Likely cause | Fix |
|---|---|---|
| Openings do not net to zero | Masters exported with a period not starting on 1 April, or a ledger opening stored in foreign currency | Re-export masters with the period starting on the FY start date (see Step 1). Check forex openings in Tally |
| Net profit differs by the stock change | Closing stock is not a voucher | Add `closing_stock` in `tallydash.json` |
| Sales lower than Tally | Some sales vouchers use a voucher type whose base is not in `accounting_voucher_bases` | Check `Excluded_Vouchers`; add the base type in settings |
| Ledgers missing from master | Masters exported as "Accounting masters" only, or before new ledgers were created | Re-export All Masters |
| Voucher count higher than Tally's Day Book | Orders/memos included in the export | Expected; they appear under "Vouchers left out" |
| A party's ageing differs | Bill-wise not maintained for that ledger, or bills adjusted On Account | Shown as "On account / unallocated"; this is Tally data, not a tool error |

If something still does not match, open an issue on GitHub with the **check name, the two numbers, and the Tally release**. Please do not attach your XML files publicly.
