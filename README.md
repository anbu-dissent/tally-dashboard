# tally-dashboard

**Turn your Tally books into a CFO dashboard and an accountant's Excel pack, on your own computer, in under a minute.**

Export two XML files from Tally, double-click `run.bat`, and get:

- an **offline HTML dashboard**: revenue, gross and net profit by month, cash and bank, money in vs out, receivables and payables with bill-wise ageing, top customers and vendors, expense breakdown, month-wise P&L, balance sheet summary and data checks;
- an **Excel data pack** with GL lines, trial balance, month-wise P&L, vouchers, ledgers, bills and ageing, where totals are live formulas you can trace;
- **every Tally table as CSV**, if you want to build your own Power BI or Excel model.

It works for any Tally company (TallyPrime or Tally.ERP 9). No setup per company: ledgers are classified through Tally's own predefined groups.

![Dashboard on the sample company](docs/screenshot.png)
*The included sample company. All names and numbers are made up.*

## Why this exists

Most Indian SMEs run on Tally, and most MIS still means exporting reports to Excel and rebuilding the same pivot every month. Live connectors to Tally's port 9000 are slow and fragile for a full year of vouchers. This project takes the boring, reliable route: Tally's own XML export, parsed properly (UTF-16, invoice-mode vouchers, forex lines, bill-wise references), with checks that tell you whether the numbers can be trusted.

## Principles

- **Your data stays on your machine.** No cloud, no API calls, no telemetry. The dashboard is one HTML file with no external scripts.
- **No AI needed to run it.** Plain Python and plain JavaScript you can read. Use an AI assistant only if you want help setting up or extending it ([prompts here](docs/AI_SETUP_PROMPT.md)).
- **Numbers you can audit.** Every figure traces to GL lines in the workbook, and the run reports whether the books balance before you see a chart.

## Quick start

1. **Export from Tally** (5 minutes): *All Masters* and *All Vouchers* in **XML (Data Interchange)** format, with the period starting on the first day of the FY. Step by step for TallyPrime and ERP 9: **[docs/01_export_from_tally.md](docs/01_export_from_tally.md)**
2. **Install Python 3.9+** from python.org (tick *Add to PATH*).
3. **Download this repo** (Code > Download ZIP) and unzip.
4. **Put `Masters.xml` and `Transactions.xml` in the `data` folder.**
5. **Double-click `run.bat`** (Mac/Linux: `./run.sh`). The dashboard opens in your browser; files are in `out/`.

Then **verify once against Tally**: [docs/04_verify_against_tally.md](docs/04_verify_against_tally.md).

Command line:

```bash
pip install -r requirements.txt
python -m tallydash --txn data/Transactions.xml --masters data/Masters.xml --as-at 2026-10-31
```

Try it without your own data:

```bash
python -m tallydash --txn sample/Transactions.xml --masters sample/Masters.xml --as-at 2026-11-27 --out out_sample
```

## Documentation

| | |
|---|---|
| [01 Export from Tally](docs/01_export_from_tally.md) | Exact menus and settings for Masters and Transactions |
| [02 Install and run](docs/02_install_and_run.md) | Windows, Mac, options, settings file |
| [03 How the numbers are built](docs/03_dashboard.md) | Voucher filters, GL logic, ledger classification, every formula, closing stock |
| [04 Verify against Tally](docs/04_verify_against_tally.md) | Six checks to do once per company |
| [05 Troubleshooting](docs/05_troubleshooting.md) | Common errors and fixes |
| [Using an AI assistant](docs/AI_SETUP_PROMPT.md) | Copy-paste prompts for Claude / ChatGPT |

## Project layout

```
tallydash/
  parse.py        clean and flatten Tally XML (parallel)
  model.py        classify ledgers, build GL, TB, P&L, cash, ageing, checks
  excel.py        Excel data pack + raw CSV zip
  dashboard.py    writes the HTML dashboard
  templates/dashboard.html   the dashboard (plain SVG + JS, no libraries)
sample/           made-up company exports + the script that generates them
tests/            end-to-end test on the sample company
data/             your exports go here (ignored by Git)
config.example.json         optional settings
```

## Limitations

- **Closing stock** is not a voucher. If you hold stock, enter month-end values in `tallydash.json`; otherwise gross profit excludes the stock change (the dashboard warns you).
- **One company, one financial year per run.** Export each FY separately.
- **Cost centres, GST returns, inventory movement and budgets** are not on the dashboard yet. Cost centre and inventory tables are in the raw CSV zip.
- DSO/DPO are indicators (receivables include GST; revenue does not).

## Contributing

Issues and pull requests are welcome, especially: export steps for other Tally releases, cost-centre and GST views, and test files from unusual setups (multi-currency, branches). **Never attach real company data to an issue.** Use `sample/make_sample.py` to reproduce a problem with made-up data.

Run the tests before a pull request:

```bash
python -m unittest discover tests
```

## Disclaimer

Not affiliated with or endorsed by Tally Solutions Pvt. Ltd. "Tally", "TallyPrime" and "Tally.ERP 9" are their trademarks. This tool reads exported files only and never writes to Tally. Output is for management information; check it against Tally before relying on it for statutory or tax purposes.

## License

MIT. See [LICENSE](LICENSE).
