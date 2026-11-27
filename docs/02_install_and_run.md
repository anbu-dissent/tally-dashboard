# Step 2: Install and run

There are two ways to run it. Both do exactly the same thing on your own computer.

## Option A: the ready-made app (no Python needed)

1. Go to the **Releases** page of this repository and download `TallyDashboard-windows.zip` (or `-macos.zip`).
2. Unzip it anywhere, e.g. `C:\TallyDashboard`.
3. Double-click **TallyDashboard.exe**. A small black window opens (keep it open; it is the app's engine) and the app opens in your browser.

Windows SmartScreen may warn that the app is from an unknown publisher, because it is not code-signed. Click *More info > Run anyway*, or use Option B if your IT policy does not allow unsigned apps. You can read every line of the source in this repository.

## Option B: run from source (Python)

1. Install **Python 3.9+** from https://www.python.org/downloads/ and tick **Add python.exe to PATH** on the first screen.
2. On this repository's page click **Code > Download ZIP**, and unzip.
3. Double-click **run.bat** (Mac/Linux: `./run.sh`). The first run installs two libraries (`lxml`, `openpyxl`), then the app opens in your browser.

## Using the app

| Step | What you do |
|---|---|
| 1. Load your Tally exports | Drop the three XML files on their cards. Each card shows the exact Tally export settings. |
| 2. Confirm the dates | The closing date is pre-filled from the last voucher. Set it to the *Closing balance as on* date you used. |
| 3. Run checks and build | One button. Progress and a log appear below it. |
| 4. Results | A data-quality verdict, headline numbers, every check with why it matters and how to fix it, and buttons for the dashboard, the Excel pack, the raw CSVs and the output folder. |

Click **Quit** (top right) or close the black window to stop the app.

Your files are copied into the app's `data` folder and the outputs go to `out`. Nothing is uploaded anywhere: the app listens only on `127.0.0.1` (this computer).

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
