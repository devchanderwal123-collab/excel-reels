# Project context: Excel Reels (for continuing in a new Claude chat)

Owner: Satyam Chauhan (Data Analyst / MIS Automation, New Delhi). Building a **new Instagram account** that posts one
**Excel / MIS tip reel per day**, fully automated except for a one-click approval.

## What is decided (don't change unless I ask)
- **Evening reel (since 20 Dec 2026):** an Apps Script app reel in a product-launch video style, see EVENING_RUN.md. The points below describe the morning Excel reel.
- **Style:** animated text and graphics only (no face, no screen recording). 1080x1920, 30 fps, about 35-50 sec.
  Excel green theme (#107C41), off-white background, white table cards, Poppins font, "EXCEL TIP #N" tag at the top left,
  topic tag at the top right.
- **Language:** on-screen text in **Hinglish (Roman script)**. The voiceover says the same thing in spoken **Hinglish**
  (spec `say` lines: Hindi words in Devanagari, English/Excel words in Roman script).
- **Voice:** **male, Sarvam AI Bulbul** (`bulbul:v4-flash`, speaker `shubh_enhi_companion`, pace 1.1). Rendered in GitHub Actions
  (`render-reel.yml`, repo secret `SARVAM_API_KEY`); falls back to Microsoft edge-tts Madhur, then offline Kokoro male. No echo on natural voices.
  Sarvam is pay-as-you-go (~₹125-130/month at 2 reels/day): Satyam recharges at dashboard.sarvam.ai.
- **Sound:** a royalty-free beat generated in code plus sound effects (typing clicks, key press, pops, ding, whoosh). The music gets quieter while the voice speaks.
- **Sync:** each text or animation appears exactly when the voice says it (cue timings come from the voice).
- **Schedule:** daily. The reel is ready around 8:45 AM IST and the approval email arrives around 9 AM.
- **Approval / posting:** semi-automatic (`PUBLISH_MODE: 'MANUAL'`). The email opens a page with Download video, Copy caption,
  Mark as Posted and Skip. Satyam posts in the Instagram app himself. (Meta developer signup and Make.com did not work for him;
  'API' and 'MAKE' modes are still in Code.gs for later.)
- **Storage:** a public GitHub repo `excel-reels` with GitHub Pages turned on.
- **Daily generation:** a Claude scheduled task (on a paid Claude account) picks a new topic, writes the spec, renders and pushes (DAILY_RUN.md).
  Backup: the GitHub Actions workflow (manual "Run workflow") renders the next spec in bank/.
- **My coding preferences:** Apps Script in ES5 only (no arrow functions, template literals, destructuring or
  Object.keys/values); use `SpreadsheetApp.openById()`, never `getActiveSpreadsheet()`. Deliver only the changed files.

## How it works
```
Claude task daily ~8:45 IST: new topic --> bank/000_today.json --> scripts/next_reel.py --> generator/make_reel.py
   --> reels/<date>/reel.mp4 + caption.txt, queue.json updated, committed to main --> GitHub Pages
Apps Script checkQueue() every 10 min --> new item --> email "Today's reel ready"
   --> manual page: Download video + Copy caption --> posted in the Instagram app --> markPosted()
   --> logged in the Google Sheet "Excel Reels Log" (Pending / Publishing / Posted / Rejected / Failed)
```

## Files
| Path | Purpose |
|---|---|
| `generator/make_reel.py` | Turns a spec into a reel (voice, timing, drawing, music, mix). Scene types: hook, table, type, keys, list, cta |
| `generator/fonts/` | Poppins Bold and Medium |
| `scripts/next_reel.py` | Takes the next bank spec, renders it as today's reel, updates queue.json |
| `DAILY_RUN.md` | Steps the daily Claude task follows |
| `.github/workflows/daily-reel.yml` | Backup only: manual "Run workflow" button |
| `bank/` | Upcoming specs (one is used per day, in file-name order) |
| `reels/<date>/` | Finished reels: spec.json, reel.mp4, caption.txt |
| `queue.json` | Every reel made so far (the Apps Script reads it; also the list of topics already done) |
| `apps-script/Code.gs` | Approval email, review page, Instagram publishing, token refresh |
| `WRITE_SPECS.md` | Spec format and rules, plus the prompt for making new specs |
| `README.md` | One-time setup steps |

## Done so far
- Tip #1 Flash Fill (Ctrl+E), `reels/2026-12-05`
- Tip #2 XLOOKUP, `reels/2026-12-06`

## Status / next steps
- [ ] Create the Instagram account (Creator recommended)
- [ ] Create the public GitHub repo `excel-reels`, push the files, and turn on Pages
- [ ] Set up the Apps Script (Sheet, CONFIG, setup(), deploy as a web app)
- [ ] Create the Claude daily scheduled task
