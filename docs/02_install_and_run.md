# Step 2: Install and run

There are two ways to run it. Both do exactly the same thing on your own computer.

## Option A: the app (recommended)

1. Open the **Releases** page of this repository and download **TallyDashboard-Windows.exe** (Mac: **TallyDashboard-macOS.zip**, unzip, move *Tally Dashboard* to Applications).
2. Double-click it. The app opens in its own window. Nothing is installed and no admin rights are needed.
3. First run only: Windows SmartScreen may warn because the app is not code-signed: *More info › Run anyway*. On Mac: right-click › *Open* › *Open*.

Your files and results are kept in **Documents › Tally Dashboard** (`data` and `out`). Close the window to quit; the app stops by itself. Opening it again while it is running just brings the window back.

## Option B: run from source (developers)

```bash
pip install -r requirements.txt
python -m tallydash
```

When run from source, files are kept in the project's own `data` and `out` folders. `run.bat` / `run.sh` do the same thing.

## Using the app

| Step | What you do |
|---|---|
| 1. Load your Tally exports | Drop the three XML files on their cards. Each card shows the exact Tally export settings. |
| 2. Confirm the dates | The closing date is pre-filled from the last voucher. Set it to the *Closing balance as on* date you used. |
| 3. Run checks and build | One button. Progress and a log appear below it. |
| 4. Results | A data-quality verdict, headline numbers, every check with why it matters and how to fix it, and buttons for the dashboard, the Excel pack, the raw CSVs and the output folder. |

Close the window (or click **Quit**) to stop the app. **Files** (top right) opens the output folder.

Your files are copied into *Documents › Tally Dashboard › data* and the outputs go to *› out*. Nothing is uploaded anywhere: the app listens only on `127.0.0.1` (this computer).

## Outputs (in `out`)

| File | Use |
|---|---|
| `<Company>_FY2026-27_dashboard.html` | The dashboard. One file, works offline, opens in any browser; email it or print it to PDF. |
| `<Company>_FY2026-27_data_pack.xlsx` | Checks (with a sheet per finding), closing reconciliation, GL lines, trial balance, month-wise P&L, balance sheet summary, vouchers, ledgers, groups, bills, receivables/payables ageing, excluded and unbalanced vouchers. Totals are live formulas. |
| `<Company>_FY2026-27_raw_tables_csv.zip` | Every Tally table from all three files as CSV, for your own Power BI or Excel model. |

## Command line (for automation)

```bash
python -m tallydash build --opening data/Masters_Opening.xml --txn data/Transactions.xml \
                          --closing data/Masters_Closing.xml --as-at 2026-11-30
```

It prints the verdict and every check, and exits with code 2 if a critical check fails (handy for scheduled runs).

```
--opening FILE   opening masters (default: newest data/Masters_Opening*.xml)
--txn FILE       transactions (default: newest data/Transactions*.xml or DayBook*.xml)
--closing FILE   closing masters (default: newest data/Masters_Closing*.xml)
--as-at DATE     closing date, YYYY-MM-DD (default: last voucher date)
--config FILE    settings (default: tallydash.json)
--out DIR        output folder (default: out)
--reuse          skip re-reading XML after changing settings
--no-excel, --json, --shards N
```

## Settings

Most people need none. The app's *Advanced settings* writes them to `tallydash.json`; you can also copy `config.example.json`. Use them for month-end closing stock, classification overrides, or a financial year that does not start in April. See [03_dashboard.md](03_dashboard.md).

## Try it with the sample company first

`sample/` holds a made-up company ("Demo Engineering Pvt Ltd") with all three files, including a few planted data problems. Load them in the app with closing date 30-Nov-2026, or:

```bash
python -m tallydash build --opening sample/Masters_Opening.xml --txn sample/Transactions.xml \
                          --closing sample/Masters_Closing.xml --as-at 2026-11-30 --out out_sample
```
