# Excel Reels: daily Excel/MIS Instagram reels

Twice a day (morning ~8:30 AM and evening by 5 PM IST) a **Claude scheduled task** picks a new topic and makes a reel with a cover/thumbnail (`cover.jpg`, also the video's first frame): an animated Excel tip, a natural Hinglish male voiceover (Sarvam AI, rendered in GitHub Actions), music and a Hinglish caption. It pushes the reel to this repo. A **Google Apps Script** then emails you a page with **Download video**, **Copy caption** and **Mark as Posted**. You post the reel in the Instagram app, which takes about 30 seconds.

```
Claude tasks (~8:35 AM + ~4:45 PM IST) --> reels/<date>/reel.mp4 + caption + queue.json --> GitHub Pages
Apps Script (every 10 min) --> Email "Today's reel ready" --> page: Download + Copy caption --> you post --> Mark as Posted
```

| File / folder | What it is |
|---|---|
| `DAILY_RUN.md` | What the daily Claude task does |
| `WRITE_SPECS.md` | Spec format and content rules for a reel |
| `CLAUDE_CONTEXT.md` | Full project context (attach in a new Claude chat to continue) |
| `generator/make_reel.py` | Turns a spec into a reel |
| `scripts/next_reel.py` | Renders the next spec in `bank/` as today's reel and updates `queue.json` |
| `reels/<date>/` | Finished reels (`spec.json`, `reel.mp4`, `caption.txt`) |
| `queue.json` | Every reel made so far |
| `apps-script/Code.gs` | Email, the download/copy page, and the log sheet |
| `.github/workflows/daily-reel.yml` | Backup: manually render the next spec in `bank/` |

---

## One-time setup

### A. Instagram account
Create the new Instagram account in the app. Switching it to a **Creator** account is recommended (Settings → Account type and tools → Switch to professional account), because it gives you insights. No Facebook Page or developer app is needed.

### B. GitHub repo (hosts the videos)
1. On github.com, create a **public** repo named **`excel-reels`** with no README.
2. Send the repo link to Claude, which pushes all the files.
3. **Settings → Pages → Source: Deploy from a branch → `main` / `(root)` → Save.**
   Check that `https://<username>.github.io/excel-reels/queue.json` opens in your browser.

### C. Google Apps Script (daily email)
1. Create a Google Sheet named **Excel Reels Log** and copy its ID from the URL (`/d/<THIS_PART>/edit`).
2. Go to **script.google.com → New project** and paste `apps-script/Code.gs`.
3. In `CONFIG`, fill in `SHEET_ID`, `PAGES_BASE` (`https://<username>.github.io/excel-reels/`) and `APPROVER_EMAIL`. Keep `PUBLISH_MODE: 'MANUAL'`.
4. Select **setup** and click **Run**, allowing permissions.
5. **Deploy → New deployment → ⚙ → Web app**. Set **Execute as: Me** and **Who has access: Anyone**, then click Deploy.
   After changing the code later, use **Manage deployments → Edit → New version**, so the link stays the same.

Within 10 minutes, emails arrive for the reels already in `queue.json` (#1 Flash Fill, #2 XLOOKUP).

---

## Daily use (about 30 seconds)
1. Open the email **"Today's reel ready"** and tap the button.
2. Tap **Download video**. If it opens in a new tab, use the browser menu → Download (Android) or Share → Save Video (iPhone).
3. Tap **Copy caption**.
4. In the Instagram app, tap **+ → Reel**, pick the video, tap **Next**, paste the caption, then **Share**.
   Optional: add a trending song at low volume.
5. Go back to the page and tap **Mark as Posted**. You can also paste the reel link there.

The **Excel Reels Log** sheet tracks every reel (Pending / Posted / Rejected).

## Later: fully automatic posting
`Code.gs` also supports `PUBLISH_MODE: 'API'` (Instagram API with a Meta developer app) and `'MAKE'` (Make.com). Switch modes only after that setup works.
