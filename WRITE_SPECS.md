# Writing new reel specs (topic bank)

The daily GitHub workflow takes **one file from `bank/` per day** (alphabetical order), renders it, and deletes it from the bank.
So the bank must always have specs. **10 specs = 10 days.** When the bank is empty, the workflow fails and GitHub emails you.

File names decide the order: `bank/001_sumifs.json`, `bank/002_ctrl_t.json`, ...

## How to make specs with a free Claude chat
1. Open a new Claude chat.
2. Attach these files from the repo: `CLAUDE_CONTEXT.md`, `WRITE_SPECS.md`, `queue.json`, and both example specs (`reels/2026-12-05/spec.json` and `reels/2026-12-06/spec.json`).
3. Send this message (change the number):

> Read the attached files. Write **7** new reel spec JSON files for my topic bank, following WRITE_SPECS.md exactly.
> Don't repeat any topic or tag in queue.json or in my bank list: [paste your current bank file names].
> Verify every formula and every result value against the table data. Give each file with its file name.

4. Save each JSON into `bank/` (GitHub website: **Add file → Create new file → `bank/008_name.json`**, paste, then **Commit**).
5. Optional check: **Actions → Daily Reel → Run workflow** renders the next spec immediately.

## Spec format

```json
{
  "tag": "SUMIFS",
  "topic": "SUMIFS se month-wise sales total",
  "scenes": [ ...scene objects... ],
  "caption": "..."
}
```
`id` and `tip_no` are added automatically. Leave them out.

Scenes, in this order: `hook`, `table`, then `type` and/or `keys`, then `list`, then `cta`.

| type | fields | `say` (one entry per cue, in order) |
|---|---|---|
| `hook` | `lines` (2-3 short lines; the last one shows in red), `box` (1-2 lines in a yellow box) | [about the lines, about the box] |
| `table` | `title`, `subtitle`, `headers` (2-3 columns), `rows` (max 5), `note` ([red line, grey line]), `refs` | [title + subtitle, note] |
| `type` | `step`, `title`, `headers`, `rows`, `cell` [row, col], `text` (what gets typed; formulas start with `=`), `result` (value shown after a formula), `note`, `refs` | [intro, the typed text read aloud, note] |
| `keys` | `step`, `title`, `headers`, `rows`, `sel` [row, col], `keys` (e.g. `["Ctrl","E"]`), `fill` (`[[row, col, "value"], ...]`, cells that appear after the key press), `done`, `refs` | [intro, the keys, done] |
| `list` | `big` (1-2 short lines), `sub`, `items` (max 4 short items) | [big 1, big 2, sub, item 1, item 2, item 3, item 4] (one per element shown) |
| `cta` | nothing else | `["इसे save कर लो, काम आएगा!", "ऐसी ही Excel और MIS tips के लिए, follow करो!"]` |

Row and column numbers in `cell`, `sel` and `fill` are 0-based and count **data rows only**:
row 0 = Excel row 2, because the header row is Excel row 1. Column 0 = A.

## Rules
- **On-screen text:** Hinglish in Roman script, short (each line under ~28 characters).
- **`say`:** the same meaning as the on-screen text, in **natural spoken Hinglish**: Hindi words in Devanagari,
  English/Excel words in Roman script, like people talk ("बस B6 select करो और दबाओ Alt plus equal!").
  The voice (Sarvam AI "Shubh", male, Hindi + English) reads both. Keep it conversational, not formal Hindi.
  Read formulas aloud naturally: "equal to SUMIFS, C2 से C6, ...". Use few commas (each comma is a pause).
- **`refs: true`** when a formula uses cell references, so the A/B/C letters and row numbers appear.
- **Correctness:** every formula, shortcut and result must be right for the table shown. If a function needs Excel 365 or 2021, say so in the caption.
- **Length:** the whole voiceover should be about 35-50 seconds.
- **Topics:** practical office and MIS work that can be shown on a small table. Formulas: SUMIFS, COUNTIFS, IFERROR, TEXT, UNIQUE, FILTER, SORT, TEXTJOIN, DATEDIF, EOMONTH, INDEX-MATCH, IFS, ROUND, NETWORKDAYS. Shortcuts: Ctrl+T, Ctrl+Shift+L, Alt+=, Ctrl+;, Ctrl+D. Data cleaning: TRIM, PROPER, remove duplicates. MIS tricks: month-wise totals, ageing, % achievement, top N. Rotate categories from day to day.
- **Caption:** Hinglish. Start with a hook line, then a short explanation (formula or steps), then 3-4 uses with 👉, then "Save karo, kaam aayega 📌", then "Daily Excel & MIS tips ke liye Follow karo!", then 12-15 hashtags. Keep it under 2,000 characters, with at most 25 hashtags.

## Test a spec on your own computer (optional)
```bash
pip install kokoro-onnx soundfile numpy pillow    # plus ffmpeg installed
# download kokoro-v1.0.onnx and voices-v1.0.bin (links in .github/workflows/daily-reel.yml) into a folder, then:
KOKORO_DIR=path/to/folder python3 generator/make_reel.py bank/001_x.json test_out --preview   # writes test_out/preview.png
```
