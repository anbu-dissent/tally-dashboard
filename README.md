# Tally Dashboard

**Your Tally books, checked before they are charted.**

A free, open-source desktop app for Indian finance teams. Load three XML exports from Tally and get:

1. **A data-quality verdict.** About 35 checks: opening trial balance, unbalanced vouchers, a ledger-by-ledger reconciliation of *opening + vouchers = Tally's closing*, the gap between party balances and bill-wise ageing, orphan bill references, duplicate invoice numbers, negative cash days, unclassified ledgers and more. Each finding says why it matters and how to fix it in Tally.
2. **A CFO dashboard.** Revenue, gross and net profit by month, cash and bank, money in vs out, receivables and payables with bill-wise ageing, top customers and vendors, expense breakdown, month-wise P&L and balance sheet summary. One HTML file that works offline.
3. **An accountant's Excel pack.** GL lines, trial balance, closing reconciliation, month-wise P&L, ageing, plus one sheet per data-quality finding. Totals are live formulas you can trace.
4. **Every Tally table as CSV**, for your own Power BI or Excel model.

Works for any company on TallyPrime (and Tally.ERP 9 with a manual check). No setup per company: ledgers are classified through Tally's own predefined groups.

![Loading the exports](docs/screenshot-load.png)
![Data-quality results](docs/screenshot-app.png)
![Dashboard](docs/screenshot.png)
*Screens show the included sample company. All names and numbers are made up.*

## Principles

- **Your data stays on your computer.** The app runs on `127.0.0.1` only. No cloud, no API calls, no telemetry, no external scripts or fonts.
- **No AI needed.** Plain Python and plain JavaScript you can read. Use Claude or ChatGPT only if you want help setting up or extending it ([prompts](docs/AI_SETUP_PROMPT.md)).
- **Checked, not assumed.** The year is rebuilt from vouchers and then proven against Tally's own closing balances. If they do not agree, the app says *Not reliable* instead of drawing confident charts.

## Quick start

1. **Get the app.** Download `TallyDashboard-windows.zip` from **Releases**, unzip, double-click `TallyDashboard.exe`. (Or download the source and double-click `run.bat`; needs Python 3.9+.)
2. **Export three files from Tally** (Alt+E), all for the same company and closing date:

   | File | Key settings |
   |---|---|
   | Opening masters | All Masters · Include dependent masters: Yes · Export closing balance as opening balance: **Yes** · Closing balance as on: **day before FY start** (e.g. 31-Mar-26) · XML (Data Interchange) |
   | Transactions | All Vouchers · Period: FY start to your closing date · XML (Data Interchange) |
   | Closing masters | Same as opening masters, with Closing balance as on: **your closing date** (e.g. 30-Nov-26) |

   Full steps: **[docs/01_export_from_tally.md](docs/01_export_from_tally.md)**
3. **Drop the files on their cards**, confirm the closing date, click **Run checks and build**.
4. **Read the verdict**, fix what matters in Tally, then open the dashboard.

Try it first with the sample company in `sample/` (closing date 30-Nov-2026).

## Documentation

| | |
|---|---|
| [01 Export from Tally](docs/01_export_from_tally.md) | The three exports, setting by setting |
| [02 Install and run](docs/02_install_and_run.md) | App, source, command line, outputs, settings |
| [03 How the numbers are built](docs/03_dashboard.md) | Voucher filters, GL logic, classification, every formula, stock |
| [04 Verify against Tally](docs/04_verify_against_tally.md) | Spot checks for the first run on a company |
| [05 Troubleshooting](docs/05_troubleshooting.md) | Common errors and fixes |
| [06 Data-quality checks](docs/06_data_quality.md) | Every check: what it catches, severity, how to fix |
| [Using an AI assistant](docs/AI_SETUP_PROMPT.md) | Copy-paste prompts for Claude / ChatGPT |

## Project layout

```
TallyDashboard.py           launcher used for the .exe build
run.bat / run.sh            start the app from source
tallydash/
  app.py                    local app server (standard library only)
  parse.py                  clean and flatten Tally XML, in parallel
  model.py                  classify, rebuild GL/TB/P&L, cash, ageing, closing reconciliation
  quality.py                data-quality checks and verdict
  excel.py, dashboard.py    outputs
  pipeline.py               the whole run, used by the app and the command line
  templates/                app.html, dashboard.html (plain SVG + JS, no libraries)
  static/                   brand CSS and fonts (Sora, Playfair Display; SIL Open Font Licence)
sample/                     made-up company: the three exports + generator with planted data problems
tests/                      end-to-end tests against an independently computed answer
.github/workflows/          builds the Windows and macOS app on every release tag
```

## Limitations

- One company and one financial year per run.
- Monthly gross profit needs month-end stock values if you hold stock; FYTD is right automatically when closing masters are loaded.
- Cost centres, GST returns, inventory movement and budgets are not on the dashboard yet. Cost centre and inventory tables are in the raw CSV zip.
- The Windows app is not code-signed, so SmartScreen will warn on first run.

## Contributing

Issues and pull requests are welcome: export steps for other Tally releases, new data-quality checks (`tallydash/quality.py`), cost-centre and GST views. **Never attach real company data to an issue.** Reproduce problems with `sample/make_sample.py`. Run the tests before a pull request:

```bash
python -m unittest discover tests
```

To publish a new app build: push a tag like `v0.2.0`; GitHub Actions runs the tests and attaches the Windows and macOS zips to the release.

## Disclaimer

Not affiliated with or endorsed by Tally Solutions Pvt. Ltd. "Tally", "TallyPrime" and "Tally.ERP 9" are their trademarks. This tool reads exported files only and never writes to Tally. Output is management information; check it against Tally before relying on it for statutory or tax purposes.

## Licence

MIT. See [LICENSE](LICENSE). Bundled fonts are under the SIL Open Font Licence (see `tallydash/static/fonts`).

Built by <span>Anbuselvan&nbsp;A&nbsp;S</span>.
