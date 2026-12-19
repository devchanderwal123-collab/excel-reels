# Evening run: Apps Script app reel (replaces the evening Excel reel)

One reel a day, id = `YYYY-MM-DD-pm` (IST). Style: product-launch video of a real Google Sheets + Apps Script web app.
`studio/` holds a complete finished example (the sales dashboard reel). Copy it, never edit it in place.
If the id is already in `queue.json`, stop.

**Ready-made reel:** if the folder `ready/<today's id>/` exists, Satyam has already approved that reel for today. Do not make a new one:
run `sh ready/<id>/publish.sh && git rm -rq ready/<id>` from the repo root, then commit, push and check as in step 7, and finish.

## 1. Set up
```bash
cp -r studio /home/claude/ev && cd /home/claude/ev && npm install --silent
python3 -c "import playwright, numpy"   # if missing: pip install --break-system-packages playwright numpy
```

## 2. Pick the app
Not in `queue.json`, and a different kind of app from the last few evenings. The stock/inventory app in `studio/format_c/` is taken too (posted 20 Dec 2026). Ideas: attendance, invoice maker,
leave approval, expense tracker, task board, customer follow-up (CRM), payment reminder, order tracking, production tracker,
visitor entry, quotation maker, salary slip, delivery tracking, QR asset register, feedback form with live results.

## 2b. Pick a design that has never been used (Satyam's firm rule: every reel has a unique dashboard design)
- Read every `design` in `queue.json` and look at the `cover.jpg` of the last 10 `-pm` reels.
- Choose all four new: **layout | palette | main visual | wow moment**. Different words for the same look do not count.
- Layouts to draw from: bento grid, kanban lanes, calendar wall, timeline, map or floor plan, split screen, card stack, receipt or ticket,
  ID-card wall, radial centrepiece, chat feed, control-room wall, magazine page, shelf or warehouse view, game-style scoreboard, phone-first.
- The layout should come from the app itself (attendance = wall of faces, stock = shelves, invoice = paper bill), so a viewer can tell two reels apart with the text hidden.
- Also change the fonts, card shapes and the video's background colours. Put new fonts in the Google Fonts link of Index.html and `npm install @fontsource-variable/<name>` in the work folder; film.py swaps them in.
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
Three video formats, taken from reference videos Satyam chose. **Never the same format two evenings in a row** (the publish script checks).
Take the style of movement only: never the references' brands, layouts, pictures or text.

**A. Launch** (studio/ is the finished example, 20-28 s)
Headline with a coloured italic part, browser window with 3D tilt and zooms, cursor clicks, black caption pills, blur between scenes.
Finished app, plain Sheet, code and Deploy, app in use with a wow moment, phone view, comment ending.

**B. Build-up** (20-28 s, calm and premium)
- One big app window; the camera never cuts, it glides from area to area, closer than in A (one or two cards fill the frame).
- Open on the finished app for the first second, then it dissolves into pale empty placeholder blocks. Each area fills in as the camera reaches it:
  placeholder, card fades in, label, then the number counts up or the text types itself.
- One **hero object** that belongs to the app fills the centre: a delivery truck, a shirt on a hanger, a storage rack, a paper bill, an ID card.
  Draw it well as SVG/CSS with light and shade; it is the picture people remember. Real data sits on it (number, name, status).
- Light neutral ground, one strong accent colour, two or three soft tints. End: the search box types a query, then pull back to the whole app.
- Short headline band above the window all the time, so it makes sense without sound.

**C. Code + app** (12-20 s, fast, made to loop). Finished example: the stock app in `studio/format_c/` (after step 1 run `cp -r format_c/. .` in the work folder)
- Nearly black background. Small spaced-out line and a bold app name on top, the app in the middle (full width), a code window below. Everything stays in place.
- The code types itself line by line (current line lit up, scrolls when full) **while the app above comes alive**: when the line that does a thing is typed,
  that thing happens above (bars grow, count goes up, badge appears). The code shown is real code from this app's Code.gs or Index.html.
- The app has depth: see-through panels over a moody colour scene made in CSS/SVG, one glowing accent, the newest bar brightest.
- The cursor opens two or three menu items and the chart rebuilds each time; one movement that belongs to the app goes with it (stock: the lamp swings to the chosen rack).
- Code text at least 26 px in the 1080 px frame. Last second: the comment line; the last frame should lead back to the first.

All formats: 1080x1920, Roman-script Hinglish, short lines, the app visible in the very first frame, `mis_tips_hindi` and
"Comment karo KEYWORD" at the end (one keyword that fits the app). Keep text out of the top 200 px and bottom 320 px.
Match the sound times in `audio.py` to the clicks and scene changes, change its tempo and chords each day, and keep its `D` equal to `END` in stage.html.
Music and effects only, no voice.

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
cd <repo> && git pull --rebase && python3 scripts/add_evening.py /home/claude/ev "<tag>" "<topic>" "<layout> | <palette> | <main visual> | <wow moment>" <A|B|C>
git add reels queue.json && git commit -m "Evening reel <id>: <tag>" && git push origin HEAD:main
```
Wait until the "pages build and deployment" run for this commit succeeds. Apps Script then emails Satyam.
