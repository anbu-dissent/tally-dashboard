# Using an AI assistant to set this up (optional)

The tool itself does not use AI. If you are not comfortable with Python, any assistant (Claude, ChatGPT, Gemini) can walk you through setup or adapt the dashboard. Copy the prompt below into a new chat. Attach or paste the files it asks for.

**Do not upload your Tally XML files or the output workbook to a public AI service unless your firm's policy allows it.** The assistant does not need your data; it needs the project files and the messages printed on screen.

---

## Prompt 1: help me install and run it

```
I want to run the open-source project "tally-dashboard" on my Windows computer.
It turns three Tally XML exports (opening masters, transactions, closing masters)
into data-quality checks, an offline HTML finance dashboard and an Excel data pack.

My setup: [Windows 10/11 or Mac], Tally version [TallyPrime 4.x / ERP 9],
I [have / have not] installed Python before.

Guide me one step at a time and wait for my reply after each step:
1. Help me choose: the ready-made app from the Releases page, or run.bat with Python.
2. Walk me through the three Tally exports in docs/01_export_from_tally.md
   (I am attaching it), one file at a time.
3. Load them in the app and run the checks.
4. I will paste the verdict and the checks that failed; explain each in plain
   words and tell me what to fix in Tally first.

If I paste an error, explain what it means in plain words and give me the exact fix.
Do not ask me to share my accounting data.
```

## Prompt 2: my numbers do not match Tally

```
I ran tally-dashboard. Its numbers differ from Tally. Here is what I see:

- Check / figure: [e.g. Net profit FY to date]
- tally-dashboard shows: [amount]
- Tally shows: [amount, and which report]
- Verdict and failed checks from the app: [paste]
- Tally release: [ ]

Read docs/03_dashboard.md, docs/04_verify_against_tally.md and
docs/06_data_quality.md from the project (I am attaching them). Tell me the most likely cause and the exact setting or
re-export that fixes it. If it needs a group_map / ledger_map / closing_stock entry
in tallydash.json, write the JSON for me.
```

## Prompt 3: change or add something to the dashboard

```
I use the open-source project tally-dashboard. I want to [describe the change, e.g.
"add a chart of GST payable by month" or "show top 20 customers instead of 10" or
"add a tile for employee cost as % of revenue"].

I am attaching tallydash/model.py, tallydash/quality.py and tallydash/templates/dashboard.html.
Rules:
- Keep it offline: no external libraries, no CDN, no API calls.
- Compute numbers in model.py (Dr positive, Cr negative) and draw them in the template
  using the existing helpers barLine(), hbar() and table().
- New data checks go in quality.py as one C.add(...) call with why/fix text and detail rows.
- Keep the colour palette: Ink #0C0C0F, DA White #F3F4F5, Cyprus Blue #133B5C as the only accent.
- Give me complete replacement code for the functions you change, and tell me exactly
  where each piece goes.
- Tell me how to check the new figure against a Tally report.
```

---

If you use Claude Code or a similar coding agent, you can open the project folder and simply say: *"Read README.md and docs/, then run the sample and explain the output."*
