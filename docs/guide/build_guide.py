"""Builds docs/Tally-Dashboard-Setup-Guide.pdf from this script (HTML -> PDF with Playwright).

    pip install playwright && playwright install chromium
    python docs/guide/build_guide.py

Screens of the app are real screenshots (sample company). Tally screens are drawn
illustrations with the exact settings, not copies of Tally's own screens.
"""
import base64
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FONTS = os.path.join(ROOT, "tallydash", "static", "fonts")
OUT = os.path.join(ROOT, "docs", "Tally-Dashboard-Setup-Guide.pdf")
VERSION = "0.3.0"


def b64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def img(name):
    return f"data:image/png;base64,{b64(os.path.join(HERE, 'img', name))}"


def font_css():
    out = []
    for w in (300, 400, 500, 600, 700):
        out.append(f"@font-face{{font-family:Sora;font-weight:{w};src:url(data:font/woff2;base64,"
                   f"{b64(os.path.join(FONTS, f'sora-latin-{w}-normal.woff2'))}) format('woff2')}}")
    out.append("@font-face{font-family:Playfair;font-style:italic;src:url(data:font/woff2;base64,"
               f"{b64(os.path.join(FONTS, 'playfair-display-latin-400-italic.woff2'))}) format('woff2')}}")
    return "\n".join(out)


def panel(title, rows, crumb):
    """Illustration of a TallyPrime export configuration screen."""
    r = "".join(f'<div class="pr{" hl" if h else ""}"><span>{k}</span><span>{v}</span></div>' for k, v, h in rows)
    return f'''<div class="panelwrap"><div class="crumb">{crumb}</div>
      <div class="panel"><div class="ph">{title}</div>{r}</div>
      <div class="cap">Illustration of the TallyPrime export screen. Highlighted rows are the ones people get wrong.</div></div>'''


def key(*ks):
    return "".join(f'<span class="key">{k}</span>' for k in ks)


