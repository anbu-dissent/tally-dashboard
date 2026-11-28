# Changelog

## 0.3.1 (Nov 2026): app no longer stops while you are in Tally

- Fixed "Could not load the file. Is the app window still open?". The app stopped itself after 40 seconds without a signal from its window, and browsers slow that signal down when the window is minimised or covered, which is what happens while you export from Tally. The app now stops when the window is actually closed, or after 30 minutes of silence.
- Waking the computer from sleep no longer stops the app.
- If the app does stop, the window says so and tells you to reopen it. No more pop-up alerts.

Found by a point-of-failure review of the app itself (not the accounting):
- **Sample then real data.** Loading your own file after trying the sample now removes the sample files and resets the as-at date. Before, the sample's 30-Nov-2026 as-at date silently carried over to your company.
- **Excel pack open during a re-run.** The run no longer fails; a new time-stamped pack is written beside the open one.
- **Antivirus or low memory stopping the helper processes.** The files are then read in one process instead of failing.
- **Blocked Documents folder** (Windows Controlled folder access). The app falls back to another folder instead of failing silently, and a start-up failure now shows a message box.
- **Double-click twice / updating.** A second launch brings the running window forward; a newer version replaces an older engine still running. Two copies can no longer share a port on Windows.
- **File dropped outside a card** no longer replaces the app with the raw XML.
- **Files cannot be changed during a run**, an upload cut off midway is rejected, and every button reports a stopped engine instead of doing nothing.
- Errors are in plain words (file open elsewhere, out of memory, disk full) and logged to `app.log`.
- The browser profile for the app window moved out of Documents to the local app-data folder. The parsed scratch copy of the books is deleted after each run.
- Other websites open in your browser cannot send commands to the app.

## 0.3.0 (Nov 2026): hardened against customised Tally data

Found by testing on a real company and a stress test of ~40 synthetic Tally customisations.

**Numbers**
- Custom voucher types (e.g. "GST Service") are counted whatever their parent is called, including renamed predefined types and types with a blank parent. Only orders, notes, stock journals, memorandum, reversing journals and attendance are left out.
- Vouchers that store postings in both the accounting and invoice view, or in both inventory tables, are read once (no double counting).
- Financial year taken from settings, the as-at date, or the year with most vouchers; one stray prior-year voucher no longer moves the year.
- As-at defaults to the last voucher date, not today.
- Current grouping (closing masters) used for classification; ledgers renamed mid-year matched by GUID; names matched ignoring case and spacing.
- Amount parser handles Rs./₹, (-), Dr/Cr, and forex text with the sign on either side; unreadable amounts are reported.
- Profit & Loss A/c found by its reserved name when renamed; non-integrated closing-stock ledgers handled in the closing check; void vouchers left out.
- Parser keeps UDF fields separate from Tally's own fields and never merges two amounts into one.

**Checks added**
How each voucher type was treated; voucher types found in masters; left-out types with value; left-out type that Tally counts (closing-gap test); closing masters exported for the wrong date / without closing-as-opening; FY range; unreadable amounts; ledgers regrouped / renamed; party or bank ledgers in the wrong group; Profit & Loss A/c identified. Opening difference explained as Tally's Unadjusted Forex Gain/Loss when forex openings exist, with `accept_opening_difference`.

**Input**
Clear messages for HTML, Excel, PDF, empty files and Tally report-format XML; UTF-16 without BOM detected in the app; wrong file on a card flagged.

## 0.2.0
Desktop app, three-file export with closing reconciliation, data-quality checks and verdict, branded UI, Windows/macOS build workflow.

## 0.1.0
First version: Tally XML to dashboard and Excel pack.
