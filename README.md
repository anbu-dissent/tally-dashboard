# Tally Dashboard

**Your Tally books, checked before they are charted.**

A free, open-source desktop app for Indian finance teams. Load three XML exports from Tally; the app rebuilds the year from the vouchers, proves it against Tally's own closing balances, and only then charts it.

## Preview

<p align="center">
  <img src="docs/screenshots/dashboard-overview.png" alt="Finance dashboard: data-quality verdict, KPI tiles, revenue vs expenses by month and cash and bank balance" width="100%">
  <br><sub><b>The dashboard.</b> Verdict on top, KPIs in ₹ lakh, monthly revenue, expenses and net profit, cash and OD position.</sub>
</p>

<table>
  <tr>
    <td width="50%" valign="top"><img src="docs/screenshots/app-load-exports.png" alt="App home screen with the three Tally export cards loaded" width="100%"><br><sub><b>1. Load three exports.</b> Each card lists the exact TallyPrime export settings. Drag a file in, or try the sample company.</sub></td>
    <td width="50%" valign="top"><img src="docs/screenshots/app-verdict-and-checks.png" alt="Results screen with the data-quality verdict, KPIs, download buttons and the list of checks" width="100%"><br><sub><b>2. Get a verdict.</b> About 35 checks grouped by area, proven against Tally's closing masters. One click to the dashboard, Excel pack or CSVs.</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="docs/screenshots/app-finding-detail.png" alt="An expanded finding showing why it matters, how to fix it in Tally and the affected party" width="100%"><br><sub><b>3. Every finding explains itself.</b> Why it matters, how to fix it in Tally, and the exact parties or vouchers involved.</sub></td>
    <td width="50%" valign="top"><img src="docs/screenshots/dashboard-ageing.png" alt="Receivables and payables ageing buckets with party-wise outstanding" width="100%"><br><sub><b>4. Bill-wise ageing.</b> Receivables and payables by bucket and party, from Tally's own closing bills.</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="docs/screenshots/dashboard-monthly-pnl.png" alt="Month-wise profit and loss table with gross and net profit margins" width="100%"><br><sub><b>5. Month-wise P&amp;L.</b> Gross and net profit with margins, then ledger-level lines for drill-down.</sub></td>
    <td width="50%" valign="top"><img src="docs/screenshots/dashboard-cash-and-working-capital.png" alt="Money in vs money out chart and receivables vs payables trend" width="100%"><br><sub><b>6. Cash and working capital.</b> Money in vs out of bank and cash, and the receivables vs payables trend.</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="docs/screenshots/dashboard-top-customers-vendors.png" alt="Top customers by revenue and top vendors by bills booked" width="100%"><br><sub><b>7. Top customers and vendors.</b> Revenue and bills booked, excluding GST.</sub></td>
    <td width="50%" valign="top"><img src="docs/screenshots/dashboard-items-to-review.png" alt="Data-quality items to review listed at the foot of the dashboard" width="100%"><br><sub><b>8. Caveats travel with the charts.</b> Open findings are printed on the dashboard itself, so a shared copy carries them.</sub></td>
  </tr>
</table>

<p align="center"><sub>Real screenshots of v0.3.0 running on the bundled sample company (<code>sample/</code>). All names and numbers are made up.</sub></p>

## What you get


1. **A data-quality verdict.** About 35 checks: opening trial balance, unbalanced vouchers, a ledger-by-ledger reconciliation of *opening + vouchers = Tally's closing*, the gap between party balances and bill-wise ageing, orphan bill references, duplicate invoice numbers, negative cash days, unclassified ledgers and more. Each finding says why it matters and how to fix it in Tally.
2. **A CFO dashboard.** Revenue, gross and net profit by month, cash and bank, money in vs out, receivables and payables with bill-wise ageing, top customers and vendors, expense breakdown, month-wise P&L and balance sheet summary. One HTML file that works offline.
3. **An accountant's Excel pack.** GL lines, trial balance, closing reconciliation, month-wise P&L, ageing, plus one sheet per data-quality finding. Totals are live formulas you can trace.
4. **Every Tally table as CSV**, for your own Power BI or Excel model.