CSS = """
@page { size: A4; margin: 0 }
* { box-sizing: border-box }
body { margin: 0; font-family: Sora, Arial, sans-serif; color: #1A1A1D; font-size: 10.5pt; line-height: 1.5 }
.page { width: 210mm; height: 297mm; position: relative; overflow: hidden; page-break-after: always; background: #F3F4F5; padding: 18mm 18mm 16mm }
.dark { background: #0C0C0F; color: #F3F4F5 }
.eyebrow { font-size: 8pt; font-weight: 500; letter-spacing: .16em; text-transform: uppercase; color: #71899D }
.dark .eyebrow { color: #A0B1BE }
h1 { font-weight: 400; font-size: 34pt; line-height: 1.12; margin: 10mm 0 6mm }
h1 em, h2 em { font-family: Playfair, Georgia, serif; font-style: italic; font-weight: 400 }
h2 { font-weight: 600; font-size: 19pt; margin: 3mm 0 3mm; line-height: 1.2 }
h3 { font-size: 11.5pt; margin: 6mm 0 2mm; font-weight: 600 }
p { margin: 0 0 3mm }
.lead { font-size: 11.5pt; color: #3a4350; max-width: 160mm }
.dark .lead { color: #C9CED6 }
.foot { position: absolute; left: 18mm; right: 18mm; bottom: 9mm; display: flex; justify-content: space-between; font-size: 7.5pt; color: #71899D }
.dark .foot { color: #71899D }
.stepno { display: inline-flex; width: 9mm; height: 9mm; border: 1.2pt solid #133B5C; color: #133B5C; border-radius: 50%; align-items: center; justify-content: center; font-weight: 600; font-size: 10pt; margin-right: 3mm; vertical-align: middle }
.shot { width: 100%; border: 1pt solid #DCDFE4; border-radius: 3mm; display: block; background: #fff }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 7mm }
.box { background: #F8F8F9; border: 1pt solid #DCDFE4; border-radius: 3mm; padding: 4.5mm 5mm }
.box.ink { background: #0C0C0F; color: #F3F4F5; border-color: #0C0C0F }
.box.ink .muted { color: #A0B1BE }
.muted { color: #5A6573 }
.key { display: inline-block; border: 1pt solid #A0B1BE; border-bottom-width: 2pt; border-radius: 1.5mm; padding: 0 2mm; font-size: 9pt; font-weight: 600; margin: 0 1mm; background: #fff; color: #1A1A1D }
ol.steps { padding-left: 5mm; margin: 0 } ol.steps li { margin-bottom: 2mm }
.panelwrap { margin: 2mm 0 0 }
.crumb { font-size: 8.5pt; color: #5A6573; margin-bottom: 2mm }
.panel { border: 1pt solid #9aa7b4; border-radius: 1.5mm; overflow: hidden; background: #fff; font-size: 9.5pt }
.ph { background: #41627D; color: #fff; padding: 2mm 4mm; font-weight: 600 }
.pr { display: flex; justify-content: space-between; padding: 1.6mm 4mm; border-top: .6pt solid #eef0f3 }
.pr span:last-child { font-weight: 600; font-style: italic }
.pr.hl { background: #F6E7B6 }
.cap { font-size: 7.5pt; color: #71899D; margin-top: 1.5mm }
.flow { display: flex; align-items: stretch; gap: 3mm; margin: 6mm 0 }
.flow .n { flex: 1; background: #F8F8F9; border: 1pt solid #DCDFE4; border-radius: 3mm; padding: 4mm }
.flow .n b { display: block; font-size: 10.5pt; margin-bottom: 1mm }
.flow .n span { font-size: 8.5pt; color: #5A6573 }
.flow .ar { align-self: center; color: #133B5C; font-size: 15pt }
.flow .n.ink { background: #0C0C0F; color: #F3F4F5; border-color: #0C0C0F } .flow .n.ink span { color: #A0B1BE }
table.t { width: 100%; border-collapse: collapse; font-size: 9pt } table.t td, table.t th { border-bottom: .6pt solid #DCDFE4; padding: 2mm 2mm; text-align: left; vertical-align: top }
table.t th { font-size: 7.5pt; letter-spacing: .1em; text-transform: uppercase; color: #71899D; font-weight: 600 }
.pill { display: inline-block; font-size: 7pt; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; border-radius: 99px; padding: .6mm 2.2mm; color: #fff }
.g { background: #3d7a5a } .a { background: #8a6a1e } .r { background: #7a3535 }
.callouts { counter-reset: c; padding: 0; margin: 3mm 0 0; list-style: none } .callouts li { counter-increment: c; margin-bottom: 2mm; padding-left: 8mm; position: relative }
.callouts li:before { content: counter(c); position: absolute; left: 0; top: .3mm; width: 5.5mm; height: 5.5mm; border-radius: 50%; background: #133B5C; color: #fff; font-size: 7.5pt; font-weight: 600; display: flex; align-items: center; justify-content: center }
.win { border: 1pt solid #9aa7b4; border-radius: 2mm; background: #1f4e79; color: #fff; padding: 5mm; font-size: 9pt }
.win b { font-size: 12pt; display: block; margin-bottom: 2mm }
.win .btns { display: flex; justify-content: flex-end; gap: 3mm; margin-top: 4mm } .win .btns span { border: 1pt solid #fff; padding: 1mm 4mm; border-radius: 1mm }
.win u { color: #cfe3ff }
"""


def foot(n):
    return f'<div class="foot"><span>Tally Dashboard v{VERSION} · Setup guide</span><span>{n}</span></div>'


