# Evening run: Apps Script app reel (replaces the evening Excel reel)

One reel a day, id = `YYYY-MM-DD-pm` (IST). Style: product-launch video of a real Google Sheets + Apps Script web app.
`studio/` holds a complete finished example (the sales dashboard reel). Copy it, never edit it in place.
If the id is already in `queue.json`, stop.

## 1. Set up
```bash
cp -r studio /home/claude/ev && cd /home/claude/ev && npm install --silent
python3 -c "import playwright, numpy"   # if missing: pip install --break-system-packages playwright numpy
```

## 2. Pick the app
Not in `queue.json`, and a different kind of app from the last few evenings. Ideas: attendance, stock/inventory, invoice maker,
leave approval, expense tracker, task board, customer follow-up (CRM), payment reminder, order tracking, production tracker,
visitor entry, quotation maker, salary slip, delivery tracking, QR asset register, feedback form with live results.

## 2b. Pick a design that has never been used (Satyam's firm rule: every reel has a unique dashboard design)
- Read every `design` in `queue.json` and look at the `cover.jpg` of the last 10 `-pm` reels.
- Choose all four new: **layout | palette | main visual | wow moment**. Different words for the same look do not count.
- Layouts to draw from: bento grid, kanban lanes, calendar wall, timeline, map or floor plan, split screen, card stack, receipt or ticket,
  ID-card wall, radial centrepiece, chat feed, control-room wall, magazine page, shelf or warehouse view, game-style scoreboard, phone-first.
- The layout should come from the app itself (attendance = wall of faces, stock = shelves, invoice = paper bill), so a viewer can tell two reels apart with the text hidden.
- Also change the fonts, card shapes and the video's background colours. Add new fonts from npm `@fontsource` in the work folder and in `film.py` there.
- Before rendering, put the new still next to the last 10 covers. If it looks like any of them, redesign it.

## 3. Build it: `app/Code.gs` + `app/Index.html`
- It must really work: the viewer gets this code. ES5 only (`var`, no arrow functions, template literals or destructuring),
  `SpreadsheetApp.openById(SHEET_ID)`, never `getActiveSpreadsheet()`. Put sheet text on the page with `textContent`, never `innerHTML`.
- Return dates from Code.gs as text. Anything that writes to the Sheet checks its input and uses `LockService`.
- Keep the film hooks: `setRows(rows)` and a `draw(from, to, k)` style function, so stage.html can show any moment exactly.
- **Design: never a boring office template** (Satyam rejected a green sidebar with plain white cards). Bold colour, big numbers,
  unusual charts or cards, strong contrast. Give each day a **new** palette and layout; do not just recolour the sales dashboard.
- Invented demo data only. Never real company names, customers or figures. No dates later than today.
- Adapt `test.py` to the new app: it runs the real Code.gs + Index.html against a mocked Google, including the missing-tab error. It must pass.

## 4. Film it: `stage.html`, `audio.py`
Keep the look (tag pill, big headline with a coloured italic part, browser window with 3D tilt and zooms, moving cursor with clicks,
black caption pills, blur between scenes, phone view, comment ending with `mis_tips_hindi`). 20-28 seconds. Roman-script Hinglish, short lines.
1. 0-3 s: the finished app, already on screen in the very first frame
2. the plain Google Sheet, then the Apps Script code and Deploy (about 6 s; the code shown must match Code.gs)
3. the app being used: 2-3 clicks with visible results and one "wow" moment that suits this app
4. phone view, then "Comment karo KEYWORD" (one keyword that fits the app)
Vary the headlines, the wow moment and the order from day to day. Match the sound times in `audio.py` to the clicks and scene changes,
change its tempo and chords a little each day, and keep its `D` equal to `END` in stage.html. Music and effects only, no voice.

## 5. Check, then render
```bash
python3 test.py
python3 film.py stills 0 2 4 7 10 13 16 19 22 24   # look at every picture at full size
python3 film.py all reel.mp4
```
Fix any cut-off, overlapping or tiny text, empty areas and wrong numbers before the full render. Afterwards look at a frame sheet of reel.mp4.

## 6. Caption: `caption.txt`
Hinglish. Hook line, 3 steps, 3-4 features with ✅ (only things the app really does), `Comment mein "KEYWORD" likho 👇 DM mein bhej dunga.`,
`Save karo, kaam aayega 📌`, follow line for Google Sheets, Apps Script aur automation, 8-12 hashtags.

## 7. Publish
```bash
cd <repo> && git pull --rebase && python3 scripts/add_evening.py /home/claude/ev "<tag>" "<topic>" "<layout> | <palette> | <main visual> | <wow moment>"
git add reels queue.json && git commit -m "Evening reel <id>: <tag>" && git push origin HEAD:main
```
Wait until the "pages build and deployment" run for this commit succeeds. Apps Script then emails Satyam.