Works for any company on TallyPrime (and Tally.ERP 9 with a manual check). No setup per company: ledgers are classified through Tally's own predefined groups.

## Principles

- **Your data stays on your computer.** The app runs on `127.0.0.1` only. No cloud, no API calls, no telemetry, no external scripts or fonts.
- **No AI needed.** Plain Python and plain JavaScript you can read. Use Claude or ChatGPT only if you want help setting up or extending it ([prompts](docs/AI_SETUP_PROMPT.md)).
- **Checked, not assumed.** The year is rebuilt from vouchers and then proven against Tally's own closing balances. If they do not agree, the app says *Not reliable* instead of drawing confident charts.

## Get the app

| | |
|---|---|
| **Windows** | Download **TallyDashboard-Windows.exe** from [Releases](../../releases/latest) and double-click it. |
| **Mac** | Download **TallyDashboard-macOS.zip** from [Releases](../../releases/latest), unzip, open *Tally Dashboard*. |

No installation, no Python, no admin rights. Needs Windows 10 or 11 (64-bit) with Edge or Chrome; the Mac build is for Apple Silicon (on older Windows or Intel Macs, [run from source](docs/02_install_and_run.md)). The first start takes 5 to 15 seconds. The app opens in its own window; your files stay in *Documents › Tally Dashboard* (the *Files* button opens the folder). First run on Windows: if SmartScreen warns, click *More info › Run anyway* (the app is open source but not code-signed).

**New here? Read the illustrated [Setup Guide (PDF)](docs/Tally-Dashboard-Setup-Guide.pdf)**: ten minutes from Tally to a checked dashboard.

## Quick start

1. **Open the app** and click *Try it with a sample company* to see a full run.
2. **Export three files from Tally** (Alt+E), same company and closing date:

   | File | Key settings |
   |---|---|
   | Opening masters | All Masters · Include dependent masters: Yes · Export closing balance as opening balance: **Yes** · Closing balance as on: **day before FY start** (e.g. 31-Mar-26) · XML (Data Interchange) |
   | Transactions | All Vouchers · Period: FY start to your closing date · XML (Data Interchange) |
   | Closing masters | Same as opening masters, with Closing balance as on: **your closing date** (e.g. 30-Nov-26) |

3. **Drop the files on their cards**, confirm the closing date, click **Run checks and build**.
4. **Read the verdict**, fix what matters in Tally, then open the dashboard.

### Running from source (developers)

```bash
pip install -r requirements.txt
python -m tallydash                       # the app
python -m tallydash build --opening data/Masters_Opening.xml --txn data/Transactions.xml \
                          --closing data/Masters_Closing.xml --as-at 2026-11-30   # command line
```

## Documentation

| | |
|---|---|
| [Setup Guide (PDF)](docs/Tally-Dashboard-Setup-Guide.pdf) | Illustrated, start here |
| [01 Export from Tally](docs/01_export_from_tally.md) | The three exports, setting by setting |
| [02 Install and run](docs/02_install_and_run.md) | App, source, command line, outputs, settings |
| [03 How the numbers are built](docs/03_dashboard.md) | Voucher filters, GL logic, classification, every formula, stock |
| [04 Verify against Tally](docs/04_verify_against_tally.md) | Spot checks for the first run on a company |
| [05 Troubleshooting](docs/05_troubleshooting.md) | Common errors and fixes |
| [06 Data-quality checks](docs/06_data_quality.md) | Every check: what it catches, severity, how to fix |
| [Using an AI assistant](docs/AI_SETUP_PROMPT.md) | Copy-paste prompts for Claude / ChatGPT |

## Project layout

```
TallyDashboard.py           launcher used for the desktop app build
assets/                     app icon
run.bat / run.sh            start from source (developers only; users download the app)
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
- The Windows app is not code-signed, so SmartScreen warns on first run (More info › Run anyway).
- Files above about 1 GB may run out of memory (streaming parser planned).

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