def build_html():
    pages = []
    pages.append(f'''<div class="page dark">
      <div class="eyebrow" style="margin-top:30mm">Setup guide · Version {VERSION}</div>
      <h1>Your Tally books,<br><em>checked</em> before they<br>are charted.</h1>
      <p class="lead">From three Tally exports to a data-quality verdict, a CFO dashboard and an Excel pack, in about ten minutes. Runs on your computer; your data never leaves it.</p>
      <div style="position:absolute;left:18mm;right:18mm;bottom:40mm">
        <div class="flow">
          <div class="n ink"><b>1 · Get the app</b><span>Download, double-click. Nothing to install.</span></div>
          <div class="n ink"><b>2 · Export from Tally</b><span>Three XML files, five minutes.</span></div>
          <div class="n ink"><b>3 · Load and run</b><span>Drop the files, one click.</span></div>
          <div class="n ink"><b>4 · Read the results</b><span>Verdict, dashboard, Excel pack.</span></div>
        </div>
      </div>
      <div class="foot"><span>Open source · MIT licence · Not affiliated with Tally Solutions</span><span style="white-space:nowrap">Built by Anbuselvan A S</span></div></div>''')

    pages.append(f'''<div class="page">
      <div class="eyebrow">How it works</div>
      <h2>What the app does with your <em>books</em></h2>
      <p class="lead">Most MIS errors come from data, not formulas. The app rebuilds the year from every voucher, proves it against Tally's own closing balances, and only then draws charts.</p>
      <div class="flow">
        <div class="n"><b>Opening masters</b><span>Ledgers, groups and open bills at the start of the year</span></div>
        <div class="ar">+</div>
        <div class="n"><b>Transactions</b><span>Every voucher from FY start to your closing date</span></div>
        <div class="ar">=</div>
        <div class="n ink"><b>Rebuilt books</b><span>Trial balance, P&amp;L, cash, ageing</span></div>
        <div class="ar">⇄</div>
        <div class="n"><b>Closing masters</b><span>Tally's own closing balances, used as proof</span></div>
      </div>
      <div class="cols">
        <div class="box"><h3 style="margin-top:0">You get</h3>
          <ol class="steps"><li><b>A verdict</b> on your data: Clean, Review before use, or Not reliable.</li>
          <li><b>About 35 data checks</b>, each with why it matters and how to fix it in Tally.</li>
          <li><b>A dashboard</b>: revenue, profit, cash, money in and out, receivables and payables ageing, top customers and vendors, month-wise P&amp;L.</li>
          <li><b>An Excel pack</b> with GL lines, trial balance and every finding, with live formulas.</li></ol></div>
        <div class="box"><h3 style="margin-top:0">What you need</h3>
          <ol class="steps"><li>TallyPrime (any recent release). Tally.ERP 9 works without the closing check.</li>
          <li>A Windows or Mac computer. No Python, no admin rights.</li>
          <li>Ten minutes, and the company open in Tally.</li></ol>
          <h3>Privacy</h3><p class="muted">The app runs only on this computer (address 127.0.0.1). Files are copied to <b>Documents › Tally Dashboard</b>. Nothing is uploaded.</p></div>
      </div>
      <h3>The three verdicts</h3>
      <table class="t"><tr><td style="width:38mm"><span class="pill g">Clean</span></td><td>Everything ties to Tally and no data issues were found.</td></tr>
        <tr><td><span class="pill a">Review before use</span></td><td>Books tie to Tally. Some views (usually ageing or cash) are affected by data issues listed below the verdict.</td></tr>
        <tr><td><span class="pill r">Not reliable</span></td><td>A critical check failed: the numbers do not tie. The check says which export setting to fix.</td></tr></table>
      {foot(2)}</div>''')

    pages.append(f'''<div class="page">
      <div class="eyebrow">Step 1</div>
      <h2><span class="stepno">1</span>Download and open the app</h2>
      <div class="cols">
        <div><h3>Windows</h3><ol class="steps">
          <li>Open the project's GitHub page and click <b>Releases</b> (right-hand side).</li>
          <li>Download <b>TallyDashboard-Windows.exe</b>. Save it anywhere, e.g. Desktop.</li>
          <li>Double-click it. The app opens in its own window.</li>
          <li>First time only: Windows may show a blue warning because the app is new and not code-signed. Click <b>More info</b>, then <b>Run anyway</b>.</li></ol>
          <div class="win" style="margin-top:4mm"><b>Windows protected your PC</b>Microsoft Defender SmartScreen prevented an unrecognised app from starting.<br><u>More info</u>
            <div class="btns"><span>Run anyway</span><span>Don't run</span></div></div>
          <div class="cap">Illustration. "Run anyway" appears after you click "More info".</div></div>
        <div><h3>Mac</h3><ol class="steps">
          <li>Download <b>TallyDashboard-macOS.zip</b> from Releases and double-click to unzip.</li>
          <li>Move <b>Tally Dashboard</b> to Applications.</li>
          <li>First time only: right-click the app › <b>Open</b> › <b>Open</b> (macOS asks once for apps from outside the App Store).</li></ol>
          <h3>Good to know</h3><ol class="steps">
          <li>No installation, no admin rights, no Python.</li>
          <li>Your files and results live in <b>Documents › Tally Dashboard</b>.</li>
          <li>Close the window to quit. The app stops by itself.</li>
          <li>First time? Click <b>Try it with a sample company</b> to see a full run before exporting your own data.</li></ol></div>
      </div>
      <h3>The app when it opens</h3>
      <img class="shot" src="{img('app_empty.png')}" style="height:88mm;object-fit:cover;object-position:top">
      {foot(3)}</div>''')

    pages.append(f'''<div class="page">
      <div class="eyebrow">Step 2 of 4 · Export from Tally</div>
      <h2><span class="stepno">2</span>Export three files from <em>Tally</em></h2>
      <p class="lead">First decide your <b>closing date</b> (e.g. 30-Nov-26 or 31-Mar-27). Open the company in TallyPrime and export the three files one after the other, so nobody posts a voucher in between.</p>
      <h3>File A · Opening masters</h3>
      <div class="cols"><div><ol class="steps">
        <li>Gateway of Tally › press {key('Alt','E')} (Export) › <b>Masters</b>.</li>
        <li>Press {key('C')} or open the configuration list and set the values shown.</li>
        <li><b>Closing balance as on</b> = the day <b>before</b> your FY starts. For FY 2026-27 that is 31-Mar-26.</li>
        <li>File name: <b>Masters_Opening.xml</b>. Export.</li></ol>
        <div class="box" style="margin-top:4mm"><b>Why "closing balance as opening"?</b><p class="muted" style="margin:1mm 0 0">It exports every balance as on the date you give, so the file holds the true opening for the year, with income and expense ledgers at zero. Without it, Tally exports balances from the start of the books, possibly years ago.</p></div></div>
        <div>{panel('Export configuration', [('Type of master', 'All Masters', 0), ('Include dependent masters', 'Yes', 0), ('Export closing balance as opening balance', 'Yes', 1), ('Closing balance as on', '31-Mar-26', 1), ('File format', 'XML (Data Interchange)', 1), ('File name', 'Masters_Opening.xml', 0)], 'Gateway of Tally › Alt+E › Masters')}</div></div>
      <h3>File B · Transactions</h3>
      <div class="cols"><div><ol class="steps">
        <li>Gateway of Tally › {key('Alt','E')} › <b>Transactions</b>.</li>
        <li>Press {key('F2')} and set the period: FY start to your closing date.</li>
        <li>Vouchers: <b>All Vouchers</b>. Format: <b>XML (Data Interchange)</b>.</li>
        <li>File name: <b>Transactions.xml</b>. Export.</li></ol>
        <p class="muted" style="margin-top:3mm">Alternative in any release: Day Book › {key('Alt','F2')} (period) › {key('Alt','E')} › Export, format XML (Data Interchange). <b>Not HTML or Excel</b>: the app will tell you if a file is in the wrong format.</p></div>
        <div>{panel('Export configuration', [('Period', '1-Apr-26 to 30-Nov-26', 1), ('Type of vouchers', 'All Vouchers', 0), ('File format', 'XML (Data Interchange)', 1), ('File name', 'Transactions.xml', 0)], 'Gateway of Tally › Alt+E › Transactions')}</div></div>
      {foot(4)}</div>''')

    pages.append(f'''<div class="page">
      <div class="eyebrow">Step 2 of 4 · Export from Tally</div>
      <h3 style="margin-top:2mm">File C · Closing masters (strongly recommended)</h3>
      <div class="cols"><div><ol class="steps">
        <li>Repeat File A, changing only <b>Closing balance as on</b> to your closing date, the same date your transactions end.</li>
        <li><b>Export closing balance as opening balance</b> must still be <b>Yes</b>.</li>
        <li>File name: <b>Masters_Closing.xml</b>.</li></ol>
        <div class="box ink" style="margin-top:4mm"><b>This file is the proof.</b><p class="muted" style="margin:1mm 0 0">The app checks opening + every voucher = Tally's closing balance, ledger by ledger, and that profit matches. If this passes, the dashboard agrees with Tally.</p></div></div>
        <div>{panel('Export configuration', [('Type of master', 'All Masters', 0), ('Include dependent masters', 'Yes', 0), ('Export closing balance as opening balance', 'Yes', 1), ('Closing balance as on', '30-Nov-26', 1), ('File format', 'XML (Data Interchange)', 1), ('File name', 'Masters_Closing.xml', 0)], 'Gateway of Tally › Alt+E › Masters')}</div></div>
      <h3>Four rules that avoid most problems</h3>
      <table class="t"><tr><th style="width:8mm">#</th><th>Rule</th><th>What goes wrong otherwise</th></tr>
        <tr><td>1</td><td><b>Same company, same closing date, one sitting.</b></td><td>The closing check fails, correctly, because the files describe different books.</td></tr>
        <tr><td>2</td><td><b>Opening masters as on the day before the FY starts</b>, with closing-as-opening = Yes.</td><td>"Income and expense ledgers open at zero" fails; openings are wrong.</td></tr>
        <tr><td>3</td><td><b>Closing masters with closing-as-opening = Yes</b>, as on the closing date.</td><td>"Opening and closing masters agree on ledgers with no entries" fails: the file carries balances from the start of the books.</td></tr>
        <tr><td>4</td><td><b>XML (Data Interchange)</b> for all three, never HTML, Excel or ASCII.</td><td>The app refuses the file and tells you which format to use.</td></tr></table>
      <h3>Tally.ERP 9</h3>
      <p class="muted">Masters: Display › List of Accounts › {key('Alt','E')}, format XML. Transactions: Day Book › {key('Alt','F2')} › {key('Alt','E')}, format XML. If your release has no "closing balance as opening" option, skip the closing file and use the spot checks in docs/04_verify_against_tally.md.</p>
      {foot(5)}</div>''')

    pages.append(f'''<div class="page">
      <div class="eyebrow">Step 3</div>
      <h2><span class="stepno">3</span>Load the files and run</h2>
      <img class="shot" src="{img('app_loaded.png')}">
      <ol class="callouts">
        <li><b>Drop each file on its card</b>, or click the card to choose. The card shows the company name and voucher dates it found, and warns in red if a file is HTML, Excel, or on the wrong card.</li>
        <li>If the three files come from different companies, a warning appears under the cards.</li></ol>
      <img class="shot" src="{img('app_dates.png')}" style="margin-top:4mm">
      <ol class="callouts" start="3" style="counter-reset:c 2">
        <li><b>Closing balance date</b>: the "Closing balance as on" date of your closing masters. It is pre-filled from your last voucher.</li>
        <li><b>Advanced settings</b> (optional): month-end stock values for an exact monthly gross profit, and overrides if a check asks for one.</li></ol>
      <ol class="callouts" style="counter-reset:c 4"><li>Click <b>Run checks and build</b>. Seconds for most companies; a minute or two for very large files.</li></ol>
      {foot(6)}</div>''')

    pages.append(f'''<div class="page">
      <div class="eyebrow">Step 4</div>
      <h2><span class="stepno">4</span>Read the <em>verdict</em> first</h2>
      <img class="shot" src="{img('app_results.png')}" style="max-height:150mm;object-fit:cover;object-position:top">
      <ol class="callouts">
        <li><b>Verdict</b>: read it before any number. "Proven against Tally's closing masters" means the closing check passed.</li>
        <li><b>Headline numbers</b> in ₹ lakh for the year to date.</li>
        <li><b>Open dashboard</b>, download the <b>Excel data pack</b> or the raw tables, or open the output folder.</li>
        <li><b>Checks</b>, issues first. Click any check for <i>why it matters</i>, <i>how to fix it in Tally</i> and the rows behind it. The full list is in the Excel pack, one sheet per finding.</li></ol>
      {foot(7)}</div>''')

    pages.append(f'''<div class="page">
      <div class="eyebrow">Results</div>
      <h2>The <em>dashboard</em></h2>
      <img class="shot" src="{img('dash_top.png')}">
      <div class="cols" style="margin-top:5mm">
        <div class="box"><h3 style="margin-top:0">What is on it</h3><p class="muted">Revenue, gross and net profit by month · cash and bank with OD · money in vs out · receivables vs payables · bill-wise ageing · top customers and vendors · expense breakdown · month-wise P&amp;L · balance sheet summary · items to review.</p></div>
        <div class="box"><h3 style="margin-top:0">Sharing it</h3><p class="muted">It is a single HTML file in <b>Documents › Tally Dashboard › out</b>. It opens offline in any browser. Email it, or print it to PDF. Use the <b>View</b> menu for a single month and <b>Units</b> for ₹, lakh or crore.</p></div></div>
      {foot(8)}</div>''')

    pages.append(f'''<div class="page">
      <div class="eyebrow">Help</div>
      <h2>If something does not match</h2>
      <table class="t"><tr><th>You see</th><th>Likely cause</th><th>Fix</th></tr>
        <tr><td>File card shows "HTML report" or "not XML"</td><td>Exported in HTML / Excel / ASCII</td><td>Export again with File format = XML (Data Interchange)</td></tr>
        <tr><td><span class="pill r">Critical</span> Opening and closing masters agree on ledgers with no entries</td><td>Closing masters exported with closing-as-opening = No, or another date</td><td>Re-export closing masters: closing-as-opening = Yes, your closing date</td></tr>
        <tr><td><span class="pill r">Critical</span> Ledger closing balances match Tally</td><td>Files exported on different dates, or entries changed in between</td><td>Export all three again in one sitting</td></tr>
        <tr><td><span class="pill r">Critical</span> No left-out voucher type is counted by Tally</td><td>An unusual custom voucher type was left out</td><td>Advanced settings: add the named type to include_voucher_types</td></tr>
        <tr><td>Opening difference equals "Unadjusted Forex Gain/Loss" in Tally's Balance Sheet</td><td>Foreign-currency openings; Tally keeps this outside ledgers</td><td>Set accept_opening_difference to that amount</td></tr>
        <tr><td>Profit differs only by stock</td><td>Closing stock is not a voucher</td><td>Enter month-end stock in Advanced settings</td></tr>
        <tr><td><span class="pill a">Warning</span> Ledger balance vs bill-wise outstanding</td><td>On Account receipts / payments not matched to bills</td><td>Adjust Agst Ref in Tally; until then that amount shows as unallocated</td></tr>
        <tr><td>Windows blocks the app</td><td>App is not code-signed</td><td>More info › Run anyway</td></tr></table>
      <h3>Where things are</h3>
      <table class="t"><tr><td style="width:60mm">Your loaded files</td><td>Documents › Tally Dashboard › data</td></tr>
        <tr><td>Dashboard, Excel pack, CSVs</td><td>Documents › Tally Dashboard › out</td></tr>
        <tr><td>Every check explained</td><td>docs/06_data_quality.md on the GitHub page</td></tr>
        <tr><td>Help from an AI assistant</td><td>docs/AI_SETUP_PROMPT.md: copy-paste prompts for Claude or ChatGPT. Do not upload your XML files to them.</td></tr></table>
      <div class="box ink" style="margin-top:8mm"><b>Report a problem</b><p class="muted" style="margin:1mm 0 0">Open an issue on the GitHub page with the check name, the two numbers, and your Tally release. Never attach your company's files; the sample generator in the project can reproduce most problems with made-up data.</p></div>
      {foot(9)}</div>''')
    return f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{font_css()}{CSS}</style></head><body>{''.join(pages)}</body></html>"


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    html = os.path.join(HERE, "_guide.html")
    with open(html, "w", encoding="utf-8") as f:
        f.write(build_html())
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto("file://" + html)
        pg.wait_for_timeout(500)
        pg.pdf(path=OUT, format="A4", print_background=True, prefer_css_page_size=True)
        b.close()
    os.remove(html)
    print(OUT)
