# Step 2: Install and run

You need Python 3.9 or later. Everything runs on your own computer.

## Windows (most Tally users)

1. **Install Python** from https://www.python.org/downloads/. On the first installer screen, tick **"Add python.exe to PATH"**.
2. **Download this project.** On the GitHub page click **Code > Download ZIP**, then unzip it, e.g. to `C:\tally-dashboard`.
3. **Put your two exports** in `C:\tally-dashboard\data\` (see [01_export_from_tally.md](01_export_from_tally.md)).
4. **Double-click `run.bat`.** The first run installs two libraries (`lxml`, `openpyxl`). It then builds everything and opens the dashboard in your browser.

That's it. Re-export from Tally and double-click `run.bat` whenever you want a refresh.

## Mac / Linux, or if you prefer the command line

```bash
git clone https://github.com/<your-account>/tally-dashboard.git
cd tally-dashboard
python3 -m pip install -r requirements.txt
python3 -m tallydash --txn data/Transactions.xml --masters data/Masters.xml
```

Or `./run.sh`.

## Try it first with the sample company

A made-up company ("Demo Engineering Pvt Ltd") is included so you can see the output before touching your own books:

```bash
python -m tallydash --txn sample/Transactions.xml --masters sample/Masters.xml --as-at 2026-11-27 --out out_sample
```

## What you get (in the `out` folder)

| File | Use |
|---|---|
| `<Company>_FY2026-27_dashboard.html` | The dashboard. One file, works offline, opens in any browser. You can email it or print it to PDF. |
| `<Company>_FY2026-27_data_pack.xlsx` | Accountant's workbook: checks, GL lines, trial balance, month-wise P&L, balance sheet summary, vouchers, ledgers, groups, bills, receivables/payables ageing, excluded and unbalanced vouchers. Totals are live formulas. |
| `<Company>_FY2026-27_raw_tables_csv.zip` | Every Tally table flattened to CSV, if you want to build your own Power BI / Excel model. |

The run also prints the data checks. **Read them.** All should say OK before you rely on the numbers.

## Options

```
python -m tallydash --help

--txn FILE        Transactions XML (default: newest data/Transactions*.xml or data/DayBook*.xml)
--masters FILE    Masters XML (default: newest data/Master*.xml)
--config FILE     Settings file (default: tallydash.json if present)
--as-at DATE      YYYY-MM-DD; vouchers after this date are left out and ageing is computed to this date (default: today)
--out DIR         Output folder (default: out)
--reuse           Skip re-reading the XML; useful after editing tallydash.json
--no-excel        Dashboard only
--json            Also write the dashboard data as JSON (for your own tools)
--shards N        Parallel parser processes (default: number of CPU cores, max 8)
```

## Settings file (optional)

Copy `config.example.json` to `tallydash.json` and edit. You need it only if:

- you use **custom groups that Tally cannot classify** (rare; see [03_dashboard.md](03_dashboard.md)),
- you want **closing stock** reflected in gross profit,
- your FY does not start in April.

Then run again with `--reuse` (fast, no re-parsing).

Next: [03_dashboard.md](03_dashboard.md) (how each number is calculated) and [04_verify_against_tally.md](04_verify_against_tally.md) (do this once before sharing anything).
