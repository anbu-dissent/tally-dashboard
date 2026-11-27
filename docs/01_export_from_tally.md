# Step 1: Export three files from Tally

You export three XML files. It takes about five minutes. Nothing connects to Tally, and nothing is sent anywhere.

| # | File | Purpose | Needed |
|---|---|---|---|
| 1 | **Opening masters** | Groups, ledgers, voucher types, stock items, with balances and open bills **at the start of the year** | Required |
| 2 | **Transactions** | Every voucher from the FY start to your closing date | Required |
| 3 | **Closing masters** | The same masters with Tally's own balances and open bills **on your closing date** | Strongly recommended |

The app rebuilds the year from files 1 and 2, then proves the result against file 3: **opening + every voucher = Tally's closing balance**, ledger by ledger. Without file 3 the dashboard still works, but nothing proves it matches Tally.

**Pick your closing date first** (for example 30-Nov-2026 or 31-Mar-2027). Use the same date for files 2 and 3, and enter it in the app.

> Menu names are from TallyPrime 4.x/5.x. Other releases word things slightly differently; the settings in the tables are what matter.

---

## 1. Opening masters

Gateway of Tally > **Alt+E** (Export) > **Masters**. Press **C** (Configure) or open *List of Configurations* and set:

| Setting | Value |
|---|---|
| Type of master | **All Masters** |
| Include dependent masters | **Yes** |
| Export closing balance as opening balance | **Yes** |
| Closing balance as on | **The day before your FY starts**, e.g. `31-Mar-26` for FY 2026-27 |
| File format | **XML (Data Interchange)** |
| Folder path | any folder you can find, e.g. `C:\TallyExport` |
| File name | `Masters_Opening.xml` |

Export.

Why "closing balance as opening balance": with this setting each ledger's balance is exported as on the date you give, which makes it the true opening for the year. Income and expense ledgers come out at zero and the prior profit sits in Profit & Loss A/c, which is how a new year should start. Without it, Tally exports the balance at the start of the books, which may be years earlier.

## 2. Transactions

Gateway of Tally > **Alt+E** (Export) > **Transactions**, and set:

| Setting | Value |
|---|---|
| Period (press **F2** on this screen) | FY start to your closing date, e.g. `1-Apr-26` to `30-Nov-26` |
| Voucher type | **All Vouchers** |
| File format | **XML (Data Interchange)** |
| File name | `Transactions.xml` |

**Alternative that works in every release:** Display More Reports > **Day Book** > **Alt+F2** (set the same period) > **Alt+E** > Export > format `XML (Data Interchange)`.

## 3. Closing masters

Same as step 1, with one change:

| Setting | Value |
|---|---|
| Type of master | All Masters |
| Include dependent masters | Yes |
| Export closing balance as opening balance | Yes |
| Closing balance as on | **Your closing date**, e.g. `30-Nov-26` (same as the end of the transactions period) |
| File format | XML (Data Interchange) |
| File name | `Masters_Closing.xml` |

---

## Tally.ERP 9

- **Masters:** Gateway > Display > List of Accounts > **Alt+E**. Format `XML (Data Interchange)`. If your release shows the *closing balance as opening* option, use the same settings as above. If it does not, set the period first (**Alt+F2**) to start on the FY start date for the opening file, and skip the closing file: the app will run without the closing check, and you verify by hand with [04_verify_against_tally.md](04_verify_against_tally.md).
- **Transactions:** Gateway > Display > **Day Book** > **Alt+F2** (FY start to closing date) > **Alt+E** > `XML (Data Interchange)`.

---

## Load them into the app

Start the app (see [02_install_and_run.md](02_install_and_run.md)) and drop each file on its card. The app shows the company name and voucher date range it found in each file, and warns you if the files come from different companies.

Using the command line instead? Put them in the `data` folder as `Masters_Opening.xml`, `Transactions.xml` and `Masters_Closing.xml`.

The `data` and `out` folders are excluded from Git, so your books are never committed.

---

## Rules that avoid 90% of problems

1. **Same company, same closing date, same sitting.** Export all three files one after the other. If someone posts a voucher between exports, the closing check will (correctly) fail.
2. **Opening masters as on the day before the FY start**, not the FY start itself.
3. **XML (Data Interchange)**, never Excel or ASCII.
4. **One financial year per run.** For a new year, export three new files.

## Why export, and not pull live from Tally?

Tally can serve data on port 9000 (XML/ODBC). For a full year of vouchers it is slow and unreliable: date filters on the voucher collection are ignored, and ledger requests can stall for minutes on large companies. The menu export is a complete, consistent snapshot, so it is the only route this project supports.
