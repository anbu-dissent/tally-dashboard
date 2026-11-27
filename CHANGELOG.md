# Changelog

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
