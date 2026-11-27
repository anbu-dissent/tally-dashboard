# Step 3: Verify against Tally

With closing masters loaded, the app proves the numbers itself: every balance sheet ledger is reconciled to Tally's closing balance and profit is matched to what Tally carries into Profit & Loss A/c (see [06_data_quality.md](06_data_quality.md)). If both critical closing checks pass, the dashboard is consistent with Tally.

Still, the first time you use it on a company, spend ten minutes on these spot checks. They confirm the *presentation* (classification, sales vs other income, stock), which a reconciliation cannot prove.

| # | In Tally | In the app / Excel pack | Should match |
|---|---|---|---|
| 1 | Profit & Loss A/c for the period | Monthly_PnL sheet, FY TO DATE | Sales, purchases, direct/indirect totals, net profit |
| 2 | Balance Sheet as on the closing date | BS_Summary sheet | Bank, receivables, payables, loans |
| 3 | Group Summary of Sundry Debtors | Receivables KPI | Total |
| 4 | Bills Receivable for two big customers | Receivables_Ageing sheet | Outstanding and bill dates |
| 5 | Stock Summary closing value | Notes in the app / BS_Summary "Closing stock" | Value |
| 6 | Day Book count for the period | Checks: vouchers used + left out | Total |

## Without closing masters

If you could not export closing masters (e.g. Tally.ERP 9), do checks 1 to 6 plus:

- Trial Balance as on the closing date vs the `Trial_Balance` sheet closing column, for bank, debtors, creditors, sales and duties & taxes ledgers.

## When something does not match

| You see | Likely cause | Fix |
|---|---|---|
| Closing ledgers differ | Files exported for different dates, or entries posted between exports | Export all three files again in one sitting for the same date |
| Profit differs, ledgers match | Closing stock | Check Tally's Stock Summary value against the closing stock in the app notes; enter month-end values in settings |
| Sales lower than Tally | A sales voucher type whose base is not in `accounting_voucher_bases` | See `Excluded_Vouchers`; add the base type in settings |
| Something in the wrong P&L line | Custom group placed by nature flags | Add it to `group_map` in settings |
| Ageing differs for a party | On Account / unmatched receipts | That is the "ageing gap" check; fix the allocation in Tally |

If a difference remains, open a GitHub issue with the **check name, the two numbers and your Tally release**. Never attach your XML files publicly.
