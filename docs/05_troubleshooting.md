# Troubleshooting

| Message or symptom | What to do |
|---|---|
| `Python not found` (run.bat) | Install Python from python.org and tick **Add python.exe to PATH**. Close and reopen the folder, then run again. |
| `pip` fails at the office | Your network blocks PyPI. Ask IT, or run `python -m pip install --proxy http://proxy:port -r requirements.txt`. |
| Run button stays grey | Load the opening masters and transactions first. Closing masters are optional. |
| "These files come from different companies" | Export all three files with the same company open in Tally. |
| Verdict *Not reliable*, closing ledgers differ | Files exported for different dates, or entries posted between exports. Export all three again in one sitting; set the closing date in step 2 to the *Closing balance as on* date. |
| Windows SmartScreen blocks TallyDashboard.exe | The app is not code-signed. *More info > Run anyway*, or run from source with run.bat. |
| App opened but browser did not | Open the address shown in the black window (e.g. http://127.0.0.1:8765) yourself. |
| `No vouchers found in the transactions file` | You exported a report (e.g. Trial Balance) or used Excel/ASCII format. Re-export vouchers in **XML (Data Interchange)** via the Day Book route. |
| `No accounting lines were found for the period` | The FY detected does not match the vouchers. Set the FY start in step 2, or check the closing date. |
| Everything is "Other balance sheet items" | Groups were exported without their parents. Re-export **All Masters** with *Include dependent masters = Yes*. |
| *Income and expense ledgers open at zero* fails | Opening masters exported without *Export closing balance as opening balance = Yes*, or for the wrong date. |
| Very slow / memory error on a huge file | Close other programs; use `--shards 2`. For multi-GB files export the year in two halves and run each separately. |
| Dashboard opens blank | Open it in Chrome or Edge (not Internet Explorer). Check the browser console for errors and open an issue. |
| Names show `?` or odd characters | The export was saved in ASCII. Use XML (Data Interchange); it is Unicode. |
| Numbers in lakh look wrong | Use the **Units** selector at the top right (₹ / Lakh / Crore). Brackets mean negative. |

Still stuck? Paste the text printed by the run into your AI assistant (it shows totals and, in warnings, a few ledger names; remove anything you consider confidential) along with [AI_SETUP_PROMPT.md](AI_SETUP_PROMPT.md), or open a GitHub issue.
