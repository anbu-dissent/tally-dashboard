# Step 1: Export your data from Tally

You need two XML files from Tally. This is a manual step and takes about five minutes. Nothing connects to Tally automatically, and nothing is sent anywhere.

| File | What it holds | Save it as |
|---|---|---|
| Masters | Groups, ledgers (with opening balances and opening bills), voucher types, stock items | `data/Masters.xml` |
| Transactions | Every voucher for the financial year | `data/Transactions.xml` |

Export **one financial year at a time**, for example 1-Apr-2026 to 31-Mar-2027 (or to today for the current year).

> Menu names below are from TallyPrime 4.x/5.x and Tally.ERP 9 (Release 6.x). Older or newer releases may word things slightly differently. The settings that matter are always the same: **XML (Data Interchange)** format, **All Masters**, **All Vouchers**, and the **period starting on the first day of the FY**.

---

## Before you start

1. Open the company in Tally.
2. Make a folder for the exports, for example `C:\TallyExport`.
3. **Set the period to the financial year.** On the Gateway of Tally press **Alt+F2** (TallyPrime: *Change Period*; ERP 9: *Period*) and enter:
   - From: `1-4-2026`
   - To: `31-3-2027` (or today's date)

   This matters. The opening balances in the masters export are taken as on the **From** date. If the period starts on some other date, the trial balance will not open correctly.

---

## TallyPrime

### A. Masters

1. Gateway of Tally > press **Alt+E** (Export) > **Masters**.
2. On the configuration screen set:
   - **Type of Masters**: `All Masters`
   - **Include dependent masters**: `Yes`
   - **Export format**: `XML (Data Interchange)`
   - **Export to**: your folder, e.g. `C:\TallyExport`
   - **File name**: `Masters.xml`
3. Press **Ctrl+A** (or select *Send*/*Export*) to export.

### B. Transactions

1. Gateway of Tally > **Alt+E** (Export) > **Transactions**.
2. Set:
   - **Period**: the FY (press **F2** on this screen if it does not show the FY)
   - **Type of Vouchers / Voucher Type**: `All Vouchers`
   - **Export format**: `XML (Data Interchange)`
   - **Export to**: same folder
   - **File name**: `Transactions.xml`
3. Export.

**Alternative for Transactions (works in every release):** Gateway > Display More Reports > **Day Book** > **Alt+F2** to set the FY > **Alt+E** Export > **Current** > format `XML (Data Interchange)` > file name `Transactions.xml`.

---

## Tally.ERP 9

### A. Masters

1. Gateway of Tally > Display > **List of Accounts**.
2. Press **Alt+E** (Export).
3. Set **Format** to `XML (Data Interchange)`, **Output file name** to `C:\TallyExport\Masters.xml`, and if asked, *Type of Masters* = `All Masters`.
4. Export.

### B. Transactions

1. Gateway of Tally > Display > **Day Book**.
2. **Alt+F2** and set the period to the FY.
3. **Alt+E** (Export) > Format `XML (Data Interchange)` > file name `C:\TallyExport\Transactions.xml`.
4. Export.

---

## Copy the files into the project

Put both files in the project's `data` folder:

```
tally-dashboard/
  data/
    Masters.xml
    Transactions.xml
```

File names can carry a date (`Transactions_Nov26.xml`); the tool picks the newest `Transactions*.xml` / `DayBook*.xml` and `Master*.xml`. Or pass exact paths with `--txn` and `--masters`.

The `data` and `out` folders are in `.gitignore`, so your books are never committed to Git.

---

## Quick self-check of the export

Open each file in Notepad (it may be large; that is fine) and look for:

| File | You should see | If you don't |
|---|---|---|
| Masters.xml | many `<LEDGER NAME="...">` and `<GROUP NAME="...">` blocks, and `<OPENINGBALANCE>` values | you exported only one master type, or used Excel/ASCII format instead of XML |
| Transactions.xml | many `<VOUCHER ...>` blocks with `<ALLLEDGERENTRIES.LIST>` or `<LEDGERENTRIES.LIST>` inside | you exported a report summary instead of vouchers; use the Day Book route |

Sizes vary a lot: a small trading company may be 5 to 20 MB for a year; a company with heavy inventory can exceed 300 MB. Both work.

---

## Why export, and not pull live from Tally?

Tally can also serve data over its XML/ODBC port (9000). We tried that first. For full-year vouchers it is slow and unreliable: date filters on the voucher collection are ignored (you get every year), and ledger requests can stall for minutes on large companies. The menu export gives a complete, consistent snapshot in one step, so that is the only route this project supports.

## What is not in these files

- **Closing stock valuation.** Tally calculates it in reports; it is not a voucher. If you carry stock, enter month-end values in `tallydash.json` (see [03_dashboard.md](03_dashboard.md)).
- **Budgets, scenarios, order books.** Not used.
- **Other companies.** Export and run each company separately.

Next: [02_install_and_run.md](02_install_and_run.md)
