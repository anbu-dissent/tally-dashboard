# Troubleshooting

| Message or symptom | What to do |
|---|---|
| `Python not found` (run.bat, source only) | Install Python from python.org and tick **Add python.exe to PATH**. Close and reopen the folder, then run again. |
| `pip` fails at the office | Your network blocks PyPI. Ask IT, or run `python -m pip install --proxy http://proxy:port -r requirements.txt`. |
| Run button stays grey | Load the opening masters and transactions first. Closing masters are optional. |
| "These files come from different companies" | Export all three files with the same company open in Tally. |
| Verdict *Not reliable*, closing ledgers differ | Files exported for different dates, or entries posted between exports. Export all three again in one sitting; set the closing date in step 2 to the *Closing balance as on* date. |
| "Could not load the file. Is the app window still open?" (v0.3.0) | A bug in v0.3.0: the app stopped itself while its window was minimised. Download v0.3.1 or later. |
| Nothing happens for several seconds after double-clicking | Normal on first start (5 to 15 seconds, longer if antivirus scans the file). Do not double-click again; a second launch only brings the same window forward. |
| "Tally Dashboard could not start" message, or the app never appears | Antivirus or Windows *Controlled folder access* is blocking it. Allow TallyDashboard.exe in your antivirus. Details are in `app.log` in the app folder, or `TallyDashboard-error.log` in your Temp folder. |
| "Tally Dashboard has stopped running in the background" | Close the window and open the app again. Loaded files are kept. |
| The Excel pack has a time in its name (e.g. `_data_pack_143015.xlsx`) | The earlier pack was open in Excel during the run, so a new file was written beside it. |
| The app does not run on Windows 7/8 or 32-bit Windows | The packaged app needs Windows 10/11 64-bit. Copy the three XML files to a newer computer, or run from source. |
| Windows SmartScreen blocks TallyDashboard.exe | The app is not code-signed. *More info > Run anyway*, or run from source with run.bat. |
| Double-clicked but no window appeared | Wait 10 seconds (first start unpacks the app). Then open http://127.0.0.1:8765 in Edge or Chrome. The log is in Documents › Tally Dashboard › app.log. |
| Needed "Run as administrator" | Not needed with the app from Releases: it keeps files in Documents. If you run from source, unzip the project outside Program Files. |
| `No vouchers found in the transactions file` | You exported a report (e.g. Trial Balance) or used Excel/ASCII format. Re-export vouchers in **XML (Data Interchange)** via the Day Book route. |
| `No accounting lines were found for the period` | The FY detected does not match the vouchers. Set the FY start in step 2, or check the closing date. |
| Everything is "Other balance sheet items" | Groups were exported without their parents. Re-export **All Masters** with *Include dependent masters = Yes*. |
| *Income and expense ledgers open at zero* fails | Opening masters exported without *Export closing balance as opening balance = Yes*, or for the wrong date. |
| Very slow / memory error on a huge file | Close other programs; use `--shards 2`. For multi-GB files export the year in two halves and run each separately. |
| Dashboard opens blank | Open it in Chrome or Edge (not Internet Explorer). Check the browser console for errors and open an issue. |
| Names show `?` or odd characters | The export was saved in ASCII. Use XML (Data Interchange); it is Unicode. |
| Numbers in lakh look wrong | Use the **Units** selector at the top right (₹ / Lakh / Crore). Brackets mean negative. |

Still stuck? Paste the text printed by the run into your AI assistant (it shows totals and, in warnings, a few ledger names; remove anything you consider confidential) along with [AI_SETUP_PROMPT.md](AI_SETUP_PROMPT.md), or open a GitHub issue.
